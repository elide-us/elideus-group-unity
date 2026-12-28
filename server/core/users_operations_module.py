import logging
import re
import unicodedata

from fastapi import FastAPI

from server.kernel import BaseModule, SecurityContext
from .users_execution_module import UsersExecutionModule

logger = logging.getLogger(__name__.split('.')[-1])

# ----------------------------------------------------------------------------
# UsersOperationsModule
# ----------------------------------------------------------------------------
# Manager (Operations) for the Users component: the public contract for
# accounts and the identity links that tie a provider identity to one. The
# sign-in path asks it which account an identity is, and hands it an identity
# it has never seen.
#
# It takes the identity as the provider's member name and the subject already
# normalized by the identity provider, and refuses anything else with
# ValueError before the executor is reached. The provider is a name exactly
# as the identity_provider enum spells it (upper case; nothing is folded or
# trimmed). The subject is a GUID in its canonical 8-4-4-4-12 form and not the
# nil GUID. A display is required and must have something to show; a tenant
# and an email are optional; a control character, text that cannot be stored
# or text longer than its column is refused, never cut.
# It decides nothing about who may sign in and holds no session: it maps, and
# it creates. It says nothing about whether an account is enabled: the
# decoration read refuses a disabled account (SecurityOperationsModule).
#
# -- Contract ----------------------------------------------------------------
#   resolve(context, provider, subject) -> str | None
#     The account linked to that provider identity, or None when there is no
#     link.
#   first_seen(context, provider, subject, tenant, email, display) -> str
#     The account of an identity seen for the first time: created with its
#     link and what a new account holds, in one transaction. An identity that
#     is already linked answers with its account and writes nothing.
#     The account key is for the caller inside the server: never for a
#     client, never for a log.
#   organization(context, user_guid) -> str
#     The account's home organization.
#
# -- Dependencies ------------------------------------------------------------
#   UsersExecutionModule
# ----------------------------------------------------------------------------

# The column sizes of system_accounts_users and system_accounts_identities (UTF-16 units).
DISPLAY_LENGTH = 128
EMAIL_LENGTH = 256
TENANT_LENGTH = 64

# An enum member name, and a GUID in its canonical form: ASCII only.
PROVIDER_NAME = re.compile(r"[A-Z][A-Z0-9_]*")
SUBJECT_GUID = re.compile(r"[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}")
NIL_GUID = "00000000-0000-0000-0000-000000000000"


class UsersOperationsModule(BaseModule):
  def __init__(self, app: FastAPI):
    super().__init__(app)
    self._execution: UsersExecutionModule | None = None

  async def startup(self):
    self._execution = self.get_module(UsersExecutionModule)
    await self._execution.await_ready()
    self.raise_ready()

  async def resolve(self, context: SecurityContext, provider: str, subject: str) -> str | None:
    provider, subject = self._identity(provider, subject)
    return await self._execution.resolve(context, provider, subject)

  async def first_seen(self, context: SecurityContext, provider: str, subject: str, tenant: str | None, email: str | None, display: str) -> str:
    provider, subject = self._identity(provider, subject)
    display = self._text(display, DISPLAY_LENGTH, "display")
    if display is None:
      raise ValueError("an account needs a display")
    tenant = self._text(tenant, TENANT_LENGTH, "tenant")
    email = self._text(email, EMAIL_LENGTH, "email")
    return await self._execution.first_seen(context, provider, subject, tenant, email, display)

  async def organization(self, context: SecurityContext, user_guid: str) -> str:
    return await self._execution.organization(context, user_guid)

  def _identity(self, provider: str, subject: str) -> tuple[str, str]:
    # Exact forms only: nothing is trimmed, folded or converted on the way in.
    if not isinstance(provider, str) or PROVIDER_NAME.fullmatch(provider) is None:
      raise ValueError("an identity's provider is an identity_provider member name")
    if not isinstance(subject, str) or SUBJECT_GUID.fullmatch(subject) is None:
      raise ValueError("an identity's subject is a GUID")
    subject = subject.upper()
    if subject == NIL_GUID:
      raise ValueError("an identity's subject is not the nil GUID")
    return provider, subject

  def _text(self, value: str | None, limit: int, name: str) -> str | None:
    # A value with nothing to show (empty, or only spaces and format marks)
    # is no value. A control character, text that cannot be stored, or text
    # longer than its column (NVARCHAR counts UTF-16 units) is refused, never
    # cut.
    if value is None:
      return None
    if not isinstance(value, str):
      raise ValueError("%s is text" % name)
    value = value.strip()
    if any(unicodedata.category(ch) == "Cc" for ch in value):
      raise ValueError("%s holds a control character" % name)
    if all(unicodedata.category(ch)[0] in "ZC" for ch in value):
      return None
    try:
      units = len(value.encode("utf-16-le")) // 2
    except UnicodeEncodeError:
      raise ValueError("%s is not text that can be stored" % name) from None
    if units > limit:
      raise ValueError("%s is longer than %d" % (name, limit))
    return value

  async def on_seal(self):
    pass

  async def on_unseal(self):
    pass

  async def shutdown(self):
    self._execution = None
