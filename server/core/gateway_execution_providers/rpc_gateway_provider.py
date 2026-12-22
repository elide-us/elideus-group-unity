import json
import logging
import uuid
from typing import Awaitable, Callable

from fastapi import Request
from fastapi.responses import JSONResponse

from server.kernel import SecurityContext
from . import BaseGatewayProvider, IoRequest, IoResponse, read_body
from ..auth_operations_module import CredentialRefused
from ..rpc_operations_module import RpcRequest, RpcResponse, read_json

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
#
#   post_rpc(Request) -> JSONResponse, the channel's HTTP address: POST /rpc,
#   bound to this method by the gateway executor from its etg.http_routes row.
#     Body {"urn": str, "params": object}. It decides nothing: what it received
#     becomes one IoRequest for handle() and RPC refuses. A body that is not a
#     JSON object, a urn that is not a string (sent as ''), or params that are
#     not an object (sent as their JSON text) all reach RPC and come back
#     MALFORMED_OP through the one path, so every refusal is recorded. An
#     Authorization header is passed as the credential (the value after
#     'Bearer ', or the whole value); it is never logged. The answer: 200 with
#     the result JSON ('null' when the function returns nothing); otherwise
#     only {"error": <reason>} with the status mapped below, 500 for anything
#     else. PROVIDER_UNAVAILABLE (503) is no refusal: an identity provider did
#     not answer a sign-in.
# ----------------------------------------------------------------------------

IDENTITY = "IDENTITY"
NO_IDENTITY = "NO_IDENTITY"
VOID = "void"
RPC_CHANNEL = "rpc"
RPC_MODEL = "rpc_request"
BEARER = "Bearer "
STATUS = {
  "MALFORMED_OP": 400,
  "INVALID_INPUT": 400,
  "NO_IDENTITY": 401,
  "REVOKED": 401,
  "DISABLED_ACCOUNT": 401,
  "NO_GRANT": 403,
  "UNKNOWN_TERM": 404,
  "PROVIDER_UNAVAILABLE": 503,
}
FAILED = "FAILED"
TOO_LARGE = "TOO_LARGE"


class RpcGatewayProvider(BaseGatewayProvider):
  def __init__(
    self,
    dispatch: Callable[[SecurityContext, RpcRequest], Awaitable[RpcResponse]],
    session: Callable[[], SecurityContext | None],
    resolve: Callable[[str], Awaitable[SecurityContext]],
    refuse: Callable[..., Awaitable[None]],
    body_limit: int,
  ):
    self._dispatch = dispatch
    self._session = session
    self._resolve = resolve
    self._refuse = refuse
    self._body_limit = body_limit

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
    return IoResponse(ok=response.ok, model=response.model, result=response.result, error=response.error, detail=response.detail)

  async def post_rpc(self, http_request: Request) -> JSONResponse:
    correlation_key = str(uuid.uuid4()).upper()
    try:
      raw = await read_body(http_request, self._body_limit)
      if raw is None:
        logger.warning("POST /rpc refused (%s): %s", correlation_key, TOO_LARGE)
        return JSONResponse(status_code=413, content={"error": TOO_LARGE})
      try:
        # Strict: a member name given twice or a number that is not finite is not a request.
        body = read_json(raw)
      except Exception:
        body = None
      urn = body.get("urn") if isinstance(body, dict) else None
      params = body.get("params") if isinstance(body, dict) else None
      authorization = http_request.headers.get("authorization")
      credential = None
      if authorization is not None:
        credential = authorization[len(BEARER):] if authorization.startswith(BEARER) else authorization
      response = await self.handle(IoRequest(
        channel=RPC_CHANNEL,
        operation=urn if isinstance(urn, str) else "",
        model=RPC_MODEL,
        params=json.dumps(params),
        correlation_key=correlation_key,
        credential=credential,
      ))
    except Exception as e:
      # Never a stack trace to the caller, never the request in the log line.
      logger.error("POST /rpc failed (%s): %s", correlation_key, type(e).__name__)
      return JSONResponse(status_code=500, content={"error": FAILED})
    if response.ok:
      try:
        content = json.loads(response.result) if response.result is not None else None
      except Exception as e:
        logger.error("POST /rpc result is not JSON (%s): %s", correlation_key, type(e).__name__)
        return JSONResponse(status_code=500, content={"error": FAILED})
      return JSONResponse(status_code=200, content=content)
    reason = response.error if isinstance(response.error, str) and response.error else FAILED
    content = {"error": reason}
    if response.detail:
      content["detail"] = response.detail
    return JSONResponse(status_code=STATUS.get(reason, 500), content=content)
