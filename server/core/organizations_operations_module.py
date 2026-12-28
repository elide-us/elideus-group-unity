import logging

from fastapi import FastAPI

from server.kernel import BaseModule, SecurityContext
from .organizations_execution_module import OrganizationMember, OrganizationMembers, OrganizationsExecutionModule

logger = logging.getLogger(__name__.split('.')[-1])

# ----------------------------------------------------------------------------
# OrganizationsOperationsModule
# ----------------------------------------------------------------------------
# Manager (Operations) for the Organizations component: the public contract
# for the organization primitive and its user membership (Aaron 2026-11-03:
# one shape for a Discord guild, an Entra tenant, and later an in-game guild;
# members are account users).
#
# members, add, remove and grant_manager are RPC functions
# (urn:memory:admin:*:1): they act on the caller's own organization, for its
# managers. membership and number are the server's, never a URN.
#
# -- Dependencies ------------------------------------------------------------
#   OrganizationsExecutionModule
# ----------------------------------------------------------------------------

class OrganizationsOperationsModule(BaseModule):
  def __init__(self, app: FastAPI):
    super().__init__(app)
    self._execution: OrganizationsExecutionModule | None = None

  async def startup(self):
    self._execution = self.get_module(OrganizationsExecutionModule)
    await self._execution.await_ready()
    self.raise_ready()

  async def membership(self, context: SecurityContext, organization_guid: str, user_guid: str) -> OrganizationMember | None:
    return await self._execution.membership(context, organization_guid, user_guid)

  async def number(self, context: SecurityContext) -> int:
    return await self._execution.number(context)

  async def members(self, context: SecurityContext) -> OrganizationMembers:
    return await self._execution.members(context)

  async def add(self, context: SecurityContext, user_guid: str) -> OrganizationMember:
    return await self._execution.add(context, user_guid)

  async def remove(self, context: SecurityContext, user_guid: str) -> str:
    return await self._execution.remove(context, user_guid)

  async def grant_manager(self, context: SecurityContext, user_guid: str) -> OrganizationMember:
    return await self._execution.grant_manager(context, user_guid)

  async def on_seal(self):
    pass

  async def on_unseal(self):
    pass

  async def shutdown(self):
    self._execution = None
