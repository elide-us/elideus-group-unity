import logging
import uuid

import aiohttp
from jose import jwt

from . import BaseIdentityProvider, IdentityClaims, PublishedKey

logger = logging.getLogger(__name__.split('.')[-1])

# ----------------------------------------------------------------------------
# MicrosoftIdentityProvider
# ----------------------------------------------------------------------------
# The MICROSOFT member of identity_provider: a personal Microsoft account
# (MSA) signed in through the consumers authority. The client signs in and
# brings the id_token; this provider reads it and proves it with the key the
# executor hands it. Nothing is exchanged with Microsoft but its published
# signing keys.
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
#   preferred_username.
# ----------------------------------------------------------------------------

PROVIDER = "MICROSOFT"
CONSUMERS_TENANT = "9188040d-6c67-4c5b-b112-36a304b66dad"
ISSUER = "https://login.microsoftonline.com/%s/v2.0" % CONSUMERS_TENANT
KEYS_URL = "https://login.microsoftonline.com/consumers/discovery/v2.0/keys"
ALGORITHM = "RS256"
TOKEN_LENGTH = 16384
TIMEOUT_SECONDS = 10


class MicrosoftIdentityProvider(BaseIdentityProvider):
  def __init__(self, client_id: str):
    if not isinstance(client_id, str) or not client_id:
      raise ValueError("the Microsoft identity provider needs the app registration's client id")
    self._client_id = client_id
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
    return IdentityClaims(provider=PROVIDER, subject=subject, tenant=CONSUMERS_TENANT, email=email, display=display or subject)
