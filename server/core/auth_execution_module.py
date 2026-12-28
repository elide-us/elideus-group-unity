import asyncio
import base64
import hashlib
import hmac
import logging
import re
import secrets
import time
import uuid
from dataclasses import dataclass, field
from urllib.parse import urlencode, urlsplit

from fastapi import FastAPI
from jose import jwt
from pydantic import BaseModel

from server.kernel import AccessDenied, BaseModule, InputRefused, SecurityContext, ServiceUnavailable, kernel_context
from server.kernel.database_operations_module import DatabaseOperationsModule, DBRequest
from server.kernel.environment_variables_module import EnvironmentVariablesModule
from server.kernel.kernel_configuration_module import KernelConfigurationModule
from server.kernel.kernel_security_operations_module import KernelSecurityOperationsModule
from server.helpers import deterministic_guid, discover_classes
from .auth_execution_providers import BaseIdentityProvider, IdentityClaims, PublishedKey
from .organizations_operations_module import OrganizationsOperationsModule
from .security_operations_module import SecurityOperationsModule
from .users_operations_module import UsersOperationsModule

logger = logging.getLogger(__name__.split('.')[-1])

# ----------------------------------------------------------------------------
# SessionTokens (future model): Defined here as a stub until the Setup package
# generates Pydantic models from the database.
# ----------------------------------------------------------------------------
# What a sign-in or a refresh answers: the bearer the client sends on every
# request, the refresh token that buys the next bearer, and the bearer's
# lifetime in seconds. Never an account key.

class SessionTokens(BaseModel):
  bearer: str
  refresh_token: str
  expires_in: int


# ----------------------------------------------------------------------------
# ProtectedResource, AuthorizationServer, AccessToken, SignInOption,
# SignInPage, SignInStart (future models): Defined here as stubs until the
# Setup package generates Pydantic models from the database.
# ----------------------------------------------------------------------------
# The first three carry the field names their standards fix (RFC 9728, 8414,
# 6749). SignInPage is what a browser is shown, or where it is sent when
# redirect is set; refresh_token is set only when a browser's own sign-in
# opened a session, for the gateway to put in the cookie. SignInStart is where
# the React page may sign in, and the start token the gateway puts in the
# start cookie, never in the page's hands.

# Whom a proved bearer or access token speaks for, and in which organization.
# For the gateway: never for a client, never for a log.
class SessionAccount(BaseModel):
  ref_user_guid: str
  ref_organization_guid: str


class ProtectedResource(BaseModel):
  resource: str
  authorization_servers: list[str]
  bearer_methods_supported: list[str]


class AuthorizationServer(BaseModel):
  issuer: str
  authorization_endpoint: str
  token_endpoint: str
  response_types_supported: list[str]
  grant_types_supported: list[str]
  token_endpoint_auth_methods_supported: list[str]
  code_challenge_methods_supported: list[str]
  authorization_response_iss_parameter_supported: bool


class AccessToken(BaseModel):
  access_token: str
  token_type: str
  expires_in: int
  refresh_token: str


class SignInOption(BaseModel):
  provider: str
  address: str


class SignInPage(BaseModel):
  client: str | None
  host: str | None
  options: list[SignInOption]
  redirect: str | None
  refresh_token: str | None


class SignInStart(BaseModel):
  options: list[SignInOption]
  sign_in_token: str


# ----------------------------------------------------------------------------
# CredentialRefused: a bearer that does not prove a live session. Raised by
# resolve_bearer BEFORE anything is recorded: the gateway holds the request
# and records the refusal (IDENTITY, reason) under its own context.
#   reason   NO_IDENTITY (not a bearer of ours) or REVOKED (the session is
#            revoked, rotated or expired, or the bearer is)
# ----------------------------------------------------------------------------

class CredentialRefused(Exception):
  def __init__(self, reason: str):
    super().__init__(reason)
    self.reason = reason


# ----------------------------------------------------------------------------
# AuthExecutionModule
# ----------------------------------------------------------------------------
# Executor (Execution) for the Auth component: proves who a caller is and
# keeps the sessions (system_accounts_sessions). The flow is the previous
# version's (Aaron 2026-11-13): the client signs in with its provider and
# brings the provider's token; the server proves it, finds or creates the
# account, opens a session and answers a bearer and a refresh token. On
# every request the gateway hands the bearer here and gets back the account
# it speaks for; the request runs under a context built for that account.
#
# -- Sessions and tokens -----------------------------------------------------
# One row per signed-in device. The refresh token is '<session key>.<random>',
# returned once and stored only as HMAC-SHA256 under JWT_SECRET. It lives
# SESSION_SECONDS from sign-in and is replaced on every refresh. The bearer
# is a JWT (HS256) whose only claims are sid, iat and exp, valid
# BEARER_SECONDS. Its signing key is derived from JWT_SECRET, the session key
# and the session's current refresh hash, so a revoked or rotated session's
# bearers stop verifying with nothing else to keep. A refresh token that does
# not match a live session's current hash is refused and nothing is written.
#
# -- MCP clients -------------------------------------------------------------
# The server is the OAuth 2.1 authorization server its own /mcp address needs.
# A client's sign-in is the same session row: channel MCP, fingerprint
# 'mcp:<client id>', its first secret the authorization code, which the same
# rotate spends as it spends a refresh token. Every kind of token is keyed
# under its own label, so none verifies in another's place; the access token
# also names its issuer and audience. Until the account is known nothing is
# kept: the sign-in in progress travels signed in the provider's state.
#
# -- Organizations -----------------------------------------------------------
# A session is for one organization, fixed when it opens. A client ID is one
# account's, for one organization: the account that signs in through it must
# be its owner and an active member of that organization, or the sign-in is
# refused and no session opens. A browser sign-in opens in the account's
# home organization. The gateway mints each request's context with the
# session's organization.
#
# -- Browser sign-in ---------------------------------------------------------
# The React page signs in through the same provider round trip, and ends in
# the same session a client's own sign-in opens: channel RPC, lifetime
# SESSION_SECONDS, fingerprint the device key the page sent to
# sign_in_options. Both browser steps run only under a context on channel
# OAUTH, which the OAuth gateway mints and no caller can name; elsewhere
# (POST /rpc) they are refused (AUTHORIZATION, NO_GRANT) before anything is
# done; sign_in_options refuses the channel before it looks at its input.
# Nothing is kept until the account is known.
#   sign_in_options answers a start token (key label session-start: the
#   device key and a random secret), which the gateway keeps in a cookie the
#   page cannot read; a start token the browser already holds for the same
#   device key keeps its secret. Each provider's state (label
#   session-sign-in) carries only the SHA-256 of that secret, never the
#   device key or the secret.
#   callback spends the provider's code first, then binds: the start token
#   the browser brought must hash to the state's. A sign-in started in
#   another browser does not bind, is refused (IDENTITY, INVALID_REQUEST) and
#   finds or creates no account. A bound one answers a redirect to '/'
#   carrying the refresh token, which the gateway writes as the cookie and
#   nowhere else; refresh and sign_out are the client's own, unchanged.
#
# -- Contexts ----------------------------------------------------------------
# Auth's own database work (the session rows, first-seen) runs under one
# context minted at seal: actor and principal the SYSTEM automation account,
# channel RPC, sealed (Aaron 2026-12-04, choice 2). A refusal is recorded
# under the CALLER's context (deny), then AccessDenied is raised for RPC to
# answer; resolve_bearer records nothing (CredentialRefused, the gateway
# records). No token, refresh token or account key is ever logged.
#
# -- Provider outages --------------------------------------------------------
# Only sign_in and callback reach an identity provider; refresh, sign_out,
# token and every bearer request use the session alone, so an outage stops new sign-ins and
# nothing else. The handling is this module's, the same for every provider;
# a provider only makes the call it is asked to make.
#   Every call to a provider goes through one guard: a second attempt
#   BACKOFF_SECONDS after the first fails, and a circuit breaker per
#   provider: after FAILURE_THRESHOLD guarded calls in a row that failed,
#   the provider is not called for OPEN_SECONDS. A provider that does not
#   answer, or whose breaker is open, is ServiceUnavailable
#   (PROVIDER_UNAVAILABLE): no refusal of the caller, nothing is recorded,
#   the route answers 503.
#   Published signing keys are loaded at seal (a provider that is down then
#   does not stop the seal) and kept: a set is replaced only by a load that
#   succeeds. A key id the set does not have loads the set again (the
#   provider rotated), no more often than UNKNOWN_KEY_SECONDS; a key id still
#   unknown is a token that does not prove (NO_IDENTITY). Nothing reloads the
#   keys on a timer: a key the provider withdraws stays in the set until the
#   next load.
#
# -- Contract ----------------------------------------------------------------
#   sign_in_options(context, fingerprint, sign_in_token) -> SignInStart
#                                        one option per built provider and a
#                                        start token; OAUTH only; writes nothing
#   sign_in(context, provider, token, fingerprint) -> SessionTokens
#   refresh(context, refresh_token, fingerprint) -> SessionTokens
#   sign_out(context, refresh_token, fingerprint) -> None
#   resolve_bearer(bearer) -> SessionAccount   the account and the session's
#                                        organization; raises CredentialRefused
#   protected_resource(context) -> ProtectedResource
#   authorization_server(context) -> AuthorizationServer
#   authorize(context, client_id, redirect_uri, response_type, code_challenge,
#             code_challenge_method, state, resource) -> SignInPage
#   callback(context, code, state, error, sign_in_token) -> SignInPage
#                                        an MCP client's state, or a browser's
#                                        (OAUTH only, bound by sign_in_token)
#   token(context, grant_type, code, code_verifier, redirect_uri, client_id,
#         refresh_token, resource) -> AccessToken
#   resolve_access_token(token) -> SessionAccount   raises CredentialRefused
#
# -- Dependencies ------------------------------------------------------------
#   DatabaseOperationsModule
#   EnvironmentVariablesModule (NS_HASH, JWT_SECRET, OAUTH_ISSUER, ENTRA_*)
#   KernelConfigurationModule (the oauth_ and mcp_ lifetimes)
#   KernelSecurityOperationsModule (mint, deny)
#   SecurityOperationsModule (resolve_decoration: a disabled account is refused)
#   UsersOperationsModule (resolve, first_seen, organization)
#   OrganizationsOperationsModule (membership: a client's organization admits
#   only its members)
#   auth_execution_providers/*_identity_provider
# ----------------------------------------------------------------------------

PROVIDER_SUFFIX = "_identity_provider"
MICROSOFT = "microsoft"
CHANNEL = "RPC"
SYSTEM_ACCOUNT = "system"
IDENTITY = "IDENTITY"
AUTHORIZATION = "AUTHORIZATION"
NO_IDENTITY = "NO_IDENTITY"
REVOKED = "REVOKED"
DISABLED_ACCOUNT = "DISABLED_ACCOUNT"
NO_GRANT = "NO_GRANT"
# The channel the OAuth gateway's own context carries: a browser sign-in runs there only.
OAUTH_CHANNEL = "OAUTH"
SIGN_IN_OPTIONS = "urn:auth:session:sign_in_options:1"
SIGN_IN = "urn:auth:session:sign_in:1"
REFRESH = "urn:auth:session:refresh:1"
SIGN_OUT = "urn:auth:session:sign_out:1"
AUTHORIZE = "urn:auth:oauth:authorize:1"
CALLBACK = "urn:auth:oauth:callback:1"
TOKEN = "urn:auth:oauth:token:1"
MCP_CHANNEL = "MCP"
INVALID_REQUEST = "INVALID_REQUEST"
INVALID_CLIENT = "INVALID_CLIENT"
INVALID_GRANT = "INVALID_GRANT"
INVALID_TARGET = "INVALID_TARGET"
UNSUPPORTED_GRANT_TYPE = "UNSUPPORTED_GRANT_TYPE"
# What an OAuth client may send in one value; what it was handed may be longer.
CLIENT_TEXT_LENGTH = 1024
HANDED_TEXT_LENGTH = 4096
FINGERPRINT_LENGTH = 128
SIGN_IN_TOKEN_LENGTH = 4096
CHALLENGE = re.compile(r"[A-Za-z0-9_-]{43}")
LOOPBACKS = ("http://127.0.0.1", "http://[::1]")
BEARER_ALGORITHM = "HS256"
BEARER_SECONDS = 900
SESSION_SECONDS = 90 * 24 * 3600
GUID = re.compile(r"[0-9A-F]{8}-[0-9A-F]{4}-[0-9A-F]{4}-[0-9A-F]{4}-[0-9A-F]{12}")
# Provider outages.
PROVIDER_UNAVAILABLE = "PROVIDER_UNAVAILABLE"
ATTEMPTS = 2
BACKOFF_SECONDS = 0.5
FAILURE_THRESHOLD = 3
OPEN_SECONDS = 30
UNKNOWN_KEY_SECONDS = 300


# What the executor keeps about one identity provider: its breaker and its
# published keys (by key id). publishes is False once the provider has said
# it publishes none.
@dataclass
class _ProviderState:
  failures: int = 0
  open_until: float = 0.0
  publishes: bool = True
  keys: dict = field(default_factory=dict)
  loaded_at: float = 0.0
  loading: asyncio.Lock = field(default_factory=asyncio.Lock)


def require_token(value: str, limit: int, name: str) -> None:
  """A token is ASCII with no space or control character. Raises InputRefused."""
  if not isinstance(value, str) or not value or len(value) > limit or not value.isascii() or not value.isprintable() or " " in value:
    raise InputRefused("%s is not a token" % name)


class AuthExecutionModule(BaseModule):
  def __init__(self, app: FastAPI):
    super().__init__(app)
    self._database: DatabaseOperationsModule | None = None
    self._kernel_security: KernelSecurityOperationsModule | None = None
    self._security: SecurityOperationsModule | None = None
    self._users: UsersOperationsModule | None = None
    self._organizations: OrganizationsOperationsModule | None = None
    self._service_organization: str | None = None
    self._providers: dict[str, BaseIdentityProvider] = {}
    self._states: dict[str, _ProviderState] = {}
    self._namespace: uuid.UUID | None = None
    self._secret: bytes = b""
    self._context: SecurityContext | None = None
    self._issuer = ""
    self._resource = ""
    self._authorize_address = ""
    self._token_address = ""
    self._sign_in_seconds = 0
    self._code_seconds = 0
    self._access_seconds = 0
    self._grant_seconds = 0

  async def startup(self):
    self._database = self.get_module(DatabaseOperationsModule)
    await self._database.await_ready()
    env = self.get_module(EnvironmentVariablesModule)
    await env.await_ready()
    self._kernel_security = self.get_module(KernelSecurityOperationsModule)
    await self._kernel_security.await_ready()
    self._security = self.get_module(SecurityOperationsModule)
    await self._security.await_ready()
    self._users = self.get_module(UsersOperationsModule)
    await self._users.await_ready()
    self._organizations = self.get_module(OrganizationsOperationsModule)
    await self._organizations.await_ready()
    configuration = self.get_module(KernelConfigurationModule)
    await configuration.await_ready()
    self._namespace = uuid.UUID(env.get("NS_HASH"))
    secret = env.get("JWT_SECRET")
    if not secret:
      raise RuntimeError("JWT_SECRET is not set: Auth cannot sign sessions")
    self._secret = secret.encode("utf-8")
    registration = {key: env.get(key) for key in ("ENTRA_CLIENT_ID", "ENTRA_AUTH_SECRET", "ENTRA_AUTH_REDIRECT")}
    for key, value in registration.items():
      if not value:
        raise RuntimeError("%s is not set: Auth has no app registration" % key)
    self._issuer = env.get("OAUTH_ISSUER")
    if not self._issuer:
      raise RuntimeError("OAUTH_ISSUER is not set: Auth has no address to publish")
    self._sign_in_seconds = int(configuration.get("oauth_sign_in_seconds"))
    self._code_seconds = int(configuration.get("oauth_code_seconds"))
    self._access_seconds = int(configuration.get("mcp_bearer_seconds"))
    self._grant_seconds = int(configuration.get("mcp_session_seconds"))
    kernel = kernel_context(self._namespace, env.get_hostname())
    # Auth's own work is the service's: its contexts are in the service's organization.
    self._service_organization = kernel.ref_organization_guid
    await self._load_addresses(kernel)
    for stem, provider in discover_classes(f"{__package__}.auth_execution_providers", "_provider").items():
      if not stem.endswith(PROVIDER_SUFFIX):
        raise ImportError("identity provider '%s' is not named <provider>%s" % (stem, PROVIDER_SUFFIX))
      name = stem.removesuffix(PROVIDER_SUFFIX)
      self._providers[name.upper()] = provider(*registration.values()) if name == MICROSOFT else provider()
      self._states[name.upper()] = _ProviderState()
    logger.info("Identity providers: %s", ", ".join(sorted(self._providers)))
    self.raise_ready()

  async def _load_addresses(self, context: SecurityContext) -> None:
    # The published documents name addresses whose paths only the rows hold.
    rows = await self._database.query(DBRequest("db:contracts:http:route_read_all:1", {}, context))
    paths = {row.get("pub_name"): row.get("pub_path") for row in (rows if isinstance(rows, list) else [])}
    for name in ("mcp", "oauth_authorize", "oauth_token"):
      if not paths.get(name):
        raise RuntimeError("address %s is not declared: Auth cannot publish it" % name)
    self._resource = self._issuer + paths["mcp"]
    self._authorize_address = self._issuer + paths["oauth_authorize"]
    self._token_address = self._issuer + paths["oauth_token"]

  async def on_seal(self):
    system = deterministic_guid(self._namespace, "system_accounts_users", SYSTEM_ACCOUNT)
    self._context = self._kernel_security.mint(None, system, system, CHANNEL, True, self._service_organization)
    for provider in self._providers.values():
      await provider.connect()
    # The published keys, before the first sign-in. A provider that is down
    # now does not stop the seal: its sign-ins answer unavailable until its
    # keys load.
    for name in self._providers:
      try:
        await self._load_keys(name)
      except ValueError:
        pass  # this provider publishes no keys
      except Exception as e:
        logger.error("%s signing keys did not load at seal: %s", name, type(e).__name__)
    logger.info("Auth context minted")

  async def on_unseal(self):
    self._context = None
    for provider in self._providers.values():
      try:
        await provider.disconnect()
      except Exception as e:
        logger.error("Identity provider disconnect failed: %s", type(e).__name__)

  async def shutdown(self):
    self._providers.clear()
    self._states.clear()
    self._context = None
    self._secret = b""
    self._namespace = None
    self._organizations = None
    self._service_organization = None
    self._users = None
    self._security = None
    self._kernel_security = None
    self._database = None

  # -- RPC functions ---------------------------------------------------------

  async def sign_in_options(self, context: SecurityContext, fingerprint: str, sign_in_token: str | None) -> SignInStart:
    # Where a browser may sign in, and the start token that binds the sign-in
    # to this browser. Nothing is written. A start token that does not verify,
    # has expired or names another device key is no error: a new secret.
    if not self._on_oauth(context):
      await self._refuse(context, AUTHORIZATION, NO_GRANT, SIGN_IN_OPTIONS)
    require_token(fingerprint, FINGERPRINT_LENGTH, "fingerprint")
    if sign_in_token is not None:
      require_token(sign_in_token, SIGN_IN_TOKEN_LENGTH, "sign_in_token")
    held = self._start(sign_in_token)
    secret = held["sec"] if held is not None and held["fpr"] == fingerprint else secrets.token_urlsafe(32)
    now = int(time.time())
    start = jwt.encode({"fpr": fingerprint, "sec": secret, "iat": now, "exp": now + self._sign_in_seconds}, self._key("session-start"), algorithm=BEARER_ALGORITHM)
    binding = self._binding(secret)
    options = []
    for name in sorted(self._providers):
      nonce = secrets.token_urlsafe(16)
      signed = jwt.encode({"sth": binding, "prv": name, "non": nonce, "iat": now, "exp": now + self._sign_in_seconds}, self._key("session-sign-in"), algorithm=BEARER_ALGORITHM)
      try:
        options.append(SignInOption(provider=name, address=self._providers[name].sign_in_address(signed, nonce)))
      except NotImplementedError:
        pass  # this provider is not built
    return SignInStart(options=options, sign_in_token=start)

  async def sign_in(self, context: SecurityContext, provider: str, token: str, fingerprint: str) -> SessionTokens:
    account, claims = await self._identify(context, provider, token, None, SIGN_IN)
    session = str(uuid.uuid4()).upper()
    refresh_token, refresh_hash = self._new_refresh(session)
    await self._open_session(session, account, claims, CHANNEL, fingerprint, refresh_hash, SESSION_SECONDS, await self._users.organization(self._auth_context(), account))
    logger.info("Session opened (%s)", provider)
    return SessionTokens(bearer=self._bearer(session, refresh_hash), refresh_token=refresh_token, expires_in=BEARER_SECONDS)

  async def refresh(self, context: SecurityContext, refresh_token: str, fingerprint: str) -> SessionTokens:
    auth = self._auth_context()
    row = await self._live_session(context, refresh_token, fingerprint, self._hash(refresh_token), REFRESH, REVOKED)
    await self._require_enabled(context, row["ref_user_guid"], REFRESH)
    session = row["key_guid"]
    new_token, new_hash = self._new_refresh(session)
    affected = await self._database.execute(DBRequest("db:system:accounts:session_rotate:1", {
      "pub_refresh_hash": new_hash,
      "key_guid": session,
      "pub_previous_hash": row["pub_refresh_hash"],
    }, auth))
    if affected != 1:
      # Revoked, expired or rotated by another call in between.
      await self._refuse(context, IDENTITY, REVOKED, REFRESH)
    return SessionTokens(bearer=self._bearer(session, new_hash), refresh_token=new_token, expires_in=BEARER_SECONDS)

  async def sign_out(self, context: SecurityContext, refresh_token: str, fingerprint: str) -> None:
    auth = self._auth_context()
    row = await self._live_session(context, refresh_token, fingerprint, self._hash(refresh_token), SIGN_OUT, REVOKED)
    affected = await self._database.execute(DBRequest("db:system:accounts:session_revoke:1", {"key_guid": row["key_guid"]}, auth))
    if affected != 1:
      await self._refuse(context, IDENTITY, REVOKED, SIGN_OUT)
    logger.info("Session closed")

  # -- OAuth functions, for MCP clients --------------------------------------

  async def protected_resource(self, context: SecurityContext) -> ProtectedResource:
    return ProtectedResource(resource=self._resource, authorization_servers=[self._issuer], bearer_methods_supported=["header"])

  async def authorization_server(self, context: SecurityContext) -> AuthorizationServer:
    return AuthorizationServer(
      issuer=self._issuer,
      authorization_endpoint=self._authorize_address,
      token_endpoint=self._token_address,
      response_types_supported=["code"],
      grant_types_supported=["authorization_code", "refresh_token"],
      token_endpoint_auth_methods_supported=["none"],
      code_challenge_methods_supported=["S256"],
      authorization_response_iss_parameter_supported=True,
    )

  async def authorize(self, context: SecurityContext, client_id: str | None, redirect_uri: str | None, response_type: str | None, code_challenge: str | None, code_challenge_method: str | None, state: str | None, resource: str | None) -> SignInPage:
    await self._require_text(context, AUTHORIZE, CLIENT_TEXT_LENGTH, client_id, redirect_uri, response_type, code_challenge, code_challenge_method, state, resource)
    client = await self._client(context, client_id, AUTHORIZE)
    registered = self._registered(redirect_uri, client["pub_redirect_uris"])
    if registered is None:
      await self._refuse(context, IDENTITY, INVALID_REQUEST, AUTHORIZE)
    # The redirect is the client's own: anything else wrong is told to it there.
    started = {"cid": client_id, "uri": redirect_uri, "cch": code_challenge, "ste": state}
    error = None
    if response_type != "code":
      error = "unsupported_response_type"
    elif code_challenge_method != "S256" or CHALLENGE.fullmatch(code_challenge or "") is None:
      error = "invalid_request"
    elif resource is not None and resource != self._resource:
      error = "invalid_target"
    if error is not None:
      await self._kernel_security.deny(context, IDENTITY, INVALID_TARGET if error == "invalid_target" else INVALID_REQUEST, AUTHORIZE)
      return self._sent_back(started, {"error": error})
    now = int(time.time())
    options = []
    for name in sorted(self._providers):
      nonce = secrets.token_urlsafe(16)
      signed = jwt.encode({**started, "prv": name, "non": nonce, "iat": now, "exp": now + self._sign_in_seconds}, self._key("oauth-sign-in"), algorithm=BEARER_ALGORITHM)
      try:
        options.append(SignInOption(provider=name, address=self._providers[name].sign_in_address(signed, nonce)))
      except NotImplementedError:
        pass  # this provider is not built
    return SignInPage(client=client["pub_name"], host=urlsplit(registered).hostname, options=options, redirect=None, refresh_token=None)

  async def callback(self, context: SecurityContext, code: str | None, state: str | None, error: str | None, sign_in_token: str | None) -> SignInPage:
    await self._require_text(context, CALLBACK, HANDED_TEXT_LENGTH, code, state, error, sign_in_token)
    started = self._started(state, "oauth-sign-in")
    if started is None:
      started = self._started(state, "session-sign-in")
      if started is None:
        await self._refuse(context, IDENTITY, INVALID_REQUEST, CALLBACK)
      return await self._browser_session(context, code, error, sign_in_token, started)
    name = started["prv"]
    try:
      token = await self._exchanged(context, code, error, started)
      account, claims = await self._identify(context, name, token, started["non"], CALLBACK)
    except AccessDenied:
      return self._sent_back(started, {"error": "access_denied"})
    except ServiceUnavailable:
      return self._sent_back(started, {"error": "temporarily_unavailable"})
    organization = await self._client_organization(context, started["cid"], account)
    if organization is None:
      return self._sent_back(started, {"error": "access_denied"})
    session = str(uuid.uuid4()).upper()
    now = int(time.time())
    grant = jwt.encode({"sid": session, "cid": started["cid"], "uri": started["uri"], "cch": started["cch"], "jti": secrets.token_urlsafe(16),
                        "iat": now, "exp": now + self._code_seconds}, self._key("oauth-code"), algorithm=BEARER_ALGORITHM)
    await self._open_session(session, account, claims, MCP_CHANNEL, self._client_fingerprint(started["cid"]), self._key("mcp-code:" + grant), self._grant_seconds, organization)
    logger.info("MCP session opened (%s, client %s)", name, started["cid"])
    return self._sent_back(started, {"code": grant})

  async def _browser_session(self, context: SecurityContext, code: str | None, error: str | None, sign_in_token: str | None, started: dict) -> SignInPage:
    # A browser's sign-in coming back. There is no client address to tell a
    # refusal to: it is RPC's to answer. The code is spent before the binding
    # is judged, so a code sent back through another browser is used up
    # either way; a sign-in that does not bind finds or creates no account.
    # The session is a client's own, keyed to the device key of the start.
    if not self._on_oauth(context):
      await self._refuse(context, AUTHORIZATION, NO_GRANT, CALLBACK)
    if not all(isinstance(started.get(name), str) for name in ("sth", "prv", "non")):
      await self._refuse(context, IDENTITY, INVALID_REQUEST, CALLBACK)
    token = await self._exchanged(context, code, error, started)
    start = self._start(sign_in_token)
    if start is None or not hmac.compare_digest(self._binding(start["sec"]).encode("utf-8"), started["sth"].encode("utf-8")):
      await self._refuse(context, IDENTITY, INVALID_REQUEST, CALLBACK)
    account, claims = await self._identify(context, started["prv"], token, started["non"], CALLBACK)
    session = str(uuid.uuid4()).upper()
    refresh_token, refresh_hash = self._new_refresh(session)
    await self._open_session(session, account, claims, CHANNEL, start["fpr"], refresh_hash, SESSION_SECONDS, await self._users.organization(self._auth_context(), account))
    logger.info("Browser session opened (%s)", started["prv"])
    return SignInPage(client=None, host=None, options=[], redirect="/", refresh_token=refresh_token)

  async def token(self, context: SecurityContext, grant_type: str | None, code: str | None, code_verifier: str | None, redirect_uri: str | None, client_id: str | None, refresh_token: str | None, resource: str | None) -> AccessToken:
    auth = self._auth_context()
    await self._require_text(context, TOKEN, HANDED_TEXT_LENGTH, grant_type, code, code_verifier, redirect_uri, client_id, refresh_token, resource)
    await self._client(context, client_id, TOKEN)
    if resource is not None and resource != self._resource:
      await self._refuse(context, IDENTITY, INVALID_TARGET, TOKEN)
    if grant_type == "authorization_code":
      row = await self._granted_session(context, code, code_verifier, redirect_uri, client_id)
      previous = self._key("mcp-code:" + code)
    elif grant_type == "refresh_token":
      if refresh_token is None:
        await self._refuse(context, IDENTITY, INVALID_REQUEST, TOKEN)
      previous = self._key("mcp-refresh:" + refresh_token)
      row = await self._live_session(context, refresh_token, self._client_fingerprint(client_id), previous, TOKEN, INVALID_GRANT)
    else:
      await self._refuse(context, IDENTITY, INVALID_REQUEST if grant_type is None else UNSUPPORTED_GRANT_TYPE, TOKEN)
    await self._require_enabled(context, row["ref_user_guid"], TOKEN)
    session = row["key_guid"]
    new_token = "%s.%s" % (session, secrets.token_urlsafe(32))
    new_hash = self._key("mcp-refresh:" + new_token)
    affected = await self._database.execute(DBRequest("db:system:accounts:session_rotate:1", {
      "pub_refresh_hash": new_hash,
      "key_guid": session,
      "pub_previous_hash": previous,
    }, auth))
    if affected != 1:
      # The code or the refresh token was spent by another call.
      await self._refuse(context, IDENTITY, INVALID_GRANT, TOKEN)
    now = int(time.time())
    access = jwt.encode({"iss": self._issuer, "aud": self._resource, "sid": session, "iat": now, "exp": now + self._access_seconds},
                        self._access_key(session, new_hash), algorithm=BEARER_ALGORITHM)
    return AccessToken(access_token=access, token_type="Bearer", expires_in=self._access_seconds, refresh_token=new_token)

  # -- The gateway's calls ---------------------------------------------------

  async def resolve_bearer(self, bearer: str) -> SessionAccount:
    row = await self._named_session(bearer)
    return self._verified(bearer, row, self._bearer_key(row["key_guid"], row["pub_refresh_hash"]), {"require_exp": True, "require_iat": True})

  async def resolve_access_token(self, token: str) -> SessionAccount:
    row = await self._named_session(token)
    return self._verified(token, row, self._access_key(row["key_guid"], row["pub_refresh_hash"]),
                          {"require_exp": True, "require_iat": True, "require_aud": True, "require_iss": True}, self._resource, self._issuer)

  async def _named_session(self, bearer: str) -> dict:
    # The live session a token names, before the token itself is proved.
    auth = self._auth_context()
    try:
      header = jwt.get_unverified_header(bearer)
      claims = jwt.get_unverified_claims(bearer)
    except Exception:
      raise CredentialRefused(NO_IDENTITY) from None
    session = claims.get("sid")
    if header.get("alg") != BEARER_ALGORITHM or not isinstance(session, str) or GUID.fullmatch(session) is None:
      raise CredentialRefused(NO_IDENTITY)
    row = await self._read_session(session, auth)
    if row is None:
      raise CredentialRefused(NO_IDENTITY)
    if row["pub_is_live"] is not True:
      raise CredentialRefused(REVOKED)
    return row

  def _verified(self, bearer: str, row: dict, key: str, options: dict, audience: str | None = None, issuer: str | None = None) -> SessionAccount:
    try:
      verified = jwt.decode(bearer, key, algorithms=[BEARER_ALGORITHM], options=options, audience=audience, issuer=issuer)
    except Exception:
      # Expired, or the bearer of a rotated session, which no longer verifies:
      # stale, not forged.
      raise CredentialRefused(REVOKED) from None
    if verified.get("sid") != row["key_guid"]:
      raise CredentialRefused(NO_IDENTITY)
    return SessionAccount(ref_user_guid=row["ref_user_guid"], ref_organization_guid=row["ref_organization_guid"])

  # -- Provider outages ------------------------------------------------------

  async def _guarded(self, name: str, call):
    # One call to a provider, through its breaker. Every exception of the
    # call is the provider not answering; NotImplementedError is a stub
    # saying so and is not a failure.
    state = self._states[name]
    if time.monotonic() < state.open_until:
      raise ServiceUnavailable(PROVIDER_UNAVAILABLE, name)
    reason = "no answer"
    for attempt in range(ATTEMPTS):
      if attempt:
        await asyncio.sleep(BACKOFF_SECONDS)
      try:
        result = await call()
        state.failures = 0
        return result
      except NotImplementedError:
        raise
      except Exception as e:
        reason = type(e).__name__
    state.failures += 1
    if state.failures >= FAILURE_THRESHOLD:
      state.open_until = time.monotonic() + OPEN_SECONDS
      logger.error("%s is unavailable (%s): not called for %d seconds", name, reason, OPEN_SECONDS)
    else:
      logger.warning("%s did not answer (%s)", name, reason)
    raise ServiceUnavailable(PROVIDER_UNAVAILABLE, name)

  async def _published_key(self, name: str, kid: str) -> PublishedKey:
    state = self._states[name]
    key = state.keys.get(kid)
    if key is not None:
      return key
    async with state.loading:
      key = state.keys.get(kid)
      if key is not None:
        return key
      if state.keys and time.monotonic() - state.loaded_at < UNKNOWN_KEY_SECONDS:
        raise ValueError("not signed with a published key")
      await self._load_keys_locked(name)
    key = state.keys.get(kid)
    if key is None:
      raise ValueError("not signed with a published key")
    return key

  async def _load_keys(self, name: str) -> None:
    state = self._states[name]
    if not state.publishes:
      return
    async with state.loading:
      await self._load_keys_locked(name)

  async def _load_keys_locked(self, name: str) -> None:
    # A load that fails raises and leaves the last good set in place.
    state = self._states[name]
    try:
      listed = await self._guarded(name, self._providers[name].fetch_keys)
    except NotImplementedError:
      state.publishes = False
      raise ValueError("the provider publishes no keys") from None
    keys = {key.kid: key for key in listed if isinstance(key, PublishedKey)} if isinstance(listed, list) else {}
    if not keys:
      raise ServiceUnavailable(PROVIDER_UNAVAILABLE, name)
    state.keys = keys
    state.loaded_at = time.monotonic()
    logger.info("%s signing keys loaded (%d)", name, len(keys))

  # -- Internals -------------------------------------------------------------

  def _auth_context(self) -> SecurityContext:
    if self._context is None:
      raise RuntimeError("Auth is not sealed")
    return self._context

  async def _refuse(self, context: SecurityContext, layer: str, reason: str, subject: str) -> None:
    # The denial row under the caller's context, then the refusal. deny()
    # logs its own write failure; the refusal stands either way.
    await self._kernel_security.deny(context, layer, reason, subject)
    raise AccessDenied(layer, reason, subject)

  async def _require_enabled(self, context: SecurityContext, account: str, subject: str) -> None:
    # The decoration read refuses an account that is not found or not
    # enabled; it reads under a context for that account and writes nothing.
    probe = self._kernel_security.mint(self._auth_context().key_guid, account, account, CHANNEL, True, self._service_organization)
    try:
      await self._security.resolve_decoration(probe)
    except Exception:
      await self._refuse(context, AUTHORIZATION, DISABLED_ACCOUNT, subject)

  async def _identify(self, context: SecurityContext, provider: str, token: str, nonce: str | None, subject: str) -> tuple[str, IdentityClaims]:
    # Whose token this is: proved, its account found or created, and enabled.
    # A sign-in the server started must bring its own nonce back.
    auth = self._auth_context()
    identity_provider = self._providers.get(provider)
    if identity_provider is None:
      await self._refuse(context, IDENTITY, NO_IDENTITY, subject)
    try:
      kid = identity_provider.key_id(token)
      key = await self._published_key(provider, kid) if kid is not None else None
      claims = await identity_provider.verify(token, key)
      if not isinstance(claims, IdentityClaims) or claims.provider != provider:
        raise ValueError("the provider answered for another provider")
      if nonce is not None and not hmac.compare_digest((claims.nonce or "").encode("utf-8"), nonce.encode("utf-8")):
        raise ValueError("the token was not issued for this sign-in")
    except ServiceUnavailable:
      # The provider did not answer: not a refusal of the caller, nothing is
      # recorded. RPC answers PROVIDER_UNAVAILABLE.
      logger.warning("Sign-in not possible (%s): the provider is unavailable", provider)
      raise
    except Exception as e:
      logger.warning("Sign-in refused (%s): %s", provider, e)
      await self._refuse(context, IDENTITY, NO_IDENTITY, subject)
    account = await self._users.resolve(auth, claims.provider, claims.subject)
    if account is None:
      account = await self._users.first_seen(auth, claims.provider, claims.subject, claims.tenant, claims.email, claims.display)
    await self._require_enabled(context, account, subject)
    return account, claims

  async def _open_session(self, session: str, account: str, claims: IdentityClaims, channel: str, fingerprint: str, secret_hash: str, lifetime_seconds: int, organization: str) -> None:
    row = await self._database.query(DBRequest("db:system:accounts:session_create:1", {
      "key_guid": session,
      "ref_user_guid": account,
      "ref_identity_guid": deterministic_guid(self._namespace, "system_accounts_identities", "%s.%s" % (claims.provider, claims.subject)),
      "ref_channel_enum_guid": deterministic_guid(self._namespace, "primitives_enums", "security_channel.%s" % channel),
      "pub_fingerprint": fingerprint,
      "pub_refresh_hash": secret_hash,
      "pub_lifetime_seconds": lifetime_seconds,
      "ref_organization_guid": organization,
    }, self._auth_context()))
    if not isinstance(row, dict) or str(row.get("key_guid") or "").upper() != session:
      raise RuntimeError("db:system:accounts:session_create:1 did not answer with the session it created")

  async def _live_session(self, context: SecurityContext, refresh_token: str, fingerprint: str, token_hash: str, subject: str, reason: str) -> dict:
    # The session a refresh token names, live, on the same device or client,
    # with that token as its current one; anything else is refused.
    session, _, rest = refresh_token.partition(".")
    if GUID.fullmatch(session) is None or not rest:
      await self._refuse(context, IDENTITY, reason, subject)
    row = await self._read_session(session, self._auth_context())
    if row is None or row["pub_is_live"] is not True:
      await self._refuse(context, IDENTITY, reason, subject)
    if not hmac.compare_digest(row["pub_fingerprint"].encode("utf-8"), fingerprint.encode("utf-8")):
      await self._refuse(context, IDENTITY, reason, subject)
    if not hmac.compare_digest(row["pub_refresh_hash"], token_hash):
      # Refused, nothing written: the session key is readable in any bearer,
      # so a mismatch proves nothing about who sent it and must not revoke.
      await self._refuse(context, IDENTITY, reason, subject)
    return row

  async def _granted_session(self, context: SecurityContext, code: str | None, code_verifier: str | None, redirect_uri: str | None, client_id: str) -> dict:
    # The session an authorization code opened, when the caller is the client
    # it was issued to and holds the verifier. The rotate makes it single use.
    if code is None or code_verifier is None:
      await self._refuse(context, IDENTITY, INVALID_REQUEST, TOKEN)
    try:
      grant = jwt.decode(code, self._key("oauth-code"), algorithms=[BEARER_ALGORITHM], options={"require_exp": True, "require_iat": True})
    except Exception:
      await self._refuse(context, IDENTITY, INVALID_GRANT, TOKEN)
    challenge = base64.urlsafe_b64encode(hashlib.sha256(code_verifier.encode("ascii")).digest()).rstrip(b"=").decode("ascii")
    if grant["cid"] != client_id or redirect_uri not in (None, grant["uri"]) or not hmac.compare_digest(challenge, grant["cch"]):
      await self._refuse(context, IDENTITY, INVALID_GRANT, TOKEN)
    row = await self._read_session(grant["sid"], self._auth_context())
    if row is None or row["pub_is_live"] is not True:
      await self._refuse(context, IDENTITY, INVALID_GRANT, TOKEN)
    return row

  async def _client(self, context: SecurityContext, client_id: str | None, subject: str) -> dict:
    if client_id is None:
      await self._refuse(context, IDENTITY, INVALID_CLIENT, subject)
    row = await self._database.query(DBRequest("db:system:accounts:client_read:1", {"pub_client_id": client_id}, self._auth_context()))
    if not isinstance(row, dict) or "pub_client_id" not in row:
      raise RuntimeError("db:system:accounts:client_read:1 did not answer")
    if row["pub_client_id"] != client_id or row.get("pub_is_live") is not True:
      # The database compares without case; a client id does not.
      await self._refuse(context, IDENTITY, INVALID_CLIENT, subject)
    if not all(isinstance(row.get(n), str) and row.get(n) for n in ("pub_name", "ref_user_guid", "ref_organization_guid")) or not isinstance(row.get("pub_redirect_uris"), list):
      raise RuntimeError("db:system:accounts:client_read:1 returned a row that is not a client")
    return row

  async def _client_organization(self, context: SecurityContext, client_id: str, account: str) -> str | None:
    # The organization a client ID signs its owner into. A client ID is one
    # account's: anyone else, or an owner who is no longer a member of its
    # organization, is refused and the refusal recorded. None is a refusal.
    try:
      client = await self._client(context, client_id, CALLBACK)
    except AccessDenied:
      return None
    organization = client["ref_organization_guid"].upper()
    if client["ref_user_guid"].upper() != account:
      await self._kernel_security.deny(context, IDENTITY, INVALID_CLIENT, CALLBACK)
      return None
    if await self._organizations.membership(self._auth_context(), organization, account) is None:
      await self._kernel_security.deny(context, AUTHORIZATION, NO_GRANT, CALLBACK)
      return None
    return organization

  def _registered(self, asked: str | None, registered: list[str]) -> str | None:
    # A loopback redirect matches on any port (RFC 8252 7.3). Compared as text,
    # never parsed: parsers disagree on where a crafted one leads.
    for entry in registered:
      if asked == entry:
        return entry
      for loopback in LOOPBACKS:
        if asked is None or not entry.startswith(loopback + "/"):
          continue
        path = entry[len(loopback):]
        port = asked[len(loopback) + 1:len(asked) - len(path)]
        if port.isdigit() and len(port) <= 5 and 1 <= int(port) <= 65535 and asked == "%s:%s%s" % (loopback, port, path):
          return entry
    return None

  def _started(self, state: str | None, label: str) -> dict | None:
    # The sign-in a state carries when it was signed under that label, else None.
    try:
      return jwt.decode(state or "", self._key(label), algorithms=[BEARER_ALGORITHM], options={"require_exp": True, "require_iat": True})
    except Exception:
      return None

  def _start(self, sign_in_token: str | None) -> dict | None:
    # The start a browser holds when its token verifies, unexpired, with a
    # device key and a secret; else None.
    start = self._started(sign_in_token, "session-start")
    if start is None or not isinstance(start.get("fpr"), str) or not isinstance(start.get("sec"), str):
      return None
    return start

  def _binding(self, secret: str) -> str:
    # What a browser's state carries of its start: the secret's hash, never the secret.
    return hashlib.sha256(secret.encode("utf-8")).hexdigest()

  def _on_oauth(self, context: SecurityContext) -> bool:
    # The channel is the context's, minted by the gateway; never anything the caller sent.
    return context.ref_channel_enum_guid == deterministic_guid(self._namespace, "primitives_enums", "security_channel.%s" % OAUTH_CHANNEL)

  async def _exchanged(self, context: SecurityContext, code: str | None, error: str | None, started: dict) -> str:
    # The provider's answer to a sign-in the server started: its code traded
    # for its token, not yet proved.
    name = started["prv"]
    if code is None:
      logger.warning("%s sent a sign-in back without a code: %r", name, (error or "")[:64])
      await self._refuse(context, IDENTITY, NO_IDENTITY, CALLBACK)
    token = await self._guarded(name, lambda: self._providers[name].exchange(code))
    if token is None:
      await self._refuse(context, IDENTITY, NO_IDENTITY, CALLBACK)
    return token

  def _sent_back(self, started: dict, answer: dict) -> SignInPage:
    # The browser returns to the client with the answer, its own state and the issuer (RFC 9207).
    values = {**answer, "iss": self._issuer}
    if started["ste"] is not None:
      values["state"] = started["ste"]
    return SignInPage(client=None, host=None, options=[], redirect="%s%s%s" % (started["uri"], "&" if "?" in started["uri"] else "?", urlencode(values)), refresh_token=None)

  async def _require_text(self, context: SecurityContext, subject: str, limit: int, *values: str | None) -> None:
    for value in values:
      if value is not None and (not isinstance(value, str) or not 0 < len(value) <= limit or not value.isascii() or not value.isprintable()):
        await self._refuse(context, IDENTITY, INVALID_REQUEST, subject)

  async def _read_session(self, session: str, auth: SecurityContext) -> dict | None:
    # One object, always: key_guid is null when there is no such session. No
    # answer is not "no session".
    row = await self._database.query(DBRequest("db:system:accounts:session_read:1", {"key_guid": session}, auth))
    if not isinstance(row, dict) or "key_guid" not in row:
      raise RuntimeError("db:system:accounts:session_read:1 did not answer")
    if row["key_guid"] is None:
      return None
    names = ("key_guid", "ref_user_guid", "ref_organization_guid", "pub_fingerprint", "pub_refresh_hash")
    if not all(isinstance(row.get(n), str) and row.get(n) for n in names) or not isinstance(row.get("pub_is_live"), bool):
      raise RuntimeError("db:system:accounts:session_read:1 returned a row that is not a session")
    row["key_guid"] = row["key_guid"].upper()
    row["ref_user_guid"] = row["ref_user_guid"].upper()
    row["ref_organization_guid"] = row["ref_organization_guid"].upper()
    return row

  def _new_refresh(self, session: str) -> tuple[str, str]:
    token = "%s.%s" % (session, secrets.token_urlsafe(32))
    return token, self._hash(token)

  def _key(self, label: str) -> str:
    return hmac.new(self._secret, label.encode("utf-8"), hashlib.sha256).hexdigest()

  def _hash(self, refresh_token: str) -> str:
    return self._key(refresh_token)

  def _bearer_key(self, session: str, refresh_hash: str) -> str:
    return self._key("bearer:%s:%s" % (session, refresh_hash))

  def _access_key(self, session: str, refresh_hash: str) -> str:
    return self._key("mcp-bearer:%s:%s" % (session, refresh_hash))

  def _client_fingerprint(self, client_id: str) -> str:
    return "mcp:" + client_id

  def _bearer(self, session: str, refresh_hash: str) -> str:
    now = int(time.time())
    return jwt.encode({"sid": session, "iat": now, "exp": now + BEARER_SECONDS}, self._bearer_key(session, refresh_hash), algorithm=BEARER_ALGORITHM)
