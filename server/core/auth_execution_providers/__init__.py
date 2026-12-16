import logging

from pydantic import BaseModel

from server.kernel import BaseProvider

logger = logging.getLogger(__name__.split('.')[-1])

# ----------------------------------------------------------------------------
# IdentityClaims, PublishedKey (future models): Defined here as stubs until
# the Setup package generates Pydantic models from the database.
# ----------------------------------------------------------------------------
# IdentityClaims: what an identity provider proved. provider is the
# identity_provider member name, subject the provider's subject normalized to
# a GUID in upper case; nonce the value the sign-in was started with, when the
# token carries one.
# PublishedKey: one RSA signing key a provider publishes, as a JWK.

class IdentityClaims(BaseModel):
  provider: str
  subject: str
  tenant: str | None = None
  email: str | None = None
  display: str
  nonce: str | None = None


class PublishedKey(BaseModel):
  kid: str
  kty: str
  n: str
  e: str
  alg: str | None = None
  use: str | None = None


# ----------------------------------------------------------------------------
# BaseIdentityProvider
# ----------------------------------------------------------------------------
# Provider contract for one identity provider: one <name>_identity_provider
# per issuer, the stem upper-cased being its identity_provider member name. A
# provider is constructed with the values it needs, never with modules. It
# translates between the provider's formats and ours and decides nothing:
# when to call it, how often, and what to do when it does not answer are the
# Auth executor's.
#
#   connect() -> None       open its client (the executor calls it at seal)
#   disconnect() -> None    close it (at unseal)
#   fetch_keys() -> list[PublishedKey]
#                           ONE call for the provider's published signing
#                           keys, as they are now. Raises when the provider
#                           does not answer or the answer is not a key set.
#   key_id(token) -> str | None
#                           [sync] the id of the published key that signed
#                           the token; None when this provider's tokens are
#                           not proved by a published key. Raises ValueError
#                           on text that is not one of its tokens.
#   verify(token, key) -> IdentityClaims
#                           prove the token (with that key, when it has one)
#                           and read the identity off it. Raises ValueError
#                           on anything it cannot prove.
#   sign_in_address(state, nonce) -> str
#                           [sync] where the browser goes to sign in when the
#                           server brings the token itself (the MCP sign-in).
#   exchange(code) -> str | None
#                           ONE call trading the code the provider sent back
#                           for its token. None when the provider refuses the
#                           code; raises when it does not answer.
# The defaults raise: a provider that does not implement them is a stub, and
# a sign-in through a stub fails loud.
# ----------------------------------------------------------------------------

class BaseIdentityProvider(BaseProvider):
  async def connect(self):
    pass

  async def disconnect(self):
    pass

  async def fetch_keys(self) -> list[PublishedKey]:
    raise NotImplementedError("identity provider %s publishes no keys (stub provider)" % type(self).__name__)

  def key_id(self, token: str) -> str | None:
    raise NotImplementedError("identity provider %s does not read tokens (stub provider)" % type(self).__name__)

  async def verify(self, token: str, key: PublishedKey | None) -> IdentityClaims:
    raise NotImplementedError("identity provider %s does not verify tokens (stub provider)" % type(self).__name__)

  def sign_in_address(self, state: str, nonce: str) -> str:
    raise NotImplementedError("identity provider %s has no sign-in address (stub provider)" % type(self).__name__)

  async def exchange(self, code: str) -> str | None:
    raise NotImplementedError("identity provider %s does not exchange codes (stub provider)" % type(self).__name__)
