import logging

from fastapi import FastAPI

from server.kernel import BaseModule, SecurityContext
from .web_execution_module import HomePage, WebExecutionModule, WebPage

logger = logging.getLogger(__name__.split('.')[-1])

# ----------------------------------------------------------------------------
# WebOperationsModule
# ----------------------------------------------------------------------------
# Manager (Operations) for the Web component: the pages the browser draws.
# Both functions are RPC functions (urn:public:web:*:1). A route has a gate of
# its own, beside load_route's, which the executor checks on every request.
#
# -- Contract ----------------------------------------------------------------
#   load_route(context, slug) -> WebPage   the page at that slug, resolved to
#                                          primitives and their values
#   read_home(context) -> HomePage         the home page's data
#
# -- Dependencies ------------------------------------------------------------
#   WebExecutionModule
# ----------------------------------------------------------------------------


class WebOperationsModule(BaseModule):
  def __init__(self, app: FastAPI):
    super().__init__(app)
    self._execution: WebExecutionModule | None = None

  async def startup(self):
    self._execution = self.get_module(WebExecutionModule)
    await self._execution.await_ready()
    self.raise_ready()

  async def load_route(self, context: SecurityContext, slug: str) -> WebPage:
    return await self._execution.load_route(context, slug)

  async def read_home(self, context: SecurityContext) -> HomePage:
    return await self._execution.read_home(context)

  async def on_seal(self):
    pass

  async def on_unseal(self):
    pass

  async def shutdown(self):
    self._execution = None
