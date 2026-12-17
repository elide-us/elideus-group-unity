import html
import json
import logging
import uuid
from typing import Awaitable, Callable
from urllib.parse import parse_qsl

from fastapi import Request
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse, Response

from . import BaseGatewayProvider, IoRequest, IoResponse, RouteRow, read_body

logger = logging.getLogger(__name__.split('.')[-1])

# ----------------------------------------------------------------------------
# OauthGatewayProvider
# ----------------------------------------------------------------------------
# The addresses the OAuth protocol fixes, for clients that cannot speak to
# /rpc. Each is one RPC call and decides nothing: its etg.http_routes_urn_functions
# row names the function it proxies to, how the request is read and how the
# answer is written. Constructed by the gateway executor with two callables:
#   dispatch(IoRequest) -> IoResponse   the gateway's own, on channel 'rpc'
#   address(name) -> RouteRow           the row of an address, by its name
#
#   proxy(Request) -> Response, bound to every address of this channel:
#     read by pub_request (QUERY, FORM): an empty value is absent, an unknown
#     one is dropped (RFC 6749 3.1), a repeated one makes the request
#     unreadable, which RPC refuses as MALFORMED_OP so the refusal is recorded.
#     written by pub_response: JSON is the bare document; PAGE is a redirect
#     when the result names one, else the sign-in page.
#   The page is a stand-in until the React client has a sign-in page.
# ----------------------------------------------------------------------------

RPC_CHANNEL = "rpc"
RPC_MODEL = "rpc_request"
QUERY = "QUERY"
FORM = "FORM"
PAGE = "PAGE"
# RPC's reason to the protocol's: RFC 6749 5.2, RFC 8707 2.
ERRORS = {
  "MALFORMED_OP": (400, "invalid_request"),
  "INVALID_INPUT": (400, "invalid_request"),
  "INVALID_REQUEST": (400, "invalid_request"),
  "INVALID_CLIENT": (401, "invalid_client"),
  "INVALID_GRANT": (400, "invalid_grant"),
  "INVALID_TARGET": (400, "invalid_target"),
  "UNSUPPORTED_GRANT_TYPE": (400, "unsupported_grant_type"),
  "DISABLED_ACCOUNT": (400, "invalid_grant"),
  "PROVIDER_UNAVAILABLE": (503, "temporarily_unavailable"),
}
SERVER_ERROR = (500, "server_error")
# A form carries credentials; no answer to one is ever stored (RFC 6749 5.1).
NO_STORE = {"Cache-Control": "no-store", "Pragma": "no-cache"}
NO_FRAME = {"X-Frame-Options": "DENY", "Content-Security-Policy": "frame-ancestors 'none'"}
DOCUMENT = """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Sign in</title>
<style>
body { font: 16px/1.5 system-ui, sans-serif; max-width: 26rem; margin: 15vh auto; padding: 0 1rem; color: #1a1a1a; }
a { display: block; margin: .75rem 0; padding: .75rem 1rem; border: 1px solid #8a8a8a; border-radius: 4px; color: inherit; text-decoration: none; }
a:hover, a:focus { background: #f0f0f0; }
</style>
</head>
<body>
%s
</body>
</html>
"""


class OauthGatewayProvider(BaseGatewayProvider):
  def __init__(self, dispatch: Callable[[IoRequest], Awaitable[IoResponse]], address: Callable[[str], RouteRow], body_limit: int):
    self._dispatch = dispatch
    self._address = address
    self._body_limit = body_limit

  async def connect(self):
    pass

  async def disconnect(self):
    pass

  async def proxy(self, http_request: Request) -> Response:
    correlation_key = str(uuid.uuid4()).upper()
    row = self._address(http_request.scope["route"].name)
    try:
      given = await self._read(row, http_request)
      params = None if given is None else {field: given.get(field) for field in row.pub_fields}
      response = await self._dispatch(IoRequest(
        channel=RPC_CHANNEL,
        operation=row.pub_urn,
        model=RPC_MODEL,
        params=json.dumps(params),
        correlation_key=correlation_key,
      ))
      element = json.loads(response.result)["element"] if response.ok else None
    except Exception as e:
      # Never a stack trace to the caller, never the request in the log line.
      logger.error("%s failed (%s): %s", row.pub_name, correlation_key, type(e).__name__)
      return self._refused(row, *SERVER_ERROR)
    if not response.ok:
      return self._refused(row, *ERRORS.get(response.error, SERVER_ERROR))
    if row.pub_response == PAGE:
      if element["redirect"] is not None:
        return RedirectResponse(element["redirect"], status_code=302)
      return HTMLResponse(self._page(element), headers=NO_FRAME)
    return JSONResponse(element, headers=NO_STORE if row.pub_request == FORM else None)

  async def _read(self, row: RouteRow, http_request: Request) -> dict | None:
    if row.pub_request == QUERY:
      pairs = http_request.query_params.multi_items()
    elif row.pub_request == FORM:
      body = await read_body(http_request, self._body_limit)
      if body is None:
        return None
      try:
        pairs = parse_qsl(body.decode("utf-8"), keep_blank_values=True)
      except UnicodeDecodeError:
        return None
    else:
      raise ValueError("%s is not a way to read a request here" % row.pub_request)
    given = {name: value or None for name, value in pairs}
    return given if len(given) == len(pairs) else None

  def _refused(self, row: RouteRow, status: int, error: str) -> Response:
    if row.pub_response == PAGE:
      return HTMLResponse(DOCUMENT % ("<h1>Sign-in stopped</h1>\n<p>%s</p>" % html.escape(error)), status_code=status, headers=NO_FRAME)
    return JSONResponse({"error": error}, status_code=status, headers=NO_STORE if row.pub_request == FORM else None)

  def _page(self, page: dict) -> str:
    links = "\n".join('<a href="%s">Sign in with %s</a>' % (html.escape(option["address"]), html.escape(option["provider"].capitalize())) for option in page["options"])
    return DOCUMENT % ("<h1>%s wants to connect</h1>\n<p>After you sign in, it continues at %s.</p>\n%s" % (
      html.escape(page["client"]), html.escape(page["host"] or ""), links))
