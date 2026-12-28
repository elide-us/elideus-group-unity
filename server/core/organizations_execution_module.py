import logging
import uuid

from fastapi import FastAPI
from pydantic import BaseModel

from server.helpers import deterministic_guid
from server.kernel import AccessDenied, BaseModule, InputRefused, SecurityContext
from server.kernel.database_operations_module import DatabaseOperationsModule, DBRequest
from server.kernel.environment_variables_module import EnvironmentVariablesModule
from server.kernel.kernel_enum_module import KernelEnumModule
from server.kernel.kernel_security_operations_module import KernelSecurityOperationsModule

logger = logging.getLogger(__name__.split('.')[-1])

# ----------------------------------------------------------------------------
# OrganizationMember, OrganizationMembers (future models): Defined here as
# stubs until the Setup package generates Pydantic models from the database.
# ----------------------------------------------------------------------------

class OrganizationMember(BaseModel):
  user_guid: str
  role: str
  joined_on: str
  record_number: int


class OrganizationMembers(BaseModel):
  organization_guid: str
  members: list[OrganizationMember]


# ----------------------------------------------------------------------------
# OrganizationsExecutionModule
# ----------------------------------------------------------------------------
# Executor (Execution) for the Organizations component: the members of an
# organization (system_organizations_members). Every account has a home
# organization; a membership is what lets an account work in another.
#
# The organization is never a caller's to name: members, add, remove and
# grant_manager act on the context's organization, and only for a caller who
# is an active MANAGER of it. Anyone else is refused (AUTHORIZATION,
# NO_GRANT) and the refusal is recorded. The last manager cannot be removed:
# the write itself refuses, so two removals at once cannot both pass.
#
# A membership is a transaction row: its record number comes from the
# organization_membership number sequence, drawn under the caller's context.
# A member who left and is added again keeps the row and takes a new number.
#
# -- Contract ----------------------------------------------------------------
#   membership(context, organization_guid, user_guid) -> OrganizationMember | None
#     The account's active membership of that organization. For the server:
#     sign-in asks before it opens a session there.
#   number(context) -> int
#     The next membership record number, for a caller that writes the
#     membership in its own transaction (registration).
#   members(context) -> OrganizationMembers
#   add(context, user_guid) -> OrganizationMember
#   remove(context, user_guid) -> str
#   grant_manager(context, user_guid) -> OrganizationMember
#
# -- Dependencies ------------------------------------------------------------
#   DatabaseOperationsModule
#   EnvironmentVariablesModule (NS_HASH: the keys by formula)
#   KernelEnumModule (the organization_role members)
#   KernelSecurityOperationsModule (record, deny)
# ----------------------------------------------------------------------------

class OrganizationsExecutionModule(BaseModule):
  def __init__(self, app: FastAPI):
    super().__init__(app)
    self._database: DatabaseOperationsModule | None = None
    self._kernel_security: KernelSecurityOperationsModule | None = None
    self._namespace: uuid.UUID | None = None
    self._roles: dict[str, str] = {}

  async def startup(self):
    self._database = self.get_module(DatabaseOperationsModule)
    await self._database.await_ready()
    env = self.get_module(EnvironmentVariablesModule)
    await env.await_ready()
    self._namespace = uuid.UUID(env.get("NS_HASH"))
    enums = self.get_module(KernelEnumModule)
    await enums.await_ready()
    members = enums.get("organization_role")
    if members is None:
      raise RuntimeError("enum organization_role has no members")
    self._roles = {deterministic_guid(self._namespace, "primitives_enums", "organization_role.%s" % name): name for name in members.__members__}
    self._kernel_security = self.get_module(KernelSecurityOperationsModule)
    await self._kernel_security.await_ready()
    self.raise_ready()

  async def membership(self, context: SecurityContext, organization_guid: str, user_guid: str) -> OrganizationMember | None:
    row = await self._read(context, organization_guid, user_guid)
    return None if row is None or row["pub_left_on"] is not None else self._member(row)

  async def number(self, context: SecurityContext) -> int:
    # The draw names the context that asked: its row first.
    await self._kernel_security.record(context)
    issued = await self._database.query(DBRequest("db:system:audit:sequence_next:1", {
      "ref_sequence_guid": deterministic_guid(self._namespace, "system_audit_sequences", "organization_membership"),
      "ref_module_guid": deterministic_guid(self._namespace, "modules", self.__class__.__name__),
      "ref_consumer_guid": None,
      "ref_context_guid": context.key_guid,
    }, context))
    if not isinstance(issued, dict) or type(issued.get("pub_number_to")) is not int:
      raise RuntimeError("db:system:audit:sequence_next:1 did not answer")
    return issued["pub_number_to"]

  async def members(self, context: SecurityContext) -> OrganizationMembers:
    await self._require_manager(context, "urn:memory:admin:members:1")
    rows = await self._database.query(DBRequest("db:system:organizations:member_read_active:1", {"ref_organization_guid": context.ref_organization_guid}, context))
    return OrganizationMembers(organization_guid=context.ref_organization_guid, members=[self._member(row) for row in rows or []])

  async def add(self, context: SecurityContext, user_guid: str) -> OrganizationMember:
    await self._require_manager(context, "urn:memory:admin:add:1")
    user = self._guid(user_guid)
    if await self.membership(context, context.ref_organization_guid, user) is not None:
      raise InputRefused("user_guid is already a member")
    # Parameter order is the operation's input model order.
    added = await self._database.query(DBRequest("db:system:organizations:member_add:1", {
      "key_guid": str(uuid.uuid4()).upper(),
      "ref_organization_guid": context.ref_organization_guid,
      "ref_user_guid": user,
      "ref_role_enum_guid": self._role("MEMBER"),
      "pub_record_number": await self.number(context),
      "ref_kind_enum_guid": deterministic_guid(self._namespace, "primitives_enums", "account_kind.INTERACTIVE"),
    }, context))
    if not isinstance(added, dict) or "key_guid" not in added:
      raise RuntimeError("db:system:organizations:member_add:1 did not answer")
    if added["key_guid"] is None:
      raise InputRefused("user_guid names no enabled account")
    logger.info("Organization member added")
    return self._member(await self._read(context, context.ref_organization_guid, user))

  async def remove(self, context: SecurityContext, user_guid: str) -> str:
    await self._require_manager(context, "urn:memory:admin:remove:1")
    user = self._guid(user_guid)
    if await self.membership(context, context.ref_organization_guid, user) is None:
      raise InputRefused("user_guid is not a member")
    # Parameter order is the operation's input model order.
    removed = await self._database.query(DBRequest("db:system:organizations:member_remove:1", {
      "ref_organization_guid": context.ref_organization_guid,
      "ref_user_guid": user,
      "ref_manager_enum_guid": self._role("MANAGER"),
    }, context))
    if not isinstance(removed, dict) or "pub_is_removed" not in removed:
      raise RuntimeError("db:system:organizations:member_remove:1 did not answer")
    if not removed["pub_is_removed"]:
      raise InputRefused("the last manager cannot be removed; grant_manager to another member first")
    logger.info("Organization member removed")
    return user

  async def grant_manager(self, context: SecurityContext, user_guid: str) -> OrganizationMember:
    await self._require_manager(context, "urn:memory:admin:grant_manager:1")
    user = self._guid(user_guid)
    # Parameter order is the operation's input model order.
    affected = await self._database.execute(DBRequest("db:system:organizations:member_role_set:1", {
      "ref_role_enum_guid": self._role("MANAGER"),
      "ref_organization_guid": context.ref_organization_guid,
      "ref_user_guid": user,
    }, context))
    if affected != 1:
      raise InputRefused("user_guid is not a member")
    logger.info("Organization manager granted")
    return self._member(await self._read(context, context.ref_organization_guid, user))

  async def _require_manager(self, context: SecurityContext, subject: str) -> None:
    held = await self.membership(context, context.ref_organization_guid, context.ref_actor_guid)
    if held is None or held.role != "manager":
      await self._kernel_security.deny(context, "AUTHORIZATION", "NO_GRANT", subject)
      raise AccessDenied("AUTHORIZATION", "NO_GRANT", subject)

  async def _read(self, context: SecurityContext, organization_guid: str, user_guid: str) -> dict | None:
    # One object, always: key_guid is null when there is no such membership.
    row = await self._database.query(DBRequest("db:system:organizations:member_read:1", {
      "ref_organization_guid": organization_guid,
      "ref_user_guid": user_guid,
    }, context))
    if not isinstance(row, dict) or "key_guid" not in row:
      raise RuntimeError("db:system:organizations:member_read:1 did not answer")
    return None if row["key_guid"] is None else row

  def _member(self, row: dict) -> OrganizationMember:
    role = self._roles.get(str(row["ref_role_enum_guid"]).upper())
    if role is None:
      raise RuntimeError("a membership names a role the organization_role enum does not have")
    return OrganizationMember(user_guid=str(row["ref_user_guid"]).upper(), role=role.lower(), joined_on=row["pub_joined_on"], record_number=row["pub_record_number"])

  def _role(self, name: str) -> str:
    return deterministic_guid(self._namespace, "primitives_enums", "organization_role.%s" % name)

  def _guid(self, value: str) -> str:
    try:
      return str(uuid.UUID(value)).upper()
    except (ValueError, AttributeError, TypeError):
      raise InputRefused("user_guid is not a full GUID") from None

  async def on_seal(self):
    pass

  async def on_unseal(self):
    pass

  async def shutdown(self):
    self._roles = {}
    self._namespace = None
    self._kernel_security = None
    self._database = None
