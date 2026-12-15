import asyncio, logging

from mcp.server.streamable_http_manager import StreamableHTTPSessionManager

from . import BaseGatewayWorker

logger = logging.getLogger(__name__.split('.')[-1])


class McpGatewayWorker(BaseGatewayWorker):
  def __init__(self, sessions: StreamableHTTPSessionManager):
    # The MCP library serves a request only inside its loop, which one task
    # must enter and leave. It drains no queue and does not wait for the seal:
    # the address refuses until the gateway has its session.
    self._sessions = sessions
    self._ready = asyncio.Event()
    self._stop = asyncio.Event()
    self._task: asyncio.Task | None = None

  async def start(self) -> None:
    self._task = asyncio.create_task(self._run())
    ready = asyncio.ensure_future(self._ready.wait())
    await asyncio.wait({ready, self._task}, return_when=asyncio.FIRST_COMPLETED)
    if self._task.done():
      # The loop ended before it was ready: fail loud, never serve without it.
      ready.cancel()
      self._task.result()
      raise RuntimeError("the MCP session loop ended before it was ready")

  async def stop(self) -> None:
    self._stop.set()
    if self._task is not None:
      await self._task
      self._task = None

  async def _run(self) -> None:
    async with self._sessions.run():
      self._ready.set()
      logger.info("MCP gateway worker running")
      await self._stop.wait()
    logger.info("MCP gateway worker stopped")
