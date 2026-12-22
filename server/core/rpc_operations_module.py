import logging

from fastapi import FastAPI

from server.kernel import BaseModule, SecurityContext
from .rpc_execution_module import RpcExecutionModule, RpcRequest, RpcResponse, RpcTool, read_json

logger = logging.getLogger(__name__.split('.')[-1])

# ----------------------------------------------------------------------------
# RpcOperationsModule
# ----------------------------------------------------------------------------
# Manager (Operations) for the Rpc component: the one door to a urn
# function. The gateway hands it a request under the session context it
# minted; the workflow hands it each step under the run context. Every gate
# runs in the executor; a refusal is recorded and answered, never raised.
# Nothing is callable around the gates: tools is itself reached through them,
# as urn:auth:mcp:tools:1.
#
# -- Contract ----------------------------------------------------------------
#   dispatch(session, request) -> RpcResponse
#   registered(urn) -> bool        [sync, cache-only] the URN is in the RPC
#                                  registry (the workflow validates a step)
#   tools(context) -> list[RpcTool]
#                                  what this caller may call on its channel;
#                                  its own gate is the MCP entitlement
#
# -- Dependencies ------------------------------------------------------------
#   RpcExecutionModule
# ----------------------------------------------------------------------------

class RpcOperationsModule(BaseModule):
  def __init__(self, app: FastAPI):
    super().__init__(app)
    self._execution: RpcExecutionModule | None = None

  async def startup(self):
    self._execution = self.get_module(RpcExecutionModule)
    await self._execution.await_ready()
    self.raise_ready()

  async def dispatch(self, session: SecurityContext, request: RpcRequest) -> RpcResponse:
    return await self._execution.dispatch(session, request)

  def registered(self, urn: str) -> bool:
    if self._execution is None:
      return False
    return self._execution.registered(urn)

  async def tools(self, context: SecurityContext) -> list[RpcTool]:
    return await self._execution.tools(context)

  async def on_seal(self):
    pass

  async def on_unseal(self):
    pass

  async def shutdown(self):
    self._execution = None
