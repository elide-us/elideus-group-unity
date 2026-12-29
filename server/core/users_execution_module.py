import logging
import uuid

from fastapi import FastAPI

from server.kernel import AccessDenied, BaseModule, SecurityContext
from server.kernel.database_operations_module import DatabaseOperationsModule, DBRequest
from server.kernel.environment_variables_module import EnvironmentVariablesModule
from server.kernel.kernel_enum_module import KernelEnumModule
from server.kernel.kernel_security_operations_module import KernelSecurityOperationsModule
from server.helpers import deterministic_guid
from .organizations_operations_module import OrganizationsOperationsModule

logger = logging.getLogger(__name__.split('.')[-1])

# ----------------------------------------------------------------------------
# UsersExecutionModule
# ----------------------------------------------------------------------------
# Executor (Execution) for the Users component: the account rows and the
# identity links that say which provider identity is which account
# (system_accounts_identities). Users has no provider layer: it has no external
# client, so this module dispatches the account operations itself through
# DatabaseOperationsModule.
#
# A provider is a member of the identity_provider enum: a name the enum does
# not have is refused (ValueError) before anything is read or written. The
# member names are read once at startup and kept, so a flush of the kernel's
# enum cache does not stop sign-in; a new member is seen at the next restart.
#
# resolve reads one link. The operation always answers with one object whose
# account is null when there is no link, so None from here means exactly "no
# link"; an operation that does not answer is an error, never "no link".
# Nothing here supplies an account in a link's place.
#
# first_seen is the hook the sign-in path calls when resolve found nothing.
# One operation, one transaction, writes the account (INTERACTIVE, random
# key, enabled), its identity link (key by formula over the provider and the
# subject) and what a new account holds (Aaron 2026-11-14): ROLE_REGISTERED
# and ENTITLEMENT_PUBLIC, granted under the caller's context. The same
# transaction writes the account's home organization (kind PERSONAL, its
# external id the account key, its name the display) and the account's
# membership of it as MANAGER, numbered by the Organizations component. Every
# row is operational data: no package. A grant row names the context that granted
# it, so that context's row is recorded first
# (KernelSecurityOperationsModule.record); a row write that fails may still
# have landed, so the grants' foreign key to it decides. A subject that is
# already linked is not first-seen: its account is returned and nothing is
# written. When the write fails the whole of it rolled back; if another unit
# of work linked the identity in between, that account is returned, otherwise
# the failure is raised.
#
# -- Contract ----------------------------------------------------------------
#   resolve(context, provider, subject) -> str | None
#   first_seen(context, provider, subject, tenant, email, display) -> str
#     provider is an identity_provider member name; subject is the normalized
#     subject, a GUID in upper case. The account key goes back to the caller
#     and is never logged.
#   organization(context, user_guid) -> str
#     The account's home organization: where it works when its sign-in names
#     no other.
#
# -- Dependencies ------------------------------------------------------------
#   DatabaseOperationsModule
#   EnvironmentVariablesModule (NS_HASH: the keys by formula)
#   KernelEnumModule (the identity_provider members)
#   KernelSecurityOperationsModule (record)
#   OrganizationsOperationsModule (number: the membership's record number)
# ----------------------------------------------------------------------------

# The enum a provider name is a member of.
PROVIDERS = "identity_provider"

# What a first-seen account is, and what it holds.
ACCOUNT_KIND = "INTERACTIVE"
DEFAULT_ROLE = "ROLE_REGISTERED"
DEFAULT_ENTITLEMENT = "ENTITLEMENT_PUBLIC"


class UsersExecutionModule(BaseModule):
  def __init__(self, app: FastAPI):
    super().__init__(app)
    self._database: DatabaseOperationsModule | None = None
    self._kernel_security: KernelSecurityOperationsModule | None = None
    self._organizations: OrganizationsOperationsModule | None = None
    self._namespace: uuid.UUID | None = None
    self._providers: frozenset[str] = frozenset()

  async def startup(self):
    self._database = self.get_module(DatabaseOperationsModule)
    await self._database.await_ready()
    env = self.get_module(EnvironmentVariablesModule)
    await env.await_ready()
    self._namespace = uuid.UUID(env.get("NS_HASH"))
    enums = self.get_module(KernelEnumModule)
    await enums.await_ready()
    members = enums.get(PROVIDERS)
    self._providers = frozenset(members.__members__) if members is not None else frozenset()
    if not self._providers:
      logger.error("Enum %s has no members: every identity provider is refused", PROVIDERS)
    self._kernel_security = self.get_module(KernelSecurityOperationsModule)
    await self._kernel_security.await_ready()
    self._organizations = self.get_module(OrganizationsOperationsModule)
    await self._organizations.await_ready()
    self.raise_ready()

  async def resolve(self, context: SecurityContext, provider: str, subject: str) -> str | None:
    # Parameter order is the operation's input model order.
    row = await self._database.query(DBRequest("db:system:accounts:identity_read_by_subject:1", {
      "ref_provider_enum_guid": self._provider(provider),
      "pub_subject": subject,
    }, context))
    # One object, always. No answer is not "no link".
    if not isinstance(row, dict) or "ref_user_guid" not in row:
      raise RuntimeError("db:system:accounts:identity_read_by_subject:1 did not answer")
    user_guid = row["ref_user_guid"]
    if user_guid is None:
      return None
    if not isinstance(user_guid, str) or not user_guid:
      raise RuntimeError("db:system:accounts:identity_read_by_subject:1 returned a row that is not an identity link")
    return user_guid.upper()

  async def first_seen(self, context: SecurityContext, provider: str, subject: str, tenant: str | None, email: str | None, display: str) -> str:
    existing = await self.resolve(context, provider, subject)
    if existing is not None:
      return existing
    # The grants name this context as the one that granted them: its row
    # first. A row write that fails may still have landed (an insert that
    # committed and was not acknowledged), so the grants' foreign key to it
    # decides: without the row the whole write below is refused.
    try:
      await self._kernel_security.record(context)
    except AccessDenied:
      raise
    except Exception as e:
      logger.error("Context row write failed before a first-seen write: %s", type(e).__name__)
    user_guid = str(uuid.uuid4()).upper()
    # Parameter order is the operation's input model order.
    params = {
      "key_guid": deterministic_guid(self._namespace, "system_accounts_identities", "%s.%s" % (provider, subject)),
      "ref_user_guid": user_guid,
      "ref_kind_enum_guid": self._member("account_kind", ACCOUNT_KIND),
      "pub_email": email,
      "pub_display": display,
      "ref_provider_enum_guid": self._provider(provider),
      "pub_subject": subject,
      "pub_tenant": tenant,
      "ref_role_grant_guid": deterministic_guid(self._namespace, "system_accounts_roles", "%s.%s" % (user_guid, DEFAULT_ROLE)),
      "ref_role_guid": deterministic_guid(self._namespace, "service_security_roles", DEFAULT_ROLE),
      "ref_entitlement_grant_guid": deterministic_guid(self._namespace, "system_accounts_entitlements", "%s.%s" % (user_guid, DEFAULT_ENTITLEMENT)),
      "ref_entitlement_guid": deterministic_guid(self._namespace, "service_security_entitlements", DEFAULT_ENTITLEMENT),
      "ref_granted_context_guid": context.key_guid,
      "ref_organization_guid": str(uuid.uuid4()).upper(),
      "ref_organization_kind_enum_guid": self._member("organization_kind", "PERSONAL"),
      "ref_membership_guid": str(uuid.uuid4()).upper(),
      "ref_member_role_enum_guid": self._member("organization_role", "MANAGER"),
      "pub_record_number": await self._organizations.number(context),
    }
    try:
      row = await self._database.query(DBRequest("db:system:accounts:identity_first_seen:1", params, context))
    except AccessDenied:
      raise
    except Exception as e:
      # The write is one transaction: it rolled back whole. The error text can
      # carry the subject, so only its type is logged.
      logger.error("First-seen write failed (%s): %s", provider, type(e).__name__)
      existing = await self.resolve(context, provider, subject)
      if existing is not None:
        return existing
      raise RuntimeError("db:system:accounts:identity_first_seen:1 failed") from None
    created = row.get("key_guid") if isinstance(row, dict) else None
    if not isinstance(created, str) or created.upper() != user_guid:
      raise RuntimeError("db:system:accounts:identity_first_seen:1 did not answer with the account it created")
    logger.info("First-seen account created (%s)", provider)
    return user_guid

  async def organization(self, context: SecurityContext, user_guid: str) -> str:
    row = await self._database.query(DBRequest("db:system:accounts:user_read:1", {"key_guid": user_guid}, context))
    home = row.get("ref_organization_guid") if isinstance(row, dict) else None
    if not isinstance(home, str) or not home:
      raise RuntimeError("db:system:accounts:user_read:1 answered no organization for the account")
    return home.upper()

  def _provider(self, provider: str) -> str:
    # The row key of a member the identity_provider enum had at startup.
    # Whitelisted: no members, or a name that is not one, is refused.
    if not isinstance(provider, str) or provider not in self._providers:
      raise ValueError("unknown identity provider")
    return self._member(PROVIDERS, provider)

  def _member(self, enum_type: str, name: str) -> str:
    # An enum member's row key by formula: <type>.<NAME>.
    if self._namespace is None:
      raise RuntimeError("the module has not started")
    return deterministic_guid(self._namespace, "primitives_enums", "%s.%s" % (enum_type, name))

  async def on_seal(self):
    pass

  async def on_unseal(self):
    pass

  async def shutdown(self):
    self._organizations = None
    self._kernel_security = None
    self._providers = frozenset()
    self._namespace = None
    self._database = None
