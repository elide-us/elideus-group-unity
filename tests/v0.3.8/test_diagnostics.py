import asyncio
import io
import logging
import uuid
from unittest import IsolatedAsyncioTestCase
from unittest.mock import AsyncMock, MagicMock, patch

from server.core.core_logging_module import GatewayLogHandler, SAFE_FORMATTER, install_logging
from server.kernel import kernel_context
from server.kernel.database_execution_providers.mssql_management_provider import MssqlManagementProvider
from server.kernel.database_execution_providers.mssql_management_worker import MssqlManagementWorker


class ScriptTests(IsolatedAsyncioTestCase):
  def setUp(self):
    handle = MagicMock()
    self.conn = conn = MagicMock(autocommit=True, commit=AsyncMock(), rollback=AsyncMock(), close=AsyncMock())
    self.cursor = cur = AsyncMock()
    conn.cursor = AsyncMock(return_value=cur)
    handle.pool.acquire.return_value.__aenter__.return_value = conn
    self.worker = MssqlManagementWorker(MssqlManagementProvider(handle))
    self.context = kernel_context(uuid.uuid4(), "setup")
    self.script = "first synthetic batch\nGO\nsecond synthetic batch"
    cur.nextset.side_effect = [True, False, False]

  async def test_one_commit_after_drain(self):
    result = await self.worker.run(self.context, self.script)
    self.assertEqual(result, 2)
    self.assertEqual(self.cursor.nextset.await_count, 3)
    self.cursor.close.assert_awaited_once()
    self.conn.commit.assert_awaited_once()
    self.conn.rollback.assert_not_called()
    self.assertTrue(self.conn.autocommit)

  async def failed(self, outcome):
    with self.assertLogs("mssql_management_provider") as logs, self.assertRaises(RuntimeError):
      await self.worker.run(self.context, self.script)
    self.assertIn(self.context.key_guid, str(logs.output))
    self.assertIn("outcome=" + outcome, str(logs.output))
    self.assertNotIn("opaque", str(logs.output))
    self.assertNotIn("synthetic batch", str(logs.output))

  async def test_late_result_error(self):
    self.cursor.nextset.side_effect = [True, False, RuntimeError("opaque")]
    await self.failed("rolled_back")
    self.conn.commit.assert_not_called()
    self.conn.rollback.assert_awaited_once()
    self.assertTrue(self.conn.autocommit)

  async def test_unknown_commit(self):
    self.conn.commit.side_effect = RuntimeError("opaque")
    await self.failed("unknown")
    self.conn.commit.assert_awaited_once()
    self.conn.rollback.assert_awaited_once()

  async def test_failed_rollback_discards_connection(self):
    self.cursor.execute.side_effect = RuntimeError("opaque")
    self.conn.rollback.side_effect = RuntimeError("opaque")
    await self.failed("unknown")
    self.conn.close.assert_awaited_once()
    self.assertFalse(self.conn.autocommit)


class LoggingTests(IsolatedAsyncioTestCase):
  async def test_independent_handlers_and_gateway(self):
    lines = []
    gateway = GatewayLogHandler(lambda _, line: lines.append(line), asyncio.get_running_loop())
    console, access, errors = io.StringIO(), io.StringIO(), io.StringIO()
    root = logging.getLogger()
    uv = logging.getLogger("uvicorn.access")
    err = logging.getLogger("uvicorn.error")
    with (patch.object(root, "handlers", [logging.StreamHandler(console)]),
          patch.object(uv, "handlers", [logging.StreamHandler(access)]), patch.object(uv, "propagate", False),
          patch.object(err, "handlers", [logging.StreamHandler(errors)]), patch.object(err, "propagate", False),
          patch.object(logging, "raiseExceptions", True)):
      install_logging()
      install_logging()
      root.warning("startup /oauth/callback/microsoft?code=MARKER&state=MARKER")
      root.addHandler(gateway)
      uv.warning('%s - "%s %s HTTP/%s" %d', "client", "GET", "/oauth/callback/microsoft?code=MARKER&state=MARKER", "1.1", 303)
      actor = str(uuid.uuid4())
      root.warning("Setup actor=%s operation=step Bearer MARKER", actor)
      root.warning('{"refresh_token":"MARKER","client_secret":"MARKER"}')
      root.warning("__Host-unity-setup=MARKER; __Host-unity-session=MARKER")
      root.warning("id_token=MARKER state=MARKER")
      root.warning("credential %s.MARKER", actor)
      root.warning("eyJMARKER.MARKER.MARKER")
      root.warning("Authorization: Basic MARKER")
      root.warning("SELECT MARKER FROM dbo.users")
      root.warning("SELECT\n MARKER\n FROM dbo.users")
      root.warning("payload=%s", {"unnamed":"MARKER"})
      root.warning("params = (1, 'MARKER')")
      root.warning("request /oauth/callback/microsoft%3Fcode%3DMARKER")
      root.warning("opaque %s", ["MARKER"])
      root.warning("MARKER" * 1500)
      root.warning("Failure: %s", RuntimeError("MARKER"))
      try:
        raise RuntimeError("arbitrary MARKER")
      except RuntimeError:
        err.exception("Exception in ASGI application")
        root.exception("Unhandled Exception MARKER")
      root.error("wrong %d", "MARKER")
    self.assertIn("startup", console.getvalue())
    self.assertIn("RuntimeError", errors.getvalue())
    self.assertIn("Log formatting failed", console.getvalue())
    self.assertIn("/oauth/callback/microsoft", access.getvalue())
    self.assertNotIn("?", access.getvalue())
    self.assertIn("actor=" + actor, console.getvalue())
    self.assertIn("actor=" + actor, str(lines))
    for output in [console.getvalue(), access.getvalue(), errors.getvalue(), str(lines)]:
      self.assertNotIn("MARKER", output)

  async def test_shared_record_unchanged(self):
    record = logging.LogRecord("setup_module", logging.ERROR, "", 1, "safe %s", ("code=MARKER",), None)
    self.assertNotIn("MARKER", SAFE_FORMATTER.format(record))
    self.assertEqual(record.getMessage(), "safe code=MARKER")
