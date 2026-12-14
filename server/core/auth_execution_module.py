import asyncio
import hashlib
import hmac
import logging
import re
import secrets
import time
import uuid
from dataclasses import dataclass, field

from fastapi import FastAPI
from jose import jwt
from pydantic import BaseModel

from server.kernel import AccessDenied, BaseModule, SecurityContext, ServiceUnavailable
from server.kernel.database_operations_module import DatabaseOperationsModule, DBRequest
from server.kernel.environment_variables_module import EnvironmentVariablesModule
from server.kernel.kernel_security_operations_module import KernelSecurityOperationsModule
from server.helpers import deterministic_guid, discover_classes
from .auth_execution_providers import BaseIdentityProvider, IdentityClaims, PublishedKey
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
# -- Contexts ----------------------------------------------------------------
# Auth's own database work (the session rows, first-seen) runs under one
# context minted at seal: actor and principal the SYSTEM automation account,
# channel RPC, sealed (Aaron 2026-12-04, choice 2). A refusal is recorded
# under the CALLER's context (deny), then AccessDenied is raised for RPC to
# answer; resolve_bearer records nothing (CredentialRefused, the gateway
# records). No token, refresh token or account key is ever logged.
#
# -- Provider outages --------------------------------------------------------
# Only sign_in reaches an identity provider; refresh, sign_out and every
# bearer request use the session alone, so an outage stops new sign-ins and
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
#   sign_in(context, provider, token, fingerprint) -> SessionTokens
#   refresh(context, refresh_token, fingerprint) -> SessionTokens
#   sign_out(context, refresh_token, fingerprint) -> None
#   resolve_bearer(bearer) -> str        the account key; raises CredentialRefused
#
# -- Dependencies ------------------------------------------------------------
#   DatabaseOperationsModule
#   EnvironmentVariablesModule (NS_HASH, JWT_SECRET, ENTRA_CLIENT_ID)
#   KernelSecurityOperationsModule (mint, deny)
#   SecurityOperationsModule (resolve_decoration: a disabled account is refused)
#   UsersOperationsModule (resolve, first_seen)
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
SIGN_IN = "urn:auth:session:sign_in:1"
REFRESH = "urn:auth:session:refresh:1"
SIGN_OUT = "urn:auth:session:sign_out:1"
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


class AuthExecutionModule(BaseModule):
  def __init__(self, app: FastAPI):
    super().__init__(app)
    self._database: DatabaseOperationsModule | None = None
    self._kernel_security: KernelSecurityOperationsModule | None = None
    self._security: SecurityOperationsModule | None = None
    self._users: UsersOperationsModule | None = None
    self._providers: dict[str, BaseIdentityProvider] = {}
    self._states: dict[str, _ProviderState] = {}
    self._namespace: uuid.UUID | None = None
    self._secret: bytes = b""
    self._context: SecurityContext | None = None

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
    self._namespace = uuid.UUID(env.get("NS_HASH"))
    secret = env.get("JWT_SECRET")
    if not secret:
      raise RuntimeError("JWT_SECRET is not set: Auth cannot sign sessions")
    self._secret = secret.encode("utf-8")
    client_id = env.get("ENTRA_CLIENT_ID")
    if not client_id:
      raise RuntimeError("ENTRA_CLIENT_ID is not set: Auth has no app registration")
    for stem, provider in discover_classes(f"{__package__}.auth_execution_providers", "_provider").items():
      if not stem.endswith(PROVIDER_SUFFIX):
        raise ImportError("identity provider '%s' is not named <provider>%s" % (stem, PROVIDER_SUFFIX))
      name = stem.removesuffix(PROVIDER_SUFFIX)
      self._providers[name.upper()] = provider(client_id) if name == MICROSOFT else provider()
      self._states[name.upper()] = _ProviderState()
    logger.info("Identity providers: %s", ", ".join(sorted(self._providers)))
    self.raise_ready()

  async def on_seal(self):
    system = deterministic_guid(self._namespace, "system_accounts_users", SYSTEM_ACCOUNT)
    self._context = self._kernel_security.mint(None, system, system, CHANNEL, True)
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
    self._users = None
    self._security = None
    self._kernel_security = None
    self._database = None

  # -- RPC functions ---------------------------------------------------------

  async def sign_in(self, context: SecurityContext, provider: str, token: str, fingerprint: str) -> SessionTokens:
    auth = self._auth_context()
    identity_provider = self._providers.get(provider)
    if identity_provider is None:
      await self._refuse(context, IDENTITY, NO_IDENTITY, SIGN_IN)
    try:
      kid = identity_provider.key_id(token)
      key = await self._published_key(provider, kid) if kid is not None else None
      claims = await identity_provider.verify(token, key)
      if not isinstance(claims, IdentityClaims) or claims.provider != provider:
        raise ValueError("the provider answered for another provider")
    except ServiceUnavailable:
      # The provider did not answer: not a refusal of the caller, nothing is
      # recorded. RPC answers PROVIDER_UNAVAILABLE.
      logger.warning("Sign-in not possible (%s): the provider is unavailable", provider)
      raise
    except Exception as e:
      logger.warning("Sign-in refused (%s): %s", provider, e)
      await self._refuse(context, IDENTITY, NO_IDENTITY, SIGN_IN)
    account = await self._users.resolve(auth, claims.provider, claims.subject)
    if account is None:
      account = await self._users.first_seen(auth, claims.provider, claims.subject, claims.tenant, claims.email, claims.display)
    await self._require_enabled(context, account, SIGN_IN)
    session = str(uuid.uuid4()).upper()
    refresh_token, refresh_hash = self._new_refresh(session)
    row = await self._database.query(DBRequest("db:system:accounts:session_create:1", {
      "key_guid": session,
      "ref_user_guid": account,
      "ref_identity_guid": deterministic_guid(self._namespace, "system_accounts_identities", "%s.%s" % (claims.provider, claims.subject)),
      "ref_channel_enum_guid": deterministic_guid(self._namespace, "primitives_enums", "security_channel.%s" % CHANNEL),
      "pub_fingerprint": fingerprint,
      "pub_refresh_hash": refresh_hash,
      "pub_lifetime_seconds": SESSION_SECONDS,
    }, auth))
    if not isinstance(row, dict) or str(row.get("key_guid") or "").upper() != session:
      raise RuntimeError("db:system:accounts:session_create:1 did not answer with the session it created")
    logger.info("Session opened (%s)", provider)
    return SessionTokens(bearer=self._bearer(session, refresh_hash), refresh_token=refresh_token, expires_in=BEARER_SECONDS)

  async def refresh(self, context: SecurityContext, refresh_token: str, fingerprint: str) -> SessionTokens:
    auth = self._auth_context()
    row = await self._live_session(context, refresh_token, fingerprint, REFRESH)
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
    row = await self._live_session(context, refresh_token, fingerprint, SIGN_OUT)
    affected = await self._database.execute(DBRequest("db:system:accounts:session_revoke:1", {"key_guid": row["key_guid"]}, auth))
    if affected != 1:
      await self._refuse(context, IDENTITY, REVOKED, SIGN_OUT)
    logger.info("Session closed")

  # -- The gateway's call ----------------------------------------------------

  async def resolve_bearer(self, bearer: str) -> str:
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
    try:
      verified = jwt.decode(bearer, self._bearer_key(session, row["pub_refresh_hash"]), algorithms=[BEARER_ALGORITHM],
                            options={"require_exp": True, "require_iat": True})
    except Exception:
      # Expired, or the bearer of a rotated session, which no longer verifies:
      # stale, not forged.
      raise CredentialRefused(REVOKED) from None
    if verified.get("sid") != session:
      raise CredentialRefused(NO_IDENTITY)
    return row["ref_user_guid"]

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
    probe = self._kernel_security.mint(self._auth_context().key_guid, account, account, CHANNEL, True)
    try:
      await self._security.resolve_decoration(probe)
    except Exception:
      await self._refuse(context, AUTHORIZATION, DISABLED_ACCOUNT, subject)

  async def _live_session(self, context: SecurityContext, refresh_token: str, fingerprint: str, subject: str) -> dict:
    # The session a refresh token names, live, on the same device, with that
    # token as its current one; anything else is refused.
    session, _, rest = refresh_token.partition(".")
    if GUID.fullmatch(session) is None or not rest:
      await self._refuse(context, IDENTITY, REVOKED, subject)
    row = await self._read_session(session, self._auth_context())
    if row is None or row["pub_is_live"] is not True:
      await self._refuse(context, IDENTITY, REVOKED, subject)
    if not hmac.compare_digest(row["pub_fingerprint"].encode("utf-8"), fingerprint.encode("utf-8")):
      await self._refuse(context, IDENTITY, REVOKED, subject)
    if not hmac.compare_digest(row["pub_refresh_hash"], self._hash(refresh_token)):
      # Refused, nothing written: the session key is readable in any bearer,
      # so a mismatch proves nothing about who sent it and must not revoke.
      await self._refuse(context, IDENTITY, REVOKED, subject)
    return row

  async def _read_session(self, session: str, auth: SecurityContext) -> dict | None:
    # One object, always: key_guid is null when there is no such session. No
    # answer is not "no session".
    row = await self._database.query(DBRequest("db:system:accounts:session_read:1", {"key_guid": session}, auth))
    if not isinstance(row, dict) or "key_guid" not in row:
      raise RuntimeError("db:system:accounts:session_read:1 did not answer")
    if row["key_guid"] is None:
      return None
    names = ("key_guid", "ref_user_guid", "pub_fingerprint", "pub_refresh_hash")
    if not all(isinstance(row.get(n), str) and row.get(n) for n in names) or not isinstance(row.get("pub_is_live"), bool):
      raise RuntimeError("db:system:accounts:session_read:1 returned a row that is not a session")
    row["key_guid"] = row["key_guid"].upper()
    row["ref_user_guid"] = row["ref_user_guid"].upper()
    return row

  def _new_refresh(self, session: str) -> tuple[str, str]:
    token = "%s.%s" % (session, secrets.token_urlsafe(32))
    return token, self._hash(token)

  def _hash(self, refresh_token: str) -> str:
    return hmac.new(self._secret, refresh_token.encode("utf-8"), hashlib.sha256).hexdigest()

  def _bearer_key(self, session: str, refresh_hash: str) -> str:
    return hmac.new(self._secret, ("bearer:%s:%s" % (session, refresh_hash)).encode("utf-8"), hashlib.sha256).hexdigest()

  def _bearer(self, session: str, refresh_hash: str) -> str:
    now = int(time.time())
    return jwt.encode({"sid": session, "iat": now, "exp": now + BEARER_SECONDS}, self._bearer_key(session, refresh_hash), algorithm=BEARER_ALGORITHM)
