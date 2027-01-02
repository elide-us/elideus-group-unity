import asyncio, glob, gzip, hmac, html, json, logging, os, re, secrets, uuid

from fastapi import FastAPI
from fastapi.responses import HTMLResponse, RedirectResponse, Response

from server.core.auth_execution_providers.microsoft_identity_provider import MicrosoftIdentityProvider
from server.helpers import deterministic_guid, discover_classes, unpackaged_key
from server.kernel import BaseModule, DATABASE_VERSION, SecurityContext, kernel_context
from server.kernel.database_execution_module import GraphRows, package_order
from server.kernel.database_execution_providers import BaseDatabaseManagementWorker, BaseDatabaseTransactionProvider, ComposedDatabaseManagementProvider, EngineQueries, EngineStructure

logger = logging.getLogger(__name__.split('.')[-1])

# ----------------------------------------------------------------------------
# SetupModule
# ----------------------------------------------------------------------------
# Runs instead of the application while SETUP_ENABLED=1: the lifespan opens
# it, no module is loaded and nothing seals. There may be no database to read,
# so it stands on no other module and takes what it needs from migrations/ in
# the image: the installer, the package files, and the query texts in
# kernel.json.gz and core.json.gz, the packages they come from.
#
# The page is the whole site in setup mode. The database step starts with the
# server; each of the others waits for its button:
#   1. Database       blank: the installer, the one script this module runs.
#                     Installed: nothing is written
#   2. Packages       every package file newer than what is installed; after each,
#                     the schema is brought to its rows (see _install_packages, _conform).
#                     A graph row is written as the file has it; a data row only
#                     when the database lacks it
#   3. Administrator  none yet: the first sign-in becomes it (see _claim_admin)
#
# It is the REPL's tooling, automated: install, rebuild and init admin do the
# same by hand, and neither does what the other does not.
#
# The administrator's sign-in is the person's, in their browser: the page's
# button goes to Microsoft, and Microsoft sends the browser back here with a
# code. What is written is what the REPL's init admin writes. The page is open
# to anyone while the flag is on, so nothing is written once an administrator
# exists.
#
# A utility beside the application, not part of it: its three addresses are
# bound here by hand, and etg.http_routes describes them as SETUP rows (Aaron
# 2026-12-17). In live mode it is loaded and listed like any module, and idle.
# ----------------------------------------------------------------------------

MIGRATIONS = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "migrations")
ADMINISTRATOR_ROLE = "ROLE_GLOBAL_ADMIN"
# Where a package is registered and where its needs are rows.
MANIFEST_SCHEMA, MANIFEST_TABLE, DEPENDENCIES_TABLE = "dbo", "service_packages_manifest", "service_packages_dependencies"
# Identity providers the page names and does not offer yet.
COMING_SOON = ("Discord", "Google", "Apple")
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
    self._steps = (("Prepare the database", self._prepare_database), ("Install the packages", self._install_packages), ("Initialize the administrator", self._initialize_admin))
    self._results: list[str] = []
    self._failed = False
    self._task: asyncio.Task | None = None
    self._provider: BaseDatabaseTransactionProvider | None = None
    self._management: ComposedDatabaseManagementProvider | None = None
    self._worker: BaseDatabaseManagementWorker | None = None
    self._context: SecurityContext | None = None
    self._namespace: uuid.UUID | None = None
    self._folder: str | None = None
    self._installer: str | None = None
    self._queries: dict[str, str] = {}
    self._identity: MicrosoftIdentityProvider | None = None
    # The administrator step found none and waits for a sign-in; the state and nonce of the one it sent out.
    self._offer = False
    self._sign_in: tuple[str, str] | None = None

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
    # Where Microsoft sends the browser back: the path of ENTRA_AUTH_REDIRECT.
    self.app.add_api_route("/oauth/callback/microsoft", self.complete_sign_in, methods=["GET"], name="setup_sign_in")
    logger.info("Setup mode: no module is loaded and nothing seals; the site is the setup page")
    self._task = asyncio.create_task(self._run(*self._steps[0]))

  async def close(self) -> None:
    if self._identity is not None:
      await self._identity.disconnect()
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
      if self._offer:
        lines.append("<p>There is no administrator. The first sign-in becomes it.</p>")
        lines.append('<form method="post" action="/?step=%d"><button>Sign in with Microsoft</button></form>' % step)
        lines += ["<p><button disabled>%s: coming soon</button></p>" % name for name in COMING_SOON]
      else:
        lines.append('<form method="post" action="/?step=%d"><button>%s</button></form>' % (step, self._steps[step][0]))
    else:
      lines.append("<p><strong>The server is updated. Set SETUP_ENABLED to 0 and restart.</strong></p>")
    return HTMLResponse(DOCUMENT % ('<meta http-equiv="refresh" content="2">' if running else "", "\n".join(lines)))

  async def run_step(self, step: int) -> Response:
    # Only the step the page is waiting on: a second press of the same button starts nothing.
    if self._task.done() and step == len(self._results) < len(self._steps):
      if self._offer:
        # The step waits on the person: the press goes to Microsoft and comes back to complete_sign_in.
        self._sign_in = (secrets.token_urlsafe(32), secrets.token_urlsafe(32))
        return RedirectResponse(self._identity.sign_in_address(*self._sign_in), status_code=303)
      self._task = asyncio.create_task(self._run(*self._steps[step]))
    return RedirectResponse("/", status_code=303)

  async def complete_sign_in(self, code: str | None = None, state: str | None = None, error: str | None = None) -> Response:
    # Anyone can call this address. Only the sign-in this page sent out is taken, and once;
    # anything else leaves a pending one in place, so a stranger cannot cancel it.
    pending = self._sign_in
    if pending is None or not self._task.done() or not hmac.compare_digest((state or "").encode("utf-8"), pending[0].encode("utf-8")):
      logger.warning("Setup: a sign-in came back that this page did not send out; ignored")
    else:
      self._sign_in = None
      self._task = asyncio.create_task(self._run(self._steps[len(self._results)][0], lambda: self._claim_admin(code, error, pending[1])))
    return RedirectResponse("/", status_code=303)

  async def _run(self, name: str, action) -> None:
    logger.info("Setup: %s", name)
    self._failed = False
    try:
      result = await action()
      # No result: the step waits on the person and is not done.
      if result is None:
        return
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
    # An installed database is upgraded by its packages, in the next step. No script runs against it.
    return "The database is at %s. Nothing written." % version

  async def _install_packages(self) -> str:
    # Every package file of the release, none named here. The order is worked
    # out at the press, from the dependency rows of the files and of the
    # database, by the kernel's package_order: nothing lists it (Aaron 2026-12-18).
    files: dict[str, dict] = {}
    for path in sorted(glob.glob(os.path.join(self._folder, "*.json.gz"))):
      with gzip.open(path, "rt", encoding="utf-8") as f:
        package = json.load(f)
      files[package["package"]] = package
    manifest = {row["pub_name"]: row for row in await self._query("db:service:packages:manifest_read_all:1", None) or []}
    # pub_is_sealed on a manifest row says one thing: that package's install ran to its end.
    finished = {name for name, row in manifest.items() if row["pub_is_sealed"]}
    names = {row["key_guid"].upper(): name for name, row in manifest.items()} | {self._key(MANIFEST_TABLE, name): name for name in files}
    needs = {(row["ref_package_guid"].upper(), row["ref_dependency_guid"].upper()) for row in await self._query("db:service:packages:dependency_read_all:1", None) or []}
    # A file's rows carry no owner: the one that needs is the file's own package.
    needs |= {(self._key(MANIFEST_TABLE, name), row["data"]["ref_dependency_guid"].upper())
              for name, package in files.items() for row in package["rows"] if row["table"] == DEPENDENCIES_TABLE}
    # Refused before anything is written.
    for package, dependency in sorted(needs):
      if dependency not in names:
        raise RuntimeError("%s needs a package that is in no file and not in the database" % names[package])
    empty = {name: [] for name in GraphRows.model_fields}
    order = package_order(GraphRows(**{**empty, "packages": [{"key_guid": key, "pub_name": name} for key, name in names.items()],
                                       "package_dependencies": [{"ref_package_guid": package, "ref_dependency_guid": dependency} for package, dependency in sorted(needs)]}))
    # A package installs when it is not installed, when its install never ran
    # to its end, or when its file is newer than what is installed. An older
    # file is named and left.
    install = [name for name in order if name in files and (name not in finished or _version(files[name]["version"]) > _version(manifest[name]["pub_version"]))]
    older = [name for name in order if name in files and name in finished and _version(files[name]["version"]) < _version(manifest[name]["pub_version"])]
    for name in install:
      for dependency in sorted(names[d] for package, d in needs if package == order[name]):
        if dependency not in finished and dependency not in install:
          raise RuntimeError("%s needs %s, which is not installed and has no file" % (name, dependency))
    # The tables whose rows are package data, as the release's own files list them.
    declared = {row["data"]["key_guid"].upper(): "%s.%s" % (row["data"]["pub_schema"], row["data"]["pub_name"])
                for package in files.values() for row in package["rows"] if row["table"] == "db_tables"}
    exported = {declared[row["data"]["ref_table_guid"].upper()] for package in files.values() for row in package["rows"]
                if row["table"] == "service_packages_tables" and row["data"]["ref_table_guid"].upper() in declared}
    said: list[str] = []
    for name in install:
      said += await self._install_package(files[name], manifest.get(name), exported)
    # The kernel's install wrote the database's version: the packages bring the database to the build, nothing else does.
    reached = await self._read_version()
    if reached != DATABASE_VERSION:
      raise RuntimeError("the database is at %s after the packages, this build needs %s" % (reached, DATABASE_VERSION))
    text = "Installed the packages: %s." % ", ".join("%s %s" % (name, files[name]["version"]) for name in install) if install else "The packages are installed. Nothing written."
    if older:
      text += " Left as installed, the file is older: %s." % ", ".join("%s %s" % (name, files[name]["version"]) for name in older)
    return " ".join([text] + list(dict.fromkeys(said)))

  async def _install_package(self, package: dict, installed: dict | None, exported: set[str]) -> list[str]:
    # As the REPL's install: registered as not finished, every row whose table
    # exists, what the file no longer holds removed, the schema brought to
    # the rows, the rows that were cut short or had no table, the finish. One
    # statement a row and no transaction: a failure leaves the package not
    # finished, and the next press merges it again by key.
    name, rows = package["package"], package["rows"]
    key = self._key(MANIFEST_TABLE, name)
    logger.info("Setup: installing %s %s, %d rows", name, package["version"], len(rows))
    entry = {"key_guid": key, "ref_package_guid": key, "pub_name": name, "pub_version": package["version"], "pub_is_sealed": 0}
    # The version replaced stays on the row. An install taken up again leaves what its first try wrote there.
    if installed is None:
      entry["pub_last_version"] = None
    elif installed["pub_is_sealed"]:
      entry["pub_last_version"] = installed["pub_version"]
    await self._merge(MANIFEST_SCHEMA, MANIFEST_TABLE, entry)
    await self._park(package, key)
    # A graph row goes in with the columns its table holds now, so what refers
    # to it finds it and every place is back before the schema is read; cut
    # short, or with no table yet, it goes in whole once the schema has
    # followed. A data row is written once, whole, when its table can take it.
    held = await self._columns()
    now, later = [], []
    for row in rows:
      columns = held.get("%s.%s" % (row["schema"], row["table"]))
      if columns is not None and set(row["data"]) <= columns:
        now.append(row)
        continue
      later.append(row)
      if columns is not None and row["schema"] == "etg":
        now.append({**row, "data": {column: value for column, value in row["data"].items() if column in columns}})
    await self._merge_rows(now, key)
    said = await self._conform(await self._remove(package, key, exported))
    await self._merge_rows(later, key)
    if name == "kernel":
      # The install's own record, as its manifest row is: what stands on the
      # kernel takes its version. unpackaged, this installation's own data
      # with no file, and the database itself (Aaron 2027-01-01).
      await self._merge(MANIFEST_SCHEMA, MANIFEST_TABLE, {"key_guid": unpackaged_key(self._namespace), "pub_version": package["version"]})
      await self._merge("dbo", "service_system_configuration", {"key_guid": self._key("service_system_configuration", "database_version"), "pub_value": package["version"]})
    if await self._provider.execute(self._queries["db:service:packages:manifest_seal:1"], (key,), self._context.key_guid) != 1:
      raise RuntimeError("the install of %s could not be marked finished" % name)
    logger.info("Setup: %s %s installed", name, package["version"])
    return said

  async def _park(self, package: dict, key: str) -> None:
    # A row-by-row merge cannot pass through a reorder: for a moment two rows
    # would hold one place. Every place this package holds under a unique
    # constraint of a graph table steps aside first, above every place the
    # table holds and the file gives; the merge puts back each one the file
    # still has and _remove takes the rest. A place is a whole number the
    # file gives, never below zero. The constraints are read from the rows;
    # none is named here.
    places: dict[tuple[str, str, str], list[int]] = {}
    for row in package["rows"]:
      for column, value in row["data"].items():
        if type(value) is int:
          places.setdefault((row["schema"], row["table"], column), []).append(value)
    tables = {table["key_guid"]: table for table in await self._query("db:contracts:db:table_read_all:1", None) or []}
    unique = {constraint["key_guid"]: tables.get(constraint["ref_table_guid"])
              for constraint in await self._query("db:contracts:db:constraint_read_all:1", None) or [] if constraint["pe_name"] == "UNIQUE"}
    owned = await self._tables("db:contracts:db:physical_table_list_with_package_column:1")
    parked: set[tuple[str, str, str]] = set()
    for column in await self._query("db:contracts:db:constraint_column_read_all:1", None) or []:
      table = unique.get(column["ref_constraint_guid"])
      if table is None or table["pub_schema"] != "etg":
        continue
      place = (table["pub_schema"], table["pub_name"], column["pub_name"])
      given = places.get(place)
      if place in parked or not given or min(given) < 0 or "%s.%s" % place[:2] not in owned:
        continue
      parked.add(place)
      text = await self._management.generate(self._context, "park", schema=place[0], table=place[1], column=place[2])
      if await self._provider.execute(text, (max(given), key, max(given)), self._context.key_guid) < 0:
        raise RuntimeError("%s.%s: the places in %s could not be set aside" % place)

  async def _remove(self, package: dict, key: str, exported: set[str]) -> dict[str, list[dict]]:
    # An install over an older version leaves the package's graph rows equal
    # to its file: a row the package owns in a graph table and the file no
    # longer holds goes, what refers before what is referred to. Only the
    # graph: a row in a data table may be the installation's own by now, and
    # stays. Answers the table and procedure declarations that went.
    kept: dict[str, set[str]] = {}
    for row in package["rows"]:
      kept.setdefault("%s.%s" % (row["schema"], row["table"]), set()).add(row["data"]["key_guid"].upper())
    tables = await self._query("db:contracts:db:table_read_all:1", None) or []
    procedures = await self._query("db:contracts:db:procedure_read_all:1", None) or []
    owned = await self._tables("db:contracts:db:physical_table_list_with_package_column:1")
    named = {table["key_guid"]: "%s.%s" % (table["pub_schema"], table["pub_name"]) for table in tables}
    refers: dict[str, set[str]] = {}
    for constraint in await self._query("db:contracts:db:constraint_read_all:1", None) or []:
      if constraint["pe_name"] == "FOREIGN_KEY" and constraint["ref_table_guid"] in named and constraint.get("ref_referenced_table_guid") in named:
        refers.setdefault(named[constraint["ref_table_guid"]], set()).add(named[constraint["ref_referenced_table_guid"]])
    depth: dict[str, int] = {}

    def place(name: str, path: tuple[str, ...]) -> int:
      if name not in depth:
        depth[name] = 1 + max((place(other, path + (name,)) for other in sorted(refers.get(name, ())) if other != name and other not in path), default=0)
      return depth[name]

    gone: set[str] = set()
    for name in sorted((table for table in exported if table.startswith("etg.") and table in owned), key=lambda table: (-place(table, ()), table)):
      schema, table = name.split(".", 1)
      text = await self._management.generate(self._context, "owned_keys", schema=schema, table=table)
      stale = [row["key_guid"].upper() for row in await self._provider.query(text, (key,), self._context.key_guid) or []
               if row["key_guid"].upper() not in kept.get(name, set())]
      if not stale:
        continue
      text = await self._management.generate(self._context, "delete_row", schema=schema, table=table)
      for row in stale:
        if await self._provider.execute(text, (row,), self._context.key_guid) < 0:
          raise RuntimeError("%s did not give up the row %s" % (name, row))
      gone.update(stale)
      logger.info("Setup: %s no longer holds %d row(s) of %s: removed", package["package"], len(stale), name)
    return {"tables": [table for table in tables if table["key_guid"].upper() in gone],
            "procedures": [procedure for procedure in procedures if procedure["key_guid"].upper() in gone]}

  async def _columns(self) -> dict[str, set[str]]:
    # The columns each table holds, as the engine reports them.
    held: dict[str, set[str]] = {}
    for row in await self._query("db:contracts:db:physical_column_read_all:1", None) or []:
      held.setdefault("%s.%s" % (row["ss_name"], row["st_name"]), set()).add(row["sc_name"])
    return held

  async def _merge_rows(self, rows: list, package: str) -> None:
    if not rows:
      return
    # The owner is stamped on a row whose table has the column, unless the row names one.
    owned = await self._tables("db:contracts:db:physical_table_list_with_package_column:1")
    for row in rows:
      data = dict(row["data"])
      if "%s.%s" % (row["schema"], row["table"]) in owned:
        data.setdefault("ref_package_guid", package)
      # A graph row is the package's and is written as the file has it. A data
      # row is the installation's once it is there: a package brings one that
      # is missing and never writes over one (Aaron 2027-01-01).
      if row["schema"] == "etg":
        await self._merge(row["schema"], row["table"], data)
      else:
        await self._insert(row["schema"], row["table"], data)

  async def _merge(self, schema: str, table: str, data: dict) -> None:
    # The statement is the management provider's; setup holds no query text.
    text = await self._management.generate(self._context, "merge_row", schema=schema, table=table, columns=list(data))
    if await self._provider.execute(text, tuple(data.values()), self._context.key_guid) != 1:
      raise RuntimeError("%s.%s did not take the row %s" % (schema, table, data.get("key_guid")))

  async def _insert(self, schema: str, table: str, data: dict) -> None:
    text = await self._management.generate(self._context, "insert_row", schema=schema, table=table, columns=list(data))
    if await self._provider.execute(text, tuple(data.values()), self._context.key_guid) not in (0, 1):
      raise RuntimeError("%s.%s did not take the row %s" % (schema, table, data.get("key_guid")))

  async def _materialize(self) -> None:
    # Create only: the tables and procedures the rows declare and the database
    # lacks. The rows are read here, the text is the management provider's, the
    # run the worker's: no workflow engine runs in setup mode.
    script = await self._management.generate(
      self._context, "create_missing",
      tables=await self._query("db:contracts:db:table_read_all:1", None) or [],
      columns=await self._query("db:contracts:db:column_read_all:1", None) or [],
      indexes=await self._query("db:contracts:db:index_read_all:1", None) or [],
      index_columns=await self._query("db:contracts:db:index_column_read_all:1", None) or [],
      constraints=await self._query("db:contracts:db:constraint_read_all:1", None) or [],
      constraint_columns=await self._query("db:contracts:db:constraint_column_read_all:1", None) or [],
      procedures=await self._query("db:contracts:db:procedure_read_all:1", None) or [],
      physical_tables=await self._query("db:contracts:db:physical_table_list:1", None) or [],
      physical_procedures=await self._query("db:contracts:db:physical_procedure_read_all:1", None) or [],
    )
    if script is not None:
      logger.info("Setup: created what was declared and missing (%d batches)", await self._worker.run(self._context, script))

  async def _conform(self, removed: dict[str, list[dict]]) -> list[str]:
    # The schema follows the rows (the rows win, Aaron 2026-12-28). What the
    # rows declare and the engine lacks is created. A declared table the
    # engine holds with other columns, indexes or constraints is rebuilt from
    # its rows, its data carried over by column name, all of them in one
    # transaction; read again afterwards, a table that still differs fails
    # the step. A procedure is brought to its row. What the rows no longer
    # declare goes, a table only when it is empty. populate is the same
    # comparison the other way. Answers what the page says of it.
    said: list[str] = []
    await self._materialize()
    script = await self._rebuild(await self._structure())
    if script is not None:
      logger.info("Setup: rebuilt the tables that differed from their rows (%d batches)", await self._worker.run(self._context, script))
      if await self._rebuild(await self._structure()) is not None:
        raise RuntimeError("tables still differ from their rows after the rebuild")
      said.append("Rebuilt the tables that differed from their rows.")
    structure = await self._structure()
    script = await self._management.generate(self._context, "procedures", structure=structure,
                                             procedures=await self._query("db:contracts:db:procedure_read_all:1", None) or [])
    if script is not None:
      logger.info("Setup: brought the procedures to their rows (%d batches)", await self._worker.run(self._context, script))
    held = {table.name for table in structure.tables} | {procedure.name for procedure in structure.procedures}
    tables = [table for table in removed["tables"] if "%s.%s" % (table["pub_schema"], table["pub_name"]) in held]
    procedures = [procedure for procedure in removed["procedures"] if "%s.%s" % (procedure["pub_schema"], procedure["pub_name"]) in held]
    script = await self._management.generate(self._context, "drop_removed", tables=tables, procedures=procedures)
    if script is not None:
      logger.info("Setup: dropped what the rows no longer declare (%d batches)", await self._worker.run(self._context, script))
      physical = await self._tables("db:contracts:db:physical_table_list:1")
      left = sorted(name for name in ("%s.%s" % (table["pub_schema"], table["pub_name"]) for table in tables) if name in physical)
      if left:
        logger.warning("Setup: no longer declared and not empty, left in place: %s", ", ".join(left))
        said.append("No longer declared and not empty, left in place: %s." % ", ".join(left))
    return said

  async def _structure(self) -> EngineStructure:
    # The engine's own report of its tables and procedures, by the reads the live reflection uses.
    reads = {
      "types": "db:contracts:primitives:type_read_all:1",
      "tables": "db:contracts:db:physical_table_read_all:1",
      "columns": "db:contracts:db:physical_column_read_all:1",
      "indexes": "db:contracts:db:physical_index_read_all:1",
      "index_columns": "db:contracts:db:physical_index_column_read_all:1",
      "constraints": "db:contracts:db:physical_constraint_read_all:1",
      "key_columns": "db:contracts:db:physical_key_column_read_all:1",
      "reference_columns": "db:contracts:db:physical_reference_column_read_all:1",
      "procedures": "db:contracts:db:physical_procedure_read_all:1",
    }
    return await self._provider.reflect(EngineQueries(**{name: self._queries[op] for name, op in reads.items()}), self._context.key_guid)

  async def _rebuild(self, structure: EngineStructure) -> str | None:
    return await self._management.generate(
      self._context, "rebuild",
      tables=await self._query("db:contracts:db:table_read_all:1", None) or [],
      columns=await self._query("db:contracts:db:column_read_all:1", None) or [],
      indexes=await self._query("db:contracts:db:index_read_all:1", None) or [],
      index_columns=await self._query("db:contracts:db:index_column_read_all:1", None) or [],
      constraints=await self._query("db:contracts:db:constraint_read_all:1", None) or [],
      constraint_columns=await self._query("db:contracts:db:constraint_column_read_all:1", None) or [],
      structure=structure,
    )

  async def _tables(self, operation: str) -> set[str]:
    return {"%s.%s" % (row["ss_name"], row["st_name"]) for row in await self._query(operation, None) or []}

  async def _initialize_admin(self) -> str | None:
    if await self._administrators():
      return "An administrator exists. Nothing written."
    # Before anyone is sent to Microsoft: the rows a grant refers to come with the packages.
    await self._entitlements()
    self._identity = MicrosoftIdentityProvider(os.environ["ENTRA_CLIENT_ID"], os.environ["ENTRA_AUTH_SECRET"], os.environ["ENTRA_AUTH_REDIRECT"])
    await self._identity.connect()
    self._offer = True
    return None

  async def _claim_admin(self, code: str | None, error: str | None, nonce: str) -> str:
    # What the REPL's init admin writes, with its keys, under the setup context
    # and unpackaged on every row: the account, its home organization and
    # its membership of it as MANAGER, its identity, the role and one grant of
    # every entitlement.
    if error or not code:
      raise RuntimeError("Microsoft returned %s" % ("an error" if error else "no code"))
    token = await self._identity.exchange(code)
    if token is None:
      raise RuntimeError("Microsoft refused the code")
    kid = self._identity.key_id(token)
    claims = await self._identity.verify(token, next((key for key in await self._identity.fetch_keys() if key.kid == kid), None))
    if not hmac.compare_digest((claims.nonce or "").encode("utf-8"), nonce.encode("utf-8")):
      raise RuntimeError("the id_token was not issued for this sign-in")
    # Read again at the write: the REPL or another instance may have made one since the page offered.
    if await self._administrators():
      self._offer = False
      return "An administrator exists. Nothing written."
    provider = self._key("primitives_enums", "identity_provider.%s" % claims.provider)
    link = await self._query("db:system:accounts:identity_read_by_subject:1", (provider, claims.subject))
    # One object, always: no answer is not "no link".
    if not isinstance(link, dict) or link.get("ref_user_guid", "") is not None:
      raise RuntimeError("the identity is already an account, or could not be read as a new one; nothing written")
    entitlements = await self._entitlements()
    user, granted = str(uuid.uuid4()).upper(), self._key("system_security_contexts", "setup")
    try:
      # The membership's record number: burned once drawn, as any number is.
      issued = await self._query("db:system:audit:sequence_next:1", (
        self._key("system_audit_sequences", "organization_membership"), self._key("modules", self.__class__.__name__), None, None))
      # Parameter order is the operation's input model order.
      created = await self._query("db:system:accounts:identity_first_seen:1", (
        self._key("system_accounts_identities", "%s.%s" % (claims.provider, claims.subject)), user,
        self._key("primitives_enums", "account_kind.INTERACTIVE"), claims.email, claims.display, provider, claims.subject, claims.tenant,
        self._key("system_accounts_roles", "%s.%s" % (user, ADMINISTRATOR_ROLE)), self._key("service_security_roles", ADMINISTRATOR_ROLE),
        self._key("system_accounts_entitlements", "%s.%s" % (user, entitlements[0]["pub_name"])), entitlements[0]["key_guid"], granted,
        str(uuid.uuid4()).upper(), self._key("primitives_enums", "organization_kind.PERSONAL"),
        str(uuid.uuid4()).upper(), self._key("primitives_enums", "organization_role.MANAGER"), issued["pub_number_to"],
      ))
    except Exception as e:
      # One transaction, rolled back whole. The error text can carry the subject: its type only.
      raise RuntimeError("the administrator's rows were refused (%s)" % type(e).__name__) from None
    if not isinstance(created, dict) or str(created.get("key_guid")).upper() != user:
      raise RuntimeError("db:system:accounts:identity_first_seen:1 did not answer with the account it created")
    self._offer = False
    # No operation grants them all at once, so the rest follow one by one: a failure leaves fewer grants, never more.
    missed = [entitlement["pub_name"] for entitlement in entitlements[1:] if await self._provider.execute(
      self._queries["db:system:accounts:entitlement_grant:1"],
      (self._key("system_accounts_entitlements", "%s.%s" % (user, entitlement["pub_name"])), unpackaged_key(self._namespace), user, entitlement["key_guid"], granted),
      self._context.key_guid) != 1]
    if missed:
      raise RuntimeError("the administrator is in place without %s: grant them by hand" % ", ".join(missed))
    return "Initialized the administrator."

  async def _administrators(self) -> list:
    # First login claims admin: the enabled INTERACTIVE accounts holding the role, as the live boot counts them.
    return await self._query("db:system:accounts:role_read_administrators:1", (
      self._key("service_security_roles", ADMINISTRATOR_ROLE), self._key("primitives_enums", "account_kind.INTERACTIVE"))) or []

  async def _entitlements(self) -> list:
    rows = await self._query("db:service:security:entitlement_read_all:1", None)
    if not rows:
      raise RuntimeError("the entitlement catalogue is empty: install the packages before the administrator")
    return rows

  def _key(self, entity: str, natural: str) -> str:
    return deterministic_guid(self._namespace, entity, natural)

  async def _query(self, operation: str, params: tuple | None):
    return await self._provider.query(self._queries[operation], params, self._context.key_guid)

  # -- Database --------------------------------------------------------------

  async def _connect(self) -> None:
    # The newest folder with exports: a version's own packages can only be made after it has run.
    release = max(glob.glob(os.path.join(MIGRATIONS, "v*", "kernel.json.gz")), key=lambda path: _version(os.path.basename(os.path.dirname(path))))
    folder = os.path.dirname(release)
    self._folder = folder
    self._installer = max(glob.glob(os.path.join(folder, "installer_*.sql")))
    operations = []
    # The administrator's operations are core's.
    for name in ("kernel.json.gz", "core.json.gz"):
      with gzip.open(os.path.join(folder, name), "rt", encoding="utf-8") as f:
        operations += [row["data"] for row in json.load(f)["rows"] if row["table"] == "db_operations"]
    self._namespace = uuid.UUID(os.environ["NS_HASH"])
    self._context = kernel_context(self._namespace, "setup")

    providers = discover_classes("server.kernel.database_execution_providers", "_provider")
    workers = discover_classes("server.kernel.database_execution_providers", "_worker")
    match os.getenv("SQL_PROVIDER"):
      case "AZURE_SQL_CONNECTION_STRING":
        self._queries = {operation["pub_op"]: operation["pub_query_mssql"] for operation in operations}
        provider = providers["mssql_transaction_provider"](os.environ["AZURE_SQL_CONNECTION_STRING"])
        self._management = providers["mssql_management_provider"](provider)
        self._worker = workers["mssql_management_worker"](self._management)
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

  async def _apply(self, path: str) -> None:
    # The installer, into a blank database. No other script is run from here.
    with open(path, encoding="utf-8") as f:
      script = f.read()
    batches = await self._worker.run(self._context, script)
    logger.info("Setup: applied %s (%d batches)", os.path.basename(path), batches)
