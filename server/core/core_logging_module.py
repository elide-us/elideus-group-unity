import asyncio
import copy
import os
import re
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
# install_logging also protects startup and isolated Setup, which never
# starts this module. The level is the LOGGING_LEVEL variable's,
# applied by EnvironmentVariablesModule.
#
# -- Dependencies ------------------------------------------------------------
#   DatabaseOperationsModule
#   GatewayOperationsModule (send)
# ----------------------------------------------------------------------------

CHANNEL = "discord"
DELIVERY_LOGGERS = ("discord", "discord_gateway_provider", "discord_gateway_worker")


# Uvicorn access records have their own handler. Format every destination
# independently, without caching a traceback on a shared LogRecord.
_QUERY = re.compile(r"(?i)(?:\?|%3f)[^\s\"'<>]*")
_AUTH = re.compile(r"(?i)\b(?:bearer|basic)(?:\s+|%20|\+)[^\s,;\"']+")
_TOKEN = re.compile(r"(?i)\b(?:eyJ[\w-]+\.[\w-]+\.[\w-]+|[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}\.[\w-]+)")
_HEADER = re.compile(r"""(?ix)\b(?:authorization|(?:set-)?cookie)(?:["']?\s*[:,=]\s*b?|%3a)[^\r\n]*""")
_FIELD = re.compile(
  r"""(?ix)(?<![\w-])(?:__Host-unity-[\w-]+|[\w-]*(?:token|secret|password|assertion)|pwd|code(?:_verifier)?|state|nonce|proof|"""
  r"""(?:pub_)?(?:email|display|subject|tenant)|payload|params|sql|connection_string)["']?\s*(?:[:=]|%3[ad])\s*"""
  r"""(?:"(?:\\.|[^"\\])*"|'(?:\\.|[^'\\])*'|[^\s,;}&]+)""")
_EMAIL = re.compile(r"(?<![\w.+-])[\w.+-]+@[\w.-]+\.[A-Za-z]{2,}")
_SQL = re.compile(r"(?is)\b(?:select\s+.+?\s+from|insert\s+into|update\s+\S+\s+set|delete\s+from|merge\s+into|(?:create|alter|drop)\s+(?:procedure|table|index))\b")
_PAYLOAD = re.compile(r"""(?ix)\b(?:payload|params|parameters|rows?|body|sql|connection_string)\s*[:=]|\{\s*['"]""")


def _safe_text(text: str) -> str:
  if len(text) > 8192:
    return "[oversized log line omitted]"
  if "Traceback (most recent call last)" in text:
    text = text.partition("Traceback (most recent call last)")[0] + "[traceback omitted]"
  if payload := _PAYLOAD.search(text):
    text = text[:payload.start()] + "[payload omitted]"
  if statement := _SQL.search(text):
    text = text[:statement.start()] + "[statement omitted]"
  text = _QUERY.sub("?[redacted]", text)
  text = _HEADER.sub("[header redacted]", text)
  text = _AUTH.sub("[credential redacted]", text)
  text = _TOKEN.sub("[token redacted]", text)
  text = _FIELD.sub("[field redacted]", text)
  text = _EMAIL.sub("[email redacted]", text)
  return text.replace("\r", r"\r").replace("\n", r"\n").replace("@", "@\u200b")


class SafeFormatter(logging.Formatter):
  def format(self, record: logging.LogRecord) -> str:
    try:
      safe = copy.copy(record)
      safe.exc_info = safe.exc_text = safe.stack_info = None
      if record.exc_info:
        kind, _, trace = record.exc_info
        while trace and trace.tb_next:
          trace = trace.tb_next
        location = "%s:%d" % (os.path.basename(trace.tb_frame.f_code.co_filename), trace.tb_lineno) if trace else "unknown"
        safe.msg = "Unhandled Exception (%s at %s)" % (kind.__name__, location)
        safe.args = ()
      elif record.name == "uvicorn.asgi":
        safe.msg, safe.args = "[ASGI message omitted]", ()
      elif record.name == "uvicorn.access" and isinstance(record.args, tuple) and len(record.args) == 5:
        _, method, target, protocol, status = record.args
        safe.msg = "%s %s HTTP/%s %s"
        safe.args = (method, target.partition("?")[0], protocol, status)
      elif isinstance(record.args, dict):
        safe.msg, safe.args = "[mapping omitted]", ()
      elif isinstance(record.args, tuple):
        safe.args = tuple(type(a).__name__ if isinstance(a, (BaseException, dict, list, tuple)) else a for a in record.args)
      return _safe_text(super().format(safe))
    except Exception as error:
      # Do not fall back to handleError, which can print the original args.
      return "Log formatting failed (%s)" % type(error).__name__


SAFE_FORMATTER = SafeFormatter(logging.BASIC_FORMAT)


def install_logging() -> None:
  logging.raiseExceptions = False
  logging.basicConfig(level=logging.INFO)
  for name in (None, "uvicorn", "uvicorn.error", "uvicorn.access"):
    for handler in logging.getLogger(name).handlers:
      handler.setFormatter(SAFE_FORMATTER)


class GatewayLogHandler(logging.Handler):
  def __init__(self, send, loop: asyncio.AbstractEventLoop):
    super().__init__()
    self._send = send
    self._loop = loop
    self._thread = threading.get_ident()

  def format(self, record: logging.LogRecord) -> str:
    return SAFE_FORMATTER.format(record)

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
