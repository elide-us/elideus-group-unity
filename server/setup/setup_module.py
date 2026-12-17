import asyncio, glob, gzip, html, json, logging, os, re, uuid

from fastapi import FastAPI
from fastapi.responses import HTMLResponse, RedirectResponse, Response

from server.helpers import discover_classes
from server.kernel import BaseModule, DATABASE_VERSION, SecurityContext, kernel_context
from server.kernel.database_execution_providers import BaseDatabaseManagementWorker, BaseDatabaseTransactionProvider

logger = logging.getLogger(__name__.split('.')[-1])

# ----------------------------------------------------------------------------
# SetupModule
# ----------------------------------------------------------------------------
# Runs instead of the application while SETUP_ENABLED=1: the lifespan opens
# it, no module is loaded and nothing seals. There may be no database to read,
# so it stands on no other module and takes what it needs from migrations/ in
# the image: the installer, the version scripts, and the query texts in
# kernel.json.gz.
#
# The page is the whole site in setup mode. The database step starts with the
# server; each of the others waits for its button:
#   1. Database       blank: the installer. Older: the version scripts, in order.
#   2. Administrator  stub (see _initialize_admin)
#   3. Packages       reports only (see _update_packages)
#
# A utility beside the application, not part of it: its two addresses are bound
# here by hand, and etg.http_routes describes them as SETUP rows (Aaron
# 2026-12-17). In live mode it is loaded and listed like any module, and idle.
# ----------------------------------------------------------------------------

MIGRATIONS = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "migrations")
VERSION_SCRIPT = re.compile(r"v(\d+\.\d+\.\d+)([a-z]?)_\w+\.sql")
# The page is a stand-in until the client has setup pages.
DOCUMENT = """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
%s
<title>Setup</title>
<style>
body { font: 16px/1.5 system-ui, sans-serif; max-width: 34rem; margin: 15vh auto; padding: 0 1rem; color: #1a1a1a; }
button { font: inherit; padding: .75rem 1rem; border: 1px solid #8a8a8a; border-radius: 4px; background: none; cursor: pointer; }
</style>
</head>
<body>
<h1>Setup</h1>
%s
</body>
</html>
"""


def _version(text: str) -> tuple[int, ...]:
  return tuple(int(part) for part in re.findall(r"\d+", text))


class SetupModule(BaseModule):
  def __init__(self, app: FastAPI):
    super().__init__(app)
    self._steps = (("Prepare the database", self._prepare_database), ("Initialize the administrator", self._initialize_admin), ("Update the packages", self._update_packages))
    self._results: list[str] = []
    self._failed = False
    self._task: asyncio.Task | None = None
    self._provider: BaseDatabaseTransactionProvider | None = None
    self._worker: BaseDatabaseManagementWorker | None = None
    self._context: SecurityContext | None = None
    self._installer: str | None = None
    self._queries: dict[str, str] = {}

  async def startup(self):
    self.raise_ready()

  async def on_seal(self):
    pass

  async def on_unseal(self):
    pass

  async def shutdown(self):
    pass

  # -- Setup mode ------------------------------------------------------------

  async def open(self) -> None:
    self.app.router.routes.clear()
    self.app.add_api_route("/", self.read_page, methods=["GET"], name="setup_page")
    self.app.add_api_route("/", self.run_step, methods=["POST"], name="setup_step")
    logger.info("Setup mode: no module is loaded and nothing seals; the site is the setup page")
    self._task = asyncio.create_task(self._run(*self._steps[0]))

  async def close(self) -> None:
    if self._provider is not None:
      await self._provider.disconnect()

  async def read_page(self) -> Response:
    lines = ["<p>%s</p>" % html.escape(result) for result in self._results]
    running, step = not self._task.done(), len(self._results)
    if running:
      lines.append("<p>%s: running</p>" % self._steps[step][0])
    elif step < len(self._steps):
      if self._failed:
        lines.append("<p>That step failed. The log has the reason.</p>")
      lines.append('<form method="post" action="/?step=%d"><button>%s</button></form>' % (step, self._steps[step][0]))
    else:
      lines.append("<p><strong>The server is updated. Set SETUP_ENABLED to 0 and restart.</strong></p>")
    return HTMLResponse(DOCUMENT % ('<meta http-equiv="refresh" content="2">' if running else "", "\n".join(lines)))

  async def run_step(self, step: int) -> Response:
    # Only the step the page is waiting on: a second press of the same button starts nothing.
    if self._task.done() and step == len(self._results) < len(self._steps):
      self._task = asyncio.create_task(self._run(*self._steps[step]))
    return RedirectResponse("/", status_code=303)

  async def _run(self, name: str, action) -> None:
    logger.info("Setup: %s", name)
    self._failed = False
    try:
      result = await action()
      logger.info("Setup: %s", result)
      self._results.append(result)
    except Exception as e:
      # The page is open to anyone while the flag is on: the reason goes to the log only.
      logger.error("Setup: %s failed: %s", name, e)
      self._failed = True

  # -- Steps -----------------------------------------------------------------

  async def _prepare_database(self) -> str:
    version = await self._read_version()
    if version is None:
      await self._apply(self._installer)
      return "Installed the database at %s." % await self._read_version()
    if _version(version) > _version(DATABASE_VERSION):
      raise RuntimeError("the database is at %s, newer than this build (%s)" % (version, DATABASE_VERSION))
    for path in self._upgrade_scripts(version):
      await self._apply(path)
    reached = await self._read_version()
    if reached != DATABASE_VERSION:
      raise RuntimeError("the database is at %s after the version scripts, this build needs %s" % (reached, DATABASE_VERSION))
    return "The database is at %s." % reached if reached == version else "Upgraded the database from %s to %s." % (version, reached)

  async def _initialize_admin(self) -> str:
    # Stub for the first sign-in claiming the administrator. The browser sign-in
    # in setup mode is not built; until it is, the REPL's init admin does this.
    return "Administrator: stub, init admin in the REPL does it for now."

  async def _update_packages(self) -> str:
    # Stand-in for the package update: fetch the latest published packages from
    # the release endpoint and install them. The endpoint is not built; until it
    # is, the REPL's install does this by hand.
    return "Installing packages: kernel, core, setup."

  # -- Database --------------------------------------------------------------

  async def _connect(self) -> None:
    # The newest folder with exports: a version's own packages can only be made after it has run.
    release = max(glob.glob(os.path.join(MIGRATIONS, "v*", "kernel.json.gz")), key=lambda path: _version(os.path.basename(os.path.dirname(path))))
    self._installer = max(glob.glob(os.path.join(os.path.dirname(release), "installer_*.sql")))
    with gzip.open(release, "rt", encoding="utf-8") as f:
      operations = [row["data"] for row in json.load(f)["rows"] if row["table"] == "db_operations"]
    self._context = kernel_context(uuid.UUID(os.environ["NS_HASH"]), "setup")

    providers = discover_classes("server.kernel.database_execution_providers", "_provider")
    workers = discover_classes("server.kernel.database_execution_providers", "_worker")
    match os.getenv("SQL_PROVIDER"):
      case "AZURE_SQL_CONNECTION_STRING":
        self._queries = {operation["pub_op"]: operation["pub_query_mssql"] for operation in operations}
        provider = providers["mssql_transaction_provider"](os.environ["AZURE_SQL_CONNECTION_STRING"])
        self._worker = workers["mssql_management_worker"](providers["mssql_management_provider"](provider))
      case name:
        raise RuntimeError("unknown SQL_PROVIDER %s" % name)
    await provider.connect()
    self._provider = provider

  async def _read_version(self) -> str | None:
    """The database_version row, None for a blank database."""
    if self._provider is None:
      await self._connect()
    if await self._provider.query(self._queries["db:contracts:db:physical_table_list:1"], None, self._context.key_guid) is None:
      return None
    row = await self._provider.query(self._queries["db:service:system:configuration_read_version:1"], None, self._context.key_guid)
    if row is None:
      raise RuntimeError("the database has tables and no database_version")
    return row["pub_value"]

  def _upgrade_scripts(self, version: str) -> list[str]:
    found = []
    for path in glob.glob(os.path.join(MIGRATIONS, "**", "v*.sql"), recursive=True):
      match = VERSION_SCRIPT.fullmatch(os.path.basename(path))
      if match and _version(version) < _version(match[1]) <= _version(DATABASE_VERSION):
        found.append((_version(match[1]), match[2], path))
    return [path for _, _, path in sorted(found)]

  async def _apply(self, path: str) -> None:
    with open(path, encoding="utf-8") as f:
      script = f.read()
    batches = await self._worker.run(self._context, script)
    logger.info("Setup: applied %s (%d batches)", os.path.basename(path), batches)
