import asyncio, glob, gzip, hmac, html, json, logging, os, re, secrets, uuid

from fastapi import FastAPI
from fastapi.responses import HTMLResponse, RedirectResponse, Response

from server.core.auth_execution_providers.microsoft_identity_provider import MicrosoftIdentityProvider
from server.helpers import deterministic_guid, discover_classes, unpackaged_key
from server.kernel import BaseModule, DATABASE_VERSION, SecurityContext, kernel_context
from server.kernel.database_execution_module import GraphRows, package_order
from server.kernel.database_execution_providers import BaseDatabaseManagementWorker, BaseDatabaseTransactionProvider, ComposedDatabaseManagementProvider, EngineQueries

logger = logging.getLogger(__name__.split('.')[-1])

# ----------------------------------------------------------------------------
# SetupModule
# ----------------------------------------------------------------------------
# Runs instead of the application while SETUP_ENABLED=1: the lifespan opens
# it, no module is loaded and nothing seals. There may be no database to read,
# so it stands on no other module and takes what it needs from migrations/ in
# the image: the installer, the version scripts, the package files, and the
# query texts in kernel.json.gz and core.json.gz, the packages they come from.
#
# The page is the whole site in setup mode. The database step starts with the
# server; each of the others waits for its button:
#   1. Database       blank: the installer. Older: the version scripts, in order,
#                     then every table rebuilt that differs from its rows (see _conform)
#   2. Packages       every package file that is not sealed (see _install_packages)
#   3. Administrator  none yet: the first sign-in becomes it (see _claim_admin)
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
VERSION_SCRIPT = re.compile(r"v(\d+\.\d+\.\d+)([a-z]?)_\w+\.sql")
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
    for path in self._upgrade_scripts(version):
      await self._apply(path)
    reached = await self._read_version()
    if reached != DATABASE_VERSION:
      raise RuntimeError("the database is at %s after the version scripts, this build needs %s" % (reached, DATABASE_VERSION))
    rebuilt = " Rebuilt the tables that differed from their rows." if await self._conform() else ""
    return ("The database is at %s." % reached if reached == version else "Upgraded the database from %s to %s." % (version, reached)) + rebuilt

  async def _install_packages(self) -> str:
    # Every package file of the release, none named here. The order is worked
    # out at the press, from the dependency rows of the files and of the
    # database, by the kernel's package_order: nothing lists it (Aaron 2026-12-18).
    files: dict[str, dict] = {}
    for path in sorted(glob.glob(os.path.join(self._folder, "*.json.gz"))):
      with gzip.open(path, "rt", encoding="utf-8") as f:
        package = json.load(f)
      files[package["package"]] = package
    manifest = await self._query("db:service:packages:manifest_read_all:1", None) or []
    sealed = {row["pub_name"] for row in manifest if row["pub_is_sealed"]}
    names = {row["key_guid"].upper(): row["pub_name"] for row in manifest} | {self._key(MANIFEST_TABLE, name): name for name in files}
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
    install = [name for name in order if name in files and name not in sealed]
    for name in install:
      for dependency in sorted(names[d] for package, d in needs if package == order[name]):
        if dependency not in sealed and dependency not in install:
          raise RuntimeError("%s needs %s, which is not sealed and has no file" % (name, dependency))
    if not install:
      return "The packages are installed. Nothing written."
    for name in install:
      await self._install_package(files[name])
    rebuilt = " Rebuilt the tables that differed from their rows." if await self._conform() else ""
    return "Installed the packages: %s.%s" % (", ".join("%s %s" % (name, files[name]["version"]) for name in install), rebuilt)

  async def _install_package(self, package: dict) -> None:
    # As the REPL's install: registered unsealed, the rows whose table exists,
    # what is declared and missing, the rest, the seal. One statement a row and
    # no transaction: a failure leaves the package unsealed, and the next press
    # merges it again by key.
    name, rows = package["package"], package["rows"]
    key = self._key(MANIFEST_TABLE, name)
    logger.info("Setup: installing %s %s, %d rows", name, package["version"], len(rows))
    await self._merge(MANIFEST_SCHEMA, MANIFEST_TABLE, {"key_guid": key, "ref_package_guid": key, "pub_name": name,
                                                        "pub_version": package["version"], "pub_last_version": None, "pub_is_sealed": 0})
    physical = await self._tables("db:contracts:db:physical_table_list:1")
    await self._merge_rows([row for row in rows if "%s.%s" % (row["schema"], row["table"]) in physical], key)
    await self._materialize()
    await self._merge_rows([row for row in rows if "%s.%s" % (row["schema"], row["table"]) not in physical], key)
    if await self._provider.execute(self._queries["db:service:packages:manifest_seal:1"], (key,), self._context.key_guid) != 1:
      raise RuntimeError("%s was not sealed" % name)
    logger.info("Setup: %s %s sealed", name, package["version"])

  async def _merge_rows(self, rows: list, package: str) -> None:
    if not rows:
      return
    # The owner is stamped on a row whose table has the column, unless the row names one.
    owned = await self._tables("db:contracts:db:physical_table_list_with_package_column:1")
    for row in rows:
      data = dict(row["data"])
      if "%s.%s" % (row["schema"], row["table"]) in owned:
        data.setdefault("ref_package_guid", package)
      await self._merge(row["schema"], row["table"], data)

  async def _merge(self, schema: str, table: str, data: dict) -> None:
    # The statement is the management provider's; setup holds no query text.
    text = await self._management.generate(self._context, "merge_row", schema=schema, table=table, columns=list(data))
    if await self._provider.execute(text, tuple(data.values()), self._context.key_guid) != 1:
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

  async def _conform(self) -> bool:
    # The rows win (Aaron 2026-12-28): a declared table whose columns the
    # database holds in another order, type, length or nullability is rebuilt
    # from its rows, all of them in one transaction. A version script only
    # writes the rows and fills what is new; the shape is made here. Read
    # again afterwards: a table that still differs fails the step.
    script = await self._rebuild()
    if script is None:
      return False
    logger.info("Setup: rebuilt the tables that differed from their rows (%d batches)", await self._worker.run(self._context, script))
    if await self._rebuild() is not None:
      raise RuntimeError("tables still differ from their rows after the rebuild")
    return True

  async def _rebuild(self) -> str | None:
    # The engine's own report of its tables, by the reads the live reflection uses.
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
    structure = await self._provider.reflect(EngineQueries(**{name: self._queries[op] for name, op in reads.items()}), self._context.key_guid)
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
