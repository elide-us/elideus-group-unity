import asyncio
import logging
import threading

from fastapi import FastAPI

from server.kernel import BaseModule
from server.kernel.database_operations_module import DatabaseOperationsModule
from .gateway_operations_module import GatewayOperationsModule

logger = logging.getLogger(__name__.split('.')[-1])

# ----------------------------------------------------------------------------
# CoreLoggingModule
# ----------------------------------------------------------------------------
# Core-tier logging: the one point every log line of the process passes. All
# logging in the tree goes through Python's logging to the root logger; this
# module puts one handler on it that hands each line, as the console prints
# it, to the IoGateway's Discord channel (GatewayOperationsModule.send, whose
# queue holds the lines until Discord is connected at seal).
#
#   startup()    attach the handler once the gateway is ready. Lines logged
#                before that are on the console only.
#   on_unseal()  detach it: the gateway is draining and takes no more.
#
# Not forwarded: what the Discord delivery path logs about itself (discord.py
# and the gateway's Discord provider and worker). A failed send that was
# forwarded would queue its own error.
#
# This is the one place a log line can be tested for audit; that test is
# deferred with audit logging. The level is the LOGGING_LEVEL variable's,
# applied by EnvironmentVariablesModule.
#
# -- Dependencies ------------------------------------------------------------
#   DatabaseOperationsModule
#   GatewayOperationsModule (send)
# ----------------------------------------------------------------------------

CHANNEL = "discord"
DELIVERY_LOGGERS = ("discord", "discord_gateway_provider", "discord_gateway_worker")


class GatewayLogHandler(logging.Handler):
  def __init__(self, send, loop: asyncio.AbstractEventLoop):
    super().__init__()
    self._send = send
    self._loop = loop
    self._thread = threading.get_ident()

  def emit(self, record: logging.LogRecord) -> None:
    if record.name in DELIVERY_LOGGERS or record.name.startswith("discord."):
      return
    try:
      line = self.format(record)
      if threading.get_ident() == self._thread:
        self._forward(line)
      else:
        # The gateway's queue belongs to the event loop: a line from another
        # thread is handed to the loop, never put on the queue from here.
        self._loop.call_soon_threadsafe(self._forward, line)
    except Exception:
      pass

  def _forward(self, line: str) -> None:
    try:
      self._send(CHANNEL, line)
    except Exception:
      # The gateway takes no more (draining): the console has the line.
      pass


class CoreLoggingModule(BaseModule):
  def __init__(self, app: FastAPI):
    super().__init__(app)
    self._database: DatabaseOperationsModule | None = None
    self._gateway: GatewayOperationsModule | None = None
    self._handler: GatewayLogHandler | None = None

  async def startup(self):
    self._database = self.get_module(DatabaseOperationsModule)
    await self._database.await_ready()
    self._gateway = self.get_module(GatewayOperationsModule)
    await self._gateway.await_ready()
    root = logging.getLogger()
    self._handler = GatewayLogHandler(self._gateway.send, asyncio.get_running_loop())
    # The console's own format, so the channel shows the lines as the console does.
    console = next((handler.formatter for handler in root.handlers if handler.formatter is not None), None)
    self._handler.setFormatter(console or logging.Formatter(logging.BASIC_FORMAT))
    root.addHandler(self._handler)
    self.raise_ready()

  async def on_seal(self):
    pass

  async def on_unseal(self):
    self._detach()

  async def shutdown(self):
    self._detach()
    self._gateway = None
    self._database = None

  def _detach(self) -> None:
    if self._handler is not None:
      logging.getLogger().removeHandler(self._handler)
      self._handler = None
