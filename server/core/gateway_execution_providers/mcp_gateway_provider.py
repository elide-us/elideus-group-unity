import json
import logging
import uuid
from typing import Awaitable, Callable

from fastapi import Request
from fastapi.responses import JSONResponse, Response
from mcp import types
from mcp.server.lowlevel import Server
from mcp.server.streamable_http_manager import StreamableHTTPSessionManager
from mcp.server.transport_security import TransportSecuritySettings

from server.kernel import DATABASE_VERSION, SecurityContext
from . import IoRequest, RouteRow, read_body
from .rpc_gateway_provider import BEARER, FAILED, RPC_MODEL, STATUS, TOO_LARGE, RpcGatewayProvider
from ..rpc_execution_module import RpcRequest, RpcResponse

logger = logging.getLogger(__name__.split('.')[-1])

# ----------------------------------------------------------------------------
# McpGatewayProvider
# ----------------------------------------------------------------------------
# The MCP channel of the IoGateway: the RPC channel behind another protocol.
# handle() is the RPC provider's, with a resolver of its own (the account an
# MCP access token speaks for, in a context on channel MCP).
#
#   post_mcp(Request) -> Response, the channel's address: POST /mcp.
#     urn:auth:mcp:tools:1 is dispatched first, on every request: its two
#     gates are the MCP gate, and its result is what the caller may call. A
#     refusal is answered here: 401 names the protected-resource document,
#     which is how a client finds where to sign in. What passes is handed to
#     the MCP library, unwrapped: its protocol, on our address.
#   A tool call is one more dispatch, of that tool's URN. A name that was not
#   offered never reaches RPC: its refusal is recorded here, for the account.
#
# Stateless, answered as JSON: no session outlives a request, and no answer
# is written to the log the way the library's streams are. McpGatewayWorker
# holds the library's loop (sessions).
# ----------------------------------------------------------------------------

MCP_CHANNEL = "mcp"
AUTHORIZATION = "AUTHORIZATION"
SERVER_NAME = "TheOracleMCP"
PROTECTED_RESOURCE = "oauth_protected_resource"

# The MCP library narrates stateless session teardown at INFO on every request
# ("Terminating session: None"), which is ~most of the log volume and carries
# nothing: this channel is stateless by design (no session outlives a request).
# Clamp its logger to WARNING so real problems still surface. Same move as the
# Discord provider makes on discord.py's loggers.
MCP_LIBRARY_LOGGERS = ("mcp.server.streamable_http",)


class McpResponse(Response):
  # The route's answer is the library's to write on the open connection. The
  # body was read here, under the limit, so it is handed over as one message.
  def __init__(self, sessions: StreamableHTTPSessionManager, body: bytes):
    self._sessions = sessions
    self._body: bytes | None = body
    self.background = None

  async def __call__(self, scope, receive, send) -> None:
    async def replay():
      if self._body is None:
        return await receive()
      body, self._body = self._body, None
      return {"type": "http.request", "body": body, "more_body": False}
    await self._sessions.handle_request(scope, replay, send)


class McpGatewayProvider(RpcGatewayProvider):
  def __init__(
    self,
    dispatch: Callable[[SecurityContext, RpcRequest], Awaitable[RpcResponse]],
    session: Callable[[], SecurityContext | None],
    resolve: Callable[[str], Awaitable[SecurityContext]],
    refuse: Callable[..., Awaitable[None]],
    body_limit: int,
    issuer: str,
    address: Callable[[str], RouteRow],
  ):
    super().__init__(dispatch, session, resolve, refuse, body_limit)
    for name in MCP_LIBRARY_LOGGERS:
      logging.getLogger(name).setLevel(logging.WARNING)
    self._issuer = issuer
    self._address = address
    self._server = Server(SERVER_NAME, version=DATABASE_VERSION)
    self._server.list_tools()(self._list_tools)
    # RPC checks the arguments; the library's own check would read a cache shared by every caller.
    self._server.call_tool(validate_input=False)(self._call_tool)
    self.sessions = StreamableHTTPSessionManager(
      self._server,
      json_response=True,
      stateless=True,
      security_settings=TransportSecuritySettings(
        enable_dns_rebinding_protection=True,
        allowed_hosts=[issuer.partition("://")[2]],
        allowed_origins=[issuer],
      ),
    )

  async def post_mcp(self, http_request: Request) -> Response:
    correlation_key = str(uuid.uuid4()).upper()
    authorization = http_request.headers.get("authorization")
    credential = None
    if authorization is not None:
      credential = authorization[len(BEARER):] if authorization.startswith(BEARER) else authorization
    try:
      response = await self.handle(self._request("urn:auth:mcp:tools:1", {}, correlation_key, credential))
      if response.ok:
        http_request.state.tools = json.loads(response.result)["elements"]
        http_request.state.credential = credential
        body = await read_body(http_request, self._body_limit)
        if body is None:
          logger.warning("POST /mcp refused (%s): %s", correlation_key, TOO_LARGE)
          return JSONResponse(status_code=413, content={"error": TOO_LARGE})
        return McpResponse(self.sessions, body)
    except Exception as e:
      logger.error("POST /mcp failed (%s): %s", correlation_key, type(e).__name__)
      return JSONResponse(status_code=500, content={"error": FAILED})
    # With no token, a missing grant means: sign in first.
    status = 401 if credential is None and response.error == "NO_GRANT" else STATUS.get(response.error, 500)
    headers = None
    if status == 401:
      challenge = 'resource_metadata="%s%s"' % (self._issuer, self._address(PROTECTED_RESOURCE).pub_path)
      headers = {"WWW-Authenticate": "Bearer %s%s" % ("" if credential is None else 'error="invalid_token", ', challenge)}
    return JSONResponse(status_code=status, content={"error": response.error}, headers=headers)

  async def _list_tools(self) -> list[types.Tool]:
    return [
      types.Tool(name=tool["name"], description=tool["description"], inputSchema=self._object(tool["fields"]))
      for tool in self._server.request_context.request.state.tools
    ]

  def _object(self, fields: list[dict]) -> dict:
    return {
      "type": "object",
      "properties": {field["name"]: self._schema(field) for field in fields},
      "required": [field["name"] for field in fields if not self._optional(field)],
      "additionalProperties": False,
    }

  def _schema(self, field: dict) -> dict:
    schema = self._object(field["fields"]) if field["fields"] else {"type": field["type"]}
    if field["is_collection"]:
      schema = {"type": "array", "items": schema}
    if field["is_nullable"]:
      schema = {**schema, "type": [schema["type"], "null"]}
    if field["default"] is not None:
      schema["default"] = json.loads(field["default"])
    return schema

  # RPC takes exactly the declared fields. A client may leave out what is
  # nullable or has a default, so what it left out is filled here, in records too.
  def _optional(self, field: dict) -> bool:
    return field["is_nullable"] or field["default"] is not None

  def _filled(self, fields: list[dict], given):
    if not isinstance(given, dict):
      return given
    out = dict(given)
    for field in fields:
      name = field["name"]
      if name not in out:
        if self._optional(field):
          out[name] = None if field["default"] is None else json.loads(field["default"])
      elif field["fields"]:
        value = out[name]
        out[name] = [self._filled(field["fields"], v) for v in value] if field["is_collection"] and isinstance(value, list) else self._filled(field["fields"], value)
    return out

  async def _call_tool(self, name: str, arguments: dict) -> types.CallToolResult:
    state = self._server.request_context.request.state
    tool = next((tool for tool in state.tools if tool["name"] == name), None)
    if tool is None:
      logger.warning("MCP tool %r is not offered to the caller", name[:128])
      try:
        account = await self._resolve(state.credential)
      except Exception:
        account = None   # ended since the gate passed: recorded under the session
      await self._refuse(AUTHORIZATION, "UNKNOWN_TERM", name, account)
      return self._result("UNKNOWN_TERM", True)
    response = await self.handle(self._request(tool["urn"], self._filled(tool["fields"], arguments), str(uuid.uuid4()).upper(), state.credential))
    if not response.ok:
      return self._result("%s: %s" % (response.error, response.detail) if response.detail else response.error, True)
    return self._result(response.result if response.result is not None else "null", False)

  def _request(self, urn: str, params: dict, correlation_key: str, credential: str | None) -> IoRequest:
    return IoRequest(channel=MCP_CHANNEL, operation=urn, model=RPC_MODEL, params=json.dumps(params), correlation_key=correlation_key, credential=credential)

  def _result(self, text: str, is_error: bool) -> types.CallToolResult:
    return types.CallToolResult(content=[types.TextContent(type="text", text=text)], isError=is_error)
