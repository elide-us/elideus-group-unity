import logging

from fastapi.responses import FileResponse, PlainTextResponse, Response

from . import BaseGatewayProvider

logger = logging.getLogger(__name__.split('.')[-1])

# ----------------------------------------------------------------------------
# ClientGatewayProvider
# ----------------------------------------------------------------------------
# The Client channel of the IoGateway: the browser application, handed to
# every address no other row declares. It decides nothing about the address:
# the page asks for its route through POST /rpc, and that is where the route
# is found, gated or refused.
#
# -- Contract ----------------------------------------------------------------
#   get_page(path) -> Response, the channel's HTTP address: GET /{path:path},
#   the last one, bound to this method by the gateway executor from its
#   etg.http_routes row.
#     A path under the first segment of another declared address is that
#     address's, not a page: a plain 404. Any other answers the built page.
#
# -- Dependencies ------------------------------------------------------------
#   None. Constructed by the gateway executor with the reserved first
#   segments, taken from the address rows.
# ----------------------------------------------------------------------------

PAGE = "react_app/index.html"


class ClientGatewayProvider(BaseGatewayProvider):
  def __init__(self, reserved: set[str]):
    self._reserved = reserved

  async def connect(self):
    pass

  async def disconnect(self):
    pass

  async def get_page(self, path: str) -> Response:
    if path.split("/")[0] in self._reserved:
      return PlainTextResponse("Not Found", status_code=404)
    return FileResponse(PAGE)
