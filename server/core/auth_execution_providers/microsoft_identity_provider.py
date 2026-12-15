import logging
import uuid
from urllib.parse import urlencode

import aiohttp
from jose import jwt

from . import BaseIdentityProvider, IdentityClaims, PublishedKey

logger = logging.getLogger(__name__.split('.')[-1])

# ----------------------------------------------------------------------------
# MicrosoftIdentityProvider
# ----------------------------------------------------------------------------
# The MICROSOFT member of identity_provider: a personal Microsoft account
# (MSA) signed in through the consumers authority. Either the client signs in
# and brings the id_token, or, for an MCP client, the server sends the browser
# to Microsoft and trades the code that comes back (client secret, the
# redirect ENTRA_AUTH_REDIRECT). Both end in the same proof of the id_token.
#
#   connect()      open the HTTP session (one timeout for every call)
#   disconnect()   close it
#   fetch_keys()   one GET of the consumers tenant's published keys; the RSA
#                  keys of the answer as PublishedKey. Anything but a 200
#                  with at least one key raises.
#   key_id(token)  the kid of the token's header; ValueError unless the token
#                  is text no longer than TOKEN_LENGTH whose header names
#                  RS256 and a key id
#   verify(token, key), deny path first; a failure raises ValueError, whose
#   text never carries the token:
#     a key was handed in
#     the signature verifies with it, the algorithm is RS256, the issuer is
#     the consumers tenant, the audience is this app registration
#     (ENTRA_CLIENT_ID), and it has not expired and is not used early
#     the tid claim is the consumers tenant, and the oid claim is a GUID
#   Then IdentityClaims: subject = oid in upper case, tenant = tid, email =
#   the email claim or preferred_username, display = name or
#   preferred_username, nonce = the nonce claim.
#   sign_in_address(state, nonce)   the consumers authorize address
#   exchange(code)   one POST to the token address; a code Microsoft refuses
#                    (invalid_grant) is None, anything else but a 200 raises.
#                    The code and the secret are never logged.
# ----------------------------------------------------------------------------

PROVIDER = "MICROSOFT"
CONSUMERS_TENANT = "9188040d-6c67-4c5b-b112-36a304b66dad"
ISSUER = "https://login.microsoftonline.com/%s/v2.0" % CONSUMERS_TENANT
KEYS_URL = "https://login.microsoftonline.com/consumers/discovery/v2.0/keys"
AUTHORIZE_URL = "https://login.microsoftonline.com/consumers/oauth2/v2.0/authorize"
TOKEN_URL = "https://login.microsoftonline.com/consumers/oauth2/v2.0/token"
SCOPE = "openid profile email"
ALGORITHM = "RS256"
TOKEN_LENGTH = 16384
TIMEOUT_SECONDS = 10


class MicrosoftIdentityProvider(BaseIdentityProvider):
  def __init__(self, client_id: str, client_secret: str, redirect: str):
    if not all(isinstance(value, str) and value for value in (client_id, client_secret, redirect)):
      raise ValueError("the Microsoft identity provider needs the app registration's client id, secret and redirect")
    self._client_id = client_id
    self._client_secret = client_secret
    self._redirect = redirect
    self._session: aiohttp.ClientSession | None = None

  async def connect(self):
    self._session = aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=TIMEOUT_SECONDS))

  async def disconnect(self):
    session, self._session = self._session, None
    if session is not None:
      await session.close()

  async def fetch_keys(self) -> list[PublishedKey]:
    if self._session is None:
      raise RuntimeError("the Microsoft identity provider is not connected")
    async with self._session.get(KEYS_URL) as response:
      if response.status != 200:
        raise RuntimeError("Microsoft signing keys answered %d" % response.status)
      document = await response.json()
    listed = document.get("keys") if isinstance(document, dict) else None
    keys = []
    for entry in listed or []:
      if not isinstance(entry, dict) or entry.get("kty") != "RSA":
        continue
      try:
        keys.append(PublishedKey.model_validate(entry))
      except Exception:
        continue
    if not keys:
      raise RuntimeError("Microsoft published no signing keys")
    return keys

  def key_id(self, token: str) -> str | None:
    if not isinstance(token, str) or not token or len(token) > TOKEN_LENGTH:
      raise ValueError("not an id_token")
    try:
      header = jwt.get_unverified_header(token)
    except Exception:
      raise ValueError("not an id_token") from None
    if header.get("alg") != ALGORITHM or not isinstance(header.get("kid"), str) or not header["kid"]:
      raise ValueError("id_token is not signed with a published key")
    return header["kid"]

  async def verify(self, token: str, key: PublishedKey | None) -> IdentityClaims:
    if not isinstance(key, PublishedKey):
      raise ValueError("id_token is not signed with a published key")
    try:
      claims = jwt.decode(
        token,
        key.model_dump(exclude_none=True),
        algorithms=[ALGORITHM],
        audience=self._client_id,
        issuer=ISSUER,
        options={"verify_at_hash": False, "require_exp": True, "require_iat": True},
      )
    except Exception as e:
      raise ValueError("id_token does not verify (%s)" % type(e).__name__) from None
    if claims.get("tid") != CONSUMERS_TENANT:
      raise ValueError("id_token is not from the consumers tenant")
    try:
      subject = str(uuid.UUID(str(claims.get("oid")))).upper()
    except Exception:
      raise ValueError("id_token has no object id") from None
    username = claims.get("preferred_username") if isinstance(claims.get("preferred_username"), str) else None
    email = claims.get("email") if isinstance(claims.get("email"), str) else username
    display = claims.get("name") if isinstance(claims.get("name"), str) and claims.get("name").strip() else username
    nonce = claims.get("nonce") if isinstance(claims.get("nonce"), str) else None
    return IdentityClaims(provider=PROVIDER, subject=subject, tenant=CONSUMERS_TENANT, email=email, display=display or subject, nonce=nonce)

  def sign_in_address(self, state: str, nonce: str) -> str:
    return "%s?%s" % (AUTHORIZE_URL, urlencode({
      "client_id": self._client_id,
      "response_type": "code",
      "response_mode": "query",
      "redirect_uri": self._redirect,
      "scope": SCOPE,
      "state": state,
      "nonce": nonce,
      "prompt": "select_account",
    }))

  async def exchange(self, code: str) -> str | None:
    if self._session is None:
      raise RuntimeError("the Microsoft identity provider is not connected")
    async with self._session.post(TOKEN_URL, data={
      "client_id": self._client_id,
      "client_secret": self._client_secret,
      "grant_type": "authorization_code",
      "code": code,
      "redirect_uri": self._redirect,
      "scope": SCOPE,
    }) as response:
      document = await response.json()
      status = response.status
    document = document if isinstance(document, dict) else {}
    if status != 200:
      # Microsoft's error name and numbers only: a wrong secret or redirect shows here.
      logger.error("Microsoft refused the code exchange (%d): %s %s", status, document.get("error"), document.get("error_codes"))
      if document.get("error") == "invalid_grant":
        return None
      raise RuntimeError("Microsoft token exchange answered %d" % status)
    token = document.get("id_token")
    if not isinstance(token, str) or not token:
      raise RuntimeError("Microsoft answered the exchange with no id_token")
    return token
