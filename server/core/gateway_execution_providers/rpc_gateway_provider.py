import logging
from typing import Awaitable, Callable

from server.kernel import SecurityContext
from . import BaseGatewayProvider, IoRequest, IoResponse
from ..auth_operations_module import CredentialRefused
from ..rpc_execution_module import RpcRequest, RpcResponse

logger = logging.getLogger(__name__.split('.')[-1])

# ----------------------------------------------------------------------------
# RpcGatewayProvider
# ----------------------------------------------------------------------------
# The RPC channel of the IoGateway: an inbound request becomes one RPC
# dispatch, under the anonymous session context the gateway minted at seal,
# or, when the request carries a bearer, under a context built for the
# account that bearer speaks for. Constructed by the gateway executor with
# four callables (they appear only here, in __init__):
#   dispatch(session, RpcRequest) -> RpcResponse   RpcOperationsModule.dispatch
#   session() -> SecurityContext | None            the session minted at seal;
#                                                  None before seal and after unseal
#   resolve(credential) -> SecurityContext         the bearer's account, in a
#                                                  context built in memory; raises
#                                                  CredentialRefused(reason)
#   refuse(layer, reason, subject) -> None         the executor's denial writer:
#                                                  under the session, or under the
#                                                  kernel context when there is none
#
#   handle(IoRequest) -> IoResponse, deny path first:
#     there is no session              refuse(IDENTITY, NO_CONTEXT, operation);
#                                      IoResponse(ok False, error NO_CONTEXT)
#     a credential that resolve refuses
#                                      refuse(IDENTITY, <reason>, operation);
#                                      IoResponse(ok False, error <reason>)
#                                      (any other failure of resolve: NO_IDENTITY)
#     otherwise                        RpcRequest(urn = operation, params,
#                                      correlation_key) dispatched under the
#                                      account's context, or the session when
#                                      no credential was presented; the
#                                      RpcResponse as an IoResponse
#   A credential is never treated as anonymous, and never logged.
# ----------------------------------------------------------------------------

IDENTITY = "IDENTITY"
NO_IDENTITY = "NO_IDENTITY"
VOID = "void"


class RpcGatewayProvider(BaseGatewayProvider):
  def __init__(
    self,
    dispatch: Callable[[SecurityContext, RpcRequest], Awaitable[RpcResponse]],
    session: Callable[[], SecurityContext | None],
    resolve: Callable[[str], Awaitable[SecurityContext]],
    refuse: Callable[[str, str, str], Awaitable[None]],
  ):
    self._dispatch = dispatch
    self._session = session
    self._resolve = resolve
    self._refuse = refuse

  async def connect(self):
    pass

  async def disconnect(self):
    pass

  async def handle(self, io_request: IoRequest) -> IoResponse:
    session = self._session()
    if not isinstance(session, SecurityContext):
      await self._refuse(IDENTITY, "NO_CONTEXT", io_request.operation)
      return IoResponse(ok=False, model=VOID, result=None, error="NO_CONTEXT")
    context = session
    if io_request.credential is not None:
      try:
        context = await self._resolve(io_request.credential)
        if not isinstance(context, SecurityContext):
          raise CredentialRefused(NO_IDENTITY)
      except CredentialRefused as e:
        await self._refuse(IDENTITY, e.reason, io_request.operation)
        return IoResponse(ok=False, model=VOID, result=None, error=e.reason)
      except Exception as e:
        logger.error("Credential resolution failed: %s", type(e).__name__)
        await self._refuse(IDENTITY, NO_IDENTITY, io_request.operation)
        return IoResponse(ok=False, model=VOID, result=None, error=NO_IDENTITY)
    response = await self._dispatch(context, RpcRequest(
      urn=io_request.operation,
      params=io_request.params,
      correlation_key=io_request.correlation_key,
    ))
    return IoResponse(ok=response.ok, model=response.model, result=response.result, error=response.error)
