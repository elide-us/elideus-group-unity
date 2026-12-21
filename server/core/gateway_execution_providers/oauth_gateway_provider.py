import html
import json
import logging
import uuid
from typing import Awaitable, Callable
from urllib.parse import parse_qsl

from fastapi import Request
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse, Response

from server.kernel import SecurityContext
from . import BaseGatewayProvider, IoRequest, IoResponse, RouteRow, read_body
from .rpc_gateway_provider import FAILED, NO_IDENTITY, RPC_MODEL, STATUS, RpcGatewayProvider
from ..auth_operations_module import SESSION_SECONDS, CredentialRefused
from ..rpc_operations_module import RpcRequest, RpcResponse

logger = logging.getLogger(__name__.split('.')[-1])

# ----------------------------------------------------------------------------
# OauthGatewayProvider
# ----------------------------------------------------------------------------
# The OAuth channel of the IoGateway: the addresses the OAuth protocol fixes,
# and the browser's sign-in and session addresses. Each is one RPC call and
# decides nothing: its etg.http_routes_urn_functions row names the function it
# proxies to, how the request is read and how the answer is written.
# Its dispatch is the RPC provider's handle(), constructed by the gateway
# executor with:
#   dispatch(session, RpcRequest) -> RpcResponse   RpcOperationsModule.dispatch
#   session() -> SecurityContext | None            the OAuth context the gateway
#                                                  minted at seal (the anonymous
#                                                  account, channel OAUTH); None
#                                                  before seal and after unseal
#   refuse(layer, reason, subject) -> None         the executor's denial writer
#   address(name) -> RouteRow                      the row of an address, by name
# Every request runs under that one context: the channel is the context's,
# never anything the request says. No credential is ever resolved here: an
# OAuth address speaks for no account, and a credential handed to that
# dispatch is refused (IDENTITY, NO_IDENTITY) and recorded as the RPC
# provider records. proxy is the only way in: this provider's own handle()
# fails loud as a stub's does, so neither the gateway's dispatch(IoRequest)
# nor an inherited post_rpc runs anything under the OAuth context.
#
#   proxy(Request) -> Response, bound to every address of this channel:
#     read by pub_request (QUERY, FORM): an empty value is absent, an unknown
#     one is dropped (RFC 6749 3.1), a repeated one makes the request
#     unreadable, which RPC refuses as MALFORMED_OP so the refusal is recorded;
#     COOKIE is read as below.
#     written by pub_response: JSON is the bare document; PAGE is a redirect
#     when the result names one, else the sign-in page. A redirect whose
#     result carries a refresh token (a browser's sign-in) sets it as the
#     session cookie, clears the start cookie and is never stored; the token
#     is never in the address. A refusal on a PAGE address is the stopped
#     page, never stored, and never sets or clears a cookie.
#   The page is drawn for MCP clients only: the React page draws its own
#   sign-in link.
#
#   Cookies: SESSION_COOKIE holds a browser session's refresh token (Secure,
#   HttpOnly, SameSite strict, Path /, no Domain, Max-Age Auth's
#   SESSION_SECONDS); START_COOKIE holds a sign-in's start token (Secure,
#   HttpOnly, SameSite lax so it returns on the provider's cross-site
#   redirect, Path /, no Domain, no Max-Age: it ends with the browser, the
#   token inside expires on its own). Which parameter is read from a cookie
#   is decided by the kind of request, and only for a parameter the
#   address's field list has:
#     COOKIE   refresh_token from SESSION_COOKIE, sign_in_token from START_COOKIE
#     QUERY    sign_in_token from START_COOKIE
#     FORM     none (POST /oauth/token takes its refresh_token from its form)
#   A request is unreadable when it names such a parameter in its query or
#   body, carries its cookie more than once, or carries a value longer than
#   COOKIE_LENGTH. An empty cookie is no cookie.
#
#   COOKIE, both ways: the browser's own JSON addresses.
#     read: only with a non-empty SESSION_HEADER (a page of ours sent it: no
#     other site can add that header to a request it starts), else the whole
#     request is unreadable; the body is a JSON object (else unreadable), its
#     members the given values, the cookies' added as above.
#     written: a result's refresh_token is taken out and set as the session
#     cookie, its sign_in_token as the start cookie, the rest is the bare
#     document; no result (sign-out) clears the session cookie and answers
#     null. A refusal answers as POST /rpc does, its status map, reason and
#     detail, and never touches a cookie. Never stored.
# ----------------------------------------------------------------------------

OAUTH_CHANNEL = "oauth"
QUERY = "QUERY"
FORM = "FORM"
PAGE = "PAGE"
COOKIE = "COOKIE"
SESSION_COOKIE = "__Host-unity-session"
START_COOKIE = "__Host-unity-sign-in"
SESSION_HEADER = "X-Unity-Session"
REFRESH_TOKEN = "refresh_token"
SIGN_IN_TOKEN = "sign_in_token"
COOKIE_LENGTH = 4096
# The parameters each kind of request takes from a cookie, and from which.
CARRIED = {QUERY: (SIGN_IN_TOKEN,), FORM: (), COOKIE: (REFRESH_TOKEN, SIGN_IN_TOKEN)}
COOKIES = {REFRESH_TOKEN: SESSION_COOKIE, SIGN_IN_TOKEN: START_COOKIE}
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
  # A browser's own sign-in that does not prove: shown on the stopped page.
  "NO_IDENTITY": (403, "access_denied"),
}
SERVER_ERROR = (500, "server_error")
# A form, a session or a sign-in carries credentials; no answer to one is ever
# stored (RFC 6749 5.1).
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


class OauthGatewayProvider(RpcGatewayProvider):
  def __init__(
    self,
    dispatch: Callable[[SecurityContext, RpcRequest], Awaitable[RpcResponse]],
    session: Callable[[], SecurityContext | None],
    refuse: Callable[..., Awaitable[None]],
    body_limit: int,
    address: Callable[[str], RouteRow],
  ):
    super().__init__(dispatch, session, self._no_credential, refuse, body_limit)
    self._address = address

  async def proxy(self, http_request: Request) -> Response:
    correlation_key = str(uuid.uuid4()).upper()
    row = self._address(http_request.scope["route"].name)
    try:
      given = await self._read(row, http_request)
      params = None if given is None else {field: given.get(field) for field in row.pub_fields}
      response = await RpcGatewayProvider.handle(self, IoRequest(
        channel=OAUTH_CHANNEL,
        operation=row.pub_urn,
        model=RPC_MODEL,
        params=json.dumps(params),
        correlation_key=correlation_key,
      ))
      # Only a COOKIE address answers nothing (sign-out); elsewhere no result fails.
      void = response.ok and response.result is None and row.pub_response == COOKIE
      element = json.loads(response.result)["element"] if response.ok and not void else None
    except Exception as e:
      # Never a stack trace to the caller, never the request in the log line.
      logger.error("%s failed (%s): %s", row.pub_name, correlation_key, type(e).__name__)
      if row.pub_response == COOKIE:
        return self._session_refused(FAILED, None)
      return self._refused(row, *SERVER_ERROR)
    if not response.ok:
      if row.pub_response == COOKIE:
        return self._session_refused(response.error, response.detail)
      return self._refused(row, *ERRORS.get(response.error, SERVER_ERROR))
    if row.pub_response == COOKIE:
      return self._session_answer(element)
    if row.pub_response == PAGE:
      if element["redirect"] is None:
        return HTMLResponse(self._page(element), headers=NO_FRAME)
      if element["refresh_token"] is None:
        return RedirectResponse(element["redirect"], status_code=302)
      # A browser's sign-in: the session is set, the sign-in it started is spent.
      answer = RedirectResponse(element["redirect"], status_code=302, headers=NO_STORE)
      self._set_session(answer, element["refresh_token"], SESSION_SECONDS)
      self._set_start(answer, "", 0)
      return answer
    return JSONResponse(element, headers=NO_STORE if row.pub_request == FORM else None)

  async def handle(self, io_request: IoRequest) -> IoResponse:
    # Only proxy reads a request into the OAuth context; any other caller is refused as by a stub.
    return await BaseGatewayProvider.handle(self, io_request)

  async def _no_credential(self, credential: str) -> SecurityContext:
    # handle()'s resolver: an OAuth address speaks for no account.
    raise CredentialRefused(NO_IDENTITY)

  async def _read(self, row: RouteRow, http_request: Request) -> dict | None:
    if row.pub_request == QUERY:
      given = self._given(http_request.query_params.multi_items())
    elif row.pub_request == FORM:
      body = await read_body(http_request, self._body_limit)
      if body is None:
        return None
      try:
        given = self._given(parse_qsl(body.decode("utf-8"), keep_blank_values=True))
      except UnicodeDecodeError:
        return None
    elif row.pub_request == COOKIE:
      given = await self._read_session(http_request)
    else:
      raise ValueError("%s is not a way to read a request here" % row.pub_request)
    if given is None:
      return None
    for name in CARRIED[row.pub_request]:
      if name not in row.pub_fields:
        continue
      # Named by the request itself, the cookie could be bypassed: unreadable.
      if name in given or name in http_request.query_params:
        return None
      values = self._cookie(http_request, COOKIES[name])
      if len(values) > 1 or any(len(value) > COOKIE_LENGTH for value in values):
        return None
      given[name] = values[0] if values and values[0] else None
    return given

  def _given(self, pairs: list[tuple[str, str]]) -> dict | None:
    given = {name: value or None for name, value in pairs}
    return given if len(given) == len(pairs) else None

  async def _read_session(self, http_request: Request) -> dict | None:
    # The cookies go with every request to this site, whoever started it; the
    # header only with one a page of ours sent.
    if not http_request.headers.get(SESSION_HEADER):
      return None
    body = await read_body(http_request, self._body_limit)
    if body is None:
      return None
    try:
      given = json.loads(body)
    except Exception:
      return None
    return given if isinstance(given, dict) else None

  def _cookie(self, http_request: Request, name: str) -> list[str]:
    # Every value the request carries under that name, read from the headers
    # themselves: the parsed cookies keep only one of a repeated name.
    values = []
    for header in http_request.headers.getlist("cookie"):
      for chunk in header.split(";"):
        key, sep, value = chunk.partition("=")
        if sep and key.strip() == name:
          values.append(value.strip())
    return values

  def _session_answer(self, element: dict | None) -> Response:
    if element is None:
      answer = JSONResponse(None, headers=NO_STORE)
      self._set_session(answer, "", 0)
      return answer
    session = element.pop(REFRESH_TOKEN, None) if isinstance(element, dict) else None
    start = element.pop(SIGN_IN_TOKEN, None) if isinstance(element, dict) else None
    answer = JSONResponse(element, headers=NO_STORE)
    if session is not None:
      self._set_session(answer, session, SESSION_SECONDS)
    if start is not None:
      self._set_start(answer, start, None)
    return answer

  def _session_refused(self, reason: str | None, detail: str | None) -> Response:
    reason = reason if isinstance(reason, str) and reason else FAILED
    content = {"error": reason}
    if detail:
      content["detail"] = detail
    return JSONResponse(content, status_code=STATUS.get(reason, 500), headers=NO_STORE)

  def _set_session(self, answer: Response, value: str, max_age: int) -> None:
    # __Host-: Secure, Path / and no Domain, so no other host can set or read it.
    answer.set_cookie(SESSION_COOKIE, value, max_age=max_age, path="/", secure=True, httponly=True, samesite="strict")

  def _set_start(self, answer: Response, value: str, max_age: int | None) -> None:
    # Lax: it must come back on the provider's cross-site redirect to the callback.
    answer.set_cookie(START_COOKIE, value, max_age=max_age, path="/", secure=True, httponly=True, samesite="lax")

  def _refused(self, row: RouteRow, status: int, error: str) -> Response:
    if row.pub_response == PAGE:
      return HTMLResponse(DOCUMENT % ("<h1>Sign-in stopped</h1>\n<p>%s</p>" % html.escape(error)), status_code=status, headers={**NO_FRAME, **NO_STORE})
    return JSONResponse({"error": error}, status_code=status, headers=NO_STORE if row.pub_request == FORM else None)

  def _page(self, page: dict) -> str:
    links = "\n".join('<a href="%s">Sign in with %s</a>' % (html.escape(option["address"]), html.escape(option["provider"].capitalize())) for option in page["options"])
    return DOCUMENT % ("<h1>%s wants to connect</h1>\n<p>After you sign in, it continues at %s.</p>\n%s" % (
      html.escape(page["client"]), html.escape(page["host"] or ""), links))
