import logging

from fastapi import FastAPI

from server.kernel import BaseModule, SecurityContext
from .memory_execution_module import MemoryEdge, MemoryEntry, MemoryExecutionModule, MemoryMaintenance, MemoryPage, MemoryThread

logger = logging.getLogger(__name__.split('.')[-1])

# ----------------------------------------------------------------------------
# MemoryOperationsModule
# ----------------------------------------------------------------------------
# Manager (Operations) for the Memory component: the one way in to the design
# record. Every function is an RPC function (urn:memory:agent:*:1), offered as
# a tool on the MCP channel. Each works in the caller's organization only.
#
# -- Dependencies ------------------------------------------------------------
#   MemoryExecutionModule
# ----------------------------------------------------------------------------


class MemoryOperationsModule(BaseModule):
  def __init__(self, app: FastAPI):
    super().__init__(app)
    self._execution: MemoryExecutionModule | None = None

  async def startup(self):
    self._execution = self.get_module(MemoryExecutionModule)
    await self._execution.await_ready()
    self.raise_ready()

  async def search(self, context: SecurityContext, query: str | None = None, kind: str | None = None, state: str | None = None, tags: str | None = None, order: str | None = None, include_body: bool = False, limit: int = 20, offset: int = 0) -> MemoryPage:
    return await self._execution.search(context, query, kind, state, tags, order, include_body, limit, offset)

  async def get(self, context: SecurityContext, key_guid: str, depth: int = 1, direction: str | None = None, kinds: str | None = None) -> MemoryEntry:
    return await self._execution.get(context, key_guid, depth, direction, kinds)

  async def store(self, context: SecurityContext, kind: str, title: str, body: str, project: str | None = None, tags: str | None = None, source: str | None = None, thread_guid: str | None = None, confidence: float | None = None, confidence_source: str | None = None, verdict: str | None = None) -> str:
    return await self._execution.store(context, kind, title, body, project, tags, source, thread_guid, confidence, confidence_source, verdict)

  async def update(self, context: SecurityContext, key_guid: str, kind: str | None = None, title: str | None = None, body: str | None = None, tags: str | None = None, verdict: str | None = None, is_active: bool | None = None) -> str:
    return await self._execution.update(context, key_guid, kind, title, body, tags, verdict, is_active)

  async def link(self, context: SecurityContext, from_guid: str, to_guid: str, kind: str = "cites", weight: float | None = None, is_active: bool = True) -> MemoryEdge | None:
    return await self._execution.link(context, from_guid, to_guid, kind, weight, is_active)

  async def thread(self, context: SecurityContext, thread_guid: str | None = None, project: str | None = None, title: str | None = None, summary: str | None = None, limit: int = 20, offset: int = 0) -> MemoryThread:
    return await self._execution.thread(context, thread_guid, project, title, summary, limit, offset)

  async def maintenance(self, context: SecurityContext, op: str = "list", proposal_guid: str | None = None, rationale: str | None = None, limit: int = 20, apply: bool = True) -> MemoryMaintenance:
    return await self._execution.maintenance(context, op, proposal_guid, rationale, limit, apply)

  async def on_seal(self):
    pass

  async def on_unseal(self):
    pass

  async def shutdown(self):
    self._execution = None
