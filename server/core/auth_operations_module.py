import logging
import re

from fastapi import FastAPI

from server.kernel import BaseModule, SecurityContext
from .auth_execution_module import AccessToken, AuthExecutionModule, AuthorizationServer, CredentialRefused, ProtectedResource, SessionTokens, SignInPage, NO_IDENTITY

logger = logging.getLogger(__name__.split('.')[-1])

# ----------------------------------------------------------------------------
# AuthOperationsModule
# ----------------------------------------------------------------------------
# Manager (Operations) for the Auth component: the public contract that
# signs a caller in, keeps the session going, signs it out, and turns the
# bearer on a request into the account it speaks for.
#
# sign_in, refresh and sign_out are RPC functions (urn:auth:session:*:1),
# reached under the anonymous session or a signed-in one; resolve_bearer and
# resolve_access_token are the gateway's, never a URN. Every input is whitelisted here before the
# executor is reached; a value of the wrong shape is refused with
# ValueError (RPC answers FAILED), never trimmed or cut. A refusal of the
# caller (a token that does not prove, a session that is not live, a
# disabled account) is recorded by the executor and raised as AccessDenied.
#
# -- Contract ----------------------------------------------------------------
#   sign_in(context, provider, token, fingerprint) -> SessionTokens
#     provider: an identity_provider member name; token: what that provider
#     issued the client (Microsoft: the id_token); fingerprint: the client's
#     device key, 1 to 128 printable ASCII characters, no space.
#   refresh(context, refresh_token, fingerprint) -> SessionTokens
#   sign_out(context, refresh_token, fingerprint) -> None
#     Both prove themselves by the refresh token, not the bearer. A client
#     calls them WITHOUT an Authorization header once its bearer has expired:
#     the gateway refuses a bearer that does not verify before RPC is reached.
#   resolve_bearer(bearer) -> str
#     The account key a bearer speaks for. Raises CredentialRefused(reason):
#     nothing is recorded here, the caller records. The key is for the
#     server: never for a client, never for a log.
#   protected_resource, authorization_server, authorize, callback, token
#     The OAuth functions MCP clients need (urn:auth:oauth:*:1), one per
#     protocol address the gateway proxies. Their inputs are checked by the
#     executor, not here: a bad one is a recorded refusal the protocol names.
#   resolve_access_token(token) -> str
#     resolve_bearer for the token an MCP client holds. Neither accepts the
#     other's.
#
# -- Dependencies ------------------------------------------------------------
#   AuthExecutionModule
# ----------------------------------------------------------------------------

PROVIDER_NAME = re.compile(r"[A-Z][A-Z0-9_]*")
FINGERPRINT_LENGTH = 128
TOKEN_LENGTH = 16384
REFRESH_TOKEN_LENGTH = 256
BEARER_LENGTH = 4096

__all__ = ["AccessToken", "AuthOperationsModule", "AuthorizationServer", "CredentialRefused", "ProtectedResource", "SessionTokens", "SignInPage"]


class AuthOperationsModule(BaseModule):
  def __init__(self, app: FastAPI):
    super().__init__(app)
    self._execution: AuthExecutionModule | None = None

  async def startup(self):
    self._execution = self.get_module(AuthExecutionModule)
    await self._execution.await_ready()
    self.raise_ready()

  async def sign_in(self, context: SecurityContext, provider: str, token: str, fingerprint: str) -> SessionTokens:
    if not isinstance(provider, str) or PROVIDER_NAME.fullmatch(provider) is None:
      raise ValueError("provider is an identity_provider member name")
    self._opaque(token, TOKEN_LENGTH, "token")
    self._fingerprint(fingerprint)
    return await self._execution.sign_in(context, provider, token, fingerprint)

  async def refresh(self, context: SecurityContext, refresh_token: str, fingerprint: str) -> SessionTokens:
    self._opaque(refresh_token, REFRESH_TOKEN_LENGTH, "refresh_token")
    self._fingerprint(fingerprint)
    return await self._execution.refresh(context, refresh_token, fingerprint)

  async def sign_out(self, context: SecurityContext, refresh_token: str, fingerprint: str) -> None:
    self._opaque(refresh_token, REFRESH_TOKEN_LENGTH, "refresh_token")
    self._fingerprint(fingerprint)
    await self._execution.sign_out(context, refresh_token, fingerprint)

  async def resolve_bearer(self, bearer: str) -> str:
    self._bearer(bearer)
    return await self._execution.resolve_bearer(bearer)

  async def resolve_access_token(self, token: str) -> str:
    self._bearer(token)
    return await self._execution.resolve_access_token(token)

  async def protected_resource(self, context: SecurityContext) -> ProtectedResource:
    return await self._execution.protected_resource(context)

  async def authorization_server(self, context: SecurityContext) -> AuthorizationServer:
    return await self._execution.authorization_server(context)

  async def authorize(self, context: SecurityContext, client_id: str | None, redirect_uri: str | None, response_type: str | None, code_challenge: str | None, code_challenge_method: str | None, state: str | None, resource: str | None) -> SignInPage:
    return await self._execution.authorize(context, client_id, redirect_uri, response_type, code_challenge, code_challenge_method, state, resource)

  async def callback(self, context: SecurityContext, code: str | None, state: str | None, error: str | None) -> SignInPage:
    return await self._execution.callback(context, code, state, error)

  async def token(self, context: SecurityContext, grant_type: str | None, code: str | None, code_verifier: str | None, redirect_uri: str | None, client_id: str | None, refresh_token: str | None, resource: str | None) -> AccessToken:
    return await self._execution.token(context, grant_type, code, code_verifier, redirect_uri, client_id, refresh_token, resource)

  def _bearer(self, value: str) -> None:
    if not isinstance(value, str) or not value or len(value) > BEARER_LENGTH or not value.isascii():
      raise CredentialRefused(NO_IDENTITY)

  def _opaque(self, value: str, limit: int, name: str) -> None:
    # A token is ASCII with no space or control character.
    if not isinstance(value, str) or not value or len(value) > limit or not value.isascii() or not value.isprintable() or " " in value:
      raise ValueError("%s is not a token" % name)

  def _fingerprint(self, value: str) -> None:
    self._opaque(value, FINGERPRINT_LENGTH, "fingerprint")

  async def on_seal(self):
    pass

  async def on_unseal(self):
    pass

  async def shutdown(self):
    self._execution = None
