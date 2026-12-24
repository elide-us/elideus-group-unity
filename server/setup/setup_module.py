import asyncio, glob, gzip, hmac, json, logging, os, re, secrets, time, uuid
from contextvars import ContextVar
from dataclasses import dataclass, field
from urllib.parse import parse_qsl

from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse, RedirectResponse, Response
from pydantic import BaseModel

from server.core.auth_execution_providers.microsoft_identity_provider import MicrosoftIdentityProvider
from server.core.auth_execution_providers import IdentityClaims
from server.core.gateway_execution_providers import read_body
from server.helpers import deterministic_guid, discover_classes
from server.kernel import BaseModule, DATABASE_VERSION, SecurityContext, kernel_context
from server.kernel.database_execution_module import GraphRows, package_order
from server.kernel.database_execution_providers import BaseDatabaseManagementWorker, BaseDatabaseTransactionProvider, ComposedDatabaseManagementProvider

logger = logging.getLogger(__name__.split('.')[-1])

# Setup replaces the application. With no live RPC, Gateway, or Workflow,
# the release supplies the operations and the management worker runs the
# scripts. Only a verified blank catalogue can start the installer. Only
# its unconsumed flag can authorize the bundled bootstrap before login.
NO_STORE = {"Cache-Control": "no-store", "Referrer-Policy": "no-referrer", "Content-Security-Policy": "frame-ancestors 'none'; base-uri 'none'"}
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


class StepInput(BaseModel):
  step: int
  proof: str


class CodeStateErrorInput(BaseModel):
  code: str | None = None
  state: str | None = None
  error: str | None = None


@dataclass
class _Browser:
  expires: float
  run: str = field(default_factory=lambda: str(uuid.uuid4()).upper())
  actor: str | None = None
  action: tuple[int, str, str] | None = None
  challenge: tuple[int, str, str, str] | None = None
  failed: bool = False


@dataclass
class _Progress:
  run: str
  context: SecurityContext
  actor: str = "anonymous"
  source: str = "unknown"
  package: str = "-"
  operation: str = "inspect"
  last: str = "none"
  merges: int = 0


class SetupModule(BaseModule):
  def __init__(self, app: FastAPI):
    super().__init__(app)
    self._task: asyncio.Task | None = None
    self._provider: BaseDatabaseTransactionProvider | None = None
    self._management: ComposedDatabaseManagementProvider | None = None
    self._worker: BaseDatabaseManagementWorker | None = None
    self._namespace: uuid.UUID | None = None
    self._folder: str | None = None
    self._installer: str | None = None
    self._queries: dict[str, str] = {}
    self._files: dict[str, dict] = {}
    self._identity: MicrosoftIdentityProvider | None = None
    self._browsers: dict[str, _Browser] = {}
    # Background work inherits only the initiating request's context.
    self._progress: ContextVar[_Progress] = ContextVar("setup_progress")

  async def startup(self):
    self.raise_ready()

  async def on_seal(self):
    pass

  async def on_unseal(self):
    pass

  async def shutdown(self):
    pass

  async def open(self) -> None:
    self.app.router.routes.clear()
    self.app.add_api_route("/", self.read_page, methods=["GET"], name="setup_page")
    self.app.add_api_route("/", self.run_step, methods=["POST"], name="setup_step")
    self.app.add_api_route("/oauth/callback/microsoft", self.complete_sign_in, methods=["GET"], name="setup_sign_in")
    try:
      await self._connect()
    except Exception as error:
      logger.error("Setup startup refused runner=Service target=%s error=%s inspect=connection_and_release",
                   DATABASE_VERSION, type(error).__name__)
      return
    self._begin(None)
    try:
      state, version = await self._inspect()
      self._event("startup", installation=state)
      if state == "blank":
        self._task = asyncio.create_task(self._run(None, 0, state, version))
    except Exception as error:
      # Never start an installer in response to a missing or failed read.
      self._event("failed", error=type(error).__name__, inspect="installation_state", outcome="no_writes")

  async def close(self) -> None:
    if self._task is not None:
      await self._task
    self._browsers.clear()
    if self._identity is not None:
      await self._identity.disconnect()
    if self._provider is not None:
      await self._provider.disconnect()

  def _begin(self, browser: _Browser | None) -> None:
    service = kernel_context(self._namespace, "setup")
    context = service.model_copy(update={
      "key_guid": str(uuid.uuid4()).upper(),
      "ref_channel_enum_guid": self._key("primitives_enums", "security_channel.SETUP"),
    })
    # Attribution survives a refused action. The actor is assigned to the
    # execution context only after the current authorization check passes.
    actor = browser.actor if browser and browser.actor else "anonymous"
    self._progress.set(_Progress(browser.run if browser else context.key_guid, context, actor))

  @property
  def _context(self) -> SecurityContext:
    return self._progress.get().context

  def _event(self, event: str, **details) -> None:
    progress = self._progress.get()
    logger.log(logging.WARNING if event in ("denied", "failed") else logging.INFO,
               "Setup run=%s attempt=%s actor=%s runner=Service principal=%s channel=SETUP source=%s target=%s "
               "package=%s operation=%s event=%s last_commit=%s merges=%d %s",
               progress.run, progress.context.key_guid, progress.actor, progress.context.ref_principal_guid,
               progress.source, DATABASE_VERSION, progress.package, progress.operation, event, progress.last,
               progress.merges, " ".join("%s=%s" % item for item in details.items()))

  def _browser(self, request: Request) -> tuple[str, _Browser | None]:
    cookies = [v.strip() for h in request.headers.getlist("cookie") for piece in h.split(";")
               for k, sep, v in [piece.partition("=")] if sep and k.strip() == "__Host-unity-setup"]
    key = cookies[0] if len(cookies) == 1 else ""
    browser = self._browsers.get(key)
    if browser and browser.expires <= time.monotonic():
      self._browsers.pop(key, None)
      browser = None
    self._begin(browser)
    return key, browser

  def _issue(self, response: Response, browser: _Browser) -> None:
    # Bound outstanding sign-ins even on a public bootstrap page.
    while len(self._browsers) >= 1024:
      del self._browsers[next(iter(self._browsers))]
    key = secrets.token_urlsafe(32)
    self._browsers[key] = browser
    response.set_cookie("__Host-unity-setup", key, max_age=max(1, int(browser.expires - time.monotonic())),
                        secure=True, httponly=True, samesite="lax", path="/")

  def _deny(self, reason: str, error: Exception | None = None) -> Response:
    self._event("denied", reason=reason, error=type(error).__name__ if error else "-")
    return Response(status_code=503 if error else 403, headers=NO_STORE)

  async def _configuration(self) -> dict:
    rows = await self._query("db:service:system:configuration_read_all:1", None)
    if not isinstance(rows, list) or not rows:
      raise ValueError("unreadable configuration")
    result = {r["pub_key"]: r["pub_value"] for r in rows}
    if len(result) != len(rows):
      raise ValueError("ambiguous configuration")
    return result

  async def _inspect(self) -> tuple[str, str]:
    # An empty JSON response is inconclusive. Only the release's count probe
    # can attest to zero visible tables with database-wide metadata access.
    p = self._progress.get()
    p.operation = "catalogue"
    if "db:contracts:db:physical_table_count:1" in self._queries:
      count = await self._query("db:contracts:db:physical_table_count:1", None)
      if not isinstance(count, dict) or type(count.get("pub_table_count")) is not int or count["pub_table_count"] < 0:
        raise ValueError("unreadable catalogue")
      if count["pub_table_count"] == 0:
        self._require_release()
        p.source = "blank"
        return "blank", "blank"
    elif not await self._tables("db:contracts:db:physical_table_list:1"):
      # The first test check-in may carry only the previous exports.
      raise ValueError("no blank installation proof")
    p.operation = "configuration"
    config = await self._configuration()
    version = config["database_version"]
    if not re.fullmatch(r"\d+\.\d+\.\d+", version) or _version(version) > _version(DATABASE_VERSION):
      raise ValueError("incompatible version")
    p.source = version
    markers = [k for k in config if k.strip().upper() == "TEMP_INIT_FLAG"]
    if not markers:
      return "initialized", version
    self._require_release()
    if markers != ["TEMP_INIT_FLAG"] or config["TEMP_INIT_FLAG"] != "1" or version != DATABASE_VERSION:
      raise ValueError("invalid installation flag")
    p.operation = "bootstrap_state"
    state = await self._query("db:service:system:initialization_read:1", None)
    if not isinstance(state, list) or len(state) != 2:
      raise ValueError("incomplete installation state")
    flags = {r["pub_key"]: r for r in state}
    flag = flags["TEMP_INIT_FLAG"]
    version_row = flags["database_version"]
    if (flag["key_guid"].upper() != self._key("service_system_configuration", "TEMP_INIT_FLAG")
        or flag["ref_package_guid"] is not None or flag["pub_value"] != "1" or flag["pub_can_initialize"] is not True
        or version_row["key_guid"].upper() != self._key("service_system_configuration", "database_version")
        or version_row["ref_package_guid"].upper() != self._key(MANIFEST_TABLE, "kernel")
        or version_row["pub_value"] != version):
      raise ValueError("inconsistent installation state")
    manifest = await self._manifest()
    if len(manifest) != len(self._files) or any(self._files[r["pub_name"]]["version"] != r["pub_version"] for r in manifest):
      raise ValueError("release mismatch")
    return "pending", version

  def _require_release(self) -> None:
    if (os.path.basename(self._folder) != "v" + DATABASE_VERSION or self._installer is None
        or not {"core", "kernel", "setup"} <= self._files.keys()
        or any(self._files[name]["version"] != DATABASE_VERSION for name in ("kernel", "core", "setup"))
        or not all(self._queries.get(op) for op in ("db:system:accounts:administrator_claim:1",
                                                   "db:contracts:db:physical_table_count:1",
                                                   "db:service:system:initialization_read:1"))):
      raise ValueError("release artifacts required")

  async def _manifest(self) -> list:
    manifest = await self._query("db:service:packages:manifest_read_all:1", None)
    if not isinstance(manifest, list) or not manifest or len({r["pub_name"] for r in manifest}) != len(manifest):
      raise ValueError("unreadable manifest")
    for row in manifest:
      if (row["key_guid"].upper() != self._key(MANIFEST_TABLE, row["pub_name"]) or type(row["pub_is_sealed"]) is not bool
          or not re.fullmatch(r"\d+\.\d+\.\d+", row["pub_version"])):
        raise ValueError("invalid manifest")
    return manifest

  async def _account(self, user: str, kind: str) -> bool:
    row = await self._query("db:system:accounts:user_read:1", (user,))
    return (isinstance(row, dict) and row["key_guid"].upper() == user and row["pub_is_enabled"] is True
            and row["ref_kind_enum_guid"].upper() == self._key("primitives_enums", "account_kind." + kind))

  async def _authorize(self, actor: str | None) -> bool:
    if not actor:
      return False
    p = self._progress.get()
    p.operation = "service_admin"
    p.actor = actor
    if not await self._account(actor, "INTERACTIVE") or not await self._account(self._context.ref_principal_guid, "SERVICE"):
      return False
    roles = await self._query("db:service:security:role_read_all:1", None)
    memberships = await self._query("db:service:security:role_group_read_all:1", None)
    active = await self._query("db:system:accounts:role_read_active:1", (actor,))
    if not roles or not isinstance(memberships, list) or not active:
      return False
    catalogue = {r["pub_name"]: r["key_guid"].upper() for r in roles}
    service_admin = catalogue.get("ROLE_SERVICE_ADMIN")
    if len(catalogue) != len(roles) or service_admin != self._key("service_security_roles", "ROLE_SERVICE_ADMIN"):
      return False
    groups = {}
    for row in memberships:
      groups.setdefault(row["ref_group_guid"].upper(), set()).add(row["ref_member_guid"].upper())
    effective = {r["ref_role_guid"].upper() for r in active}
    if not effective.union(groups, *groups.values()) <= set(catalogue.values()):
      return False
    pending = list(effective)
    while pending:
      for member in groups.get(pending.pop(), ()):
        if member not in effective:
          effective.add(member)
          pending.append(member)
    if service_admin not in effective:
      return False
    p.context = p.context.model_copy(update={"ref_actor_guid": actor})
    return True

  async def _step(self, browser: _Browser, state: str, version: str) -> int:
    if state == "blank":
      return 0
    if state == "initialized":
      if not await self._authorize(browser.actor):
        if browser.actor:
          self._event("denied", reason="service_admin_required")
        browser.actor = None
        return -1
      if version != DATABASE_VERSION:
        return 0
    manifest = await self._manifest()
    sealed = {r["pub_name"] for r in manifest if r["pub_is_sealed"]}
    if any(not r["pub_is_sealed"] and r["pub_name"] not in self._files for r in manifest):
      raise ValueError("missing unsealed package")
    if self._files["kernel"]["version"] == DATABASE_VERSION and any(
        r["pub_name"] in self._files and self._files[r["pub_name"]]["version"] != r["pub_version"]
        for r in manifest if r["pub_is_sealed"]):
      raise ValueError("sealed package version mismatch")
    if self._files.keys() - sealed:
      self._require_release()
      return 1
    return 2 if state == "pending" else 3

  def _busy(self) -> bool:
    return self._task is not None and not self._task.done()

  async def read_page(self, http_request: Request) -> Response:
    if self._provider is None:
      return Response(status_code=503, headers=NO_STORE)
    _, browser = self._browser(http_request)
    fresh = browser is None
    try:
      state, version = await self._inspect()
      if fresh:
        # A blank installer has no configuration yet. It grants no login.
        seconds = 60 if state == "blank" else int((await self._configuration()).get("oauth_sign_in_seconds", 60))
        if seconds <= 0:
          raise ValueError("invalid lifetime")
        browser = _Browser(time.monotonic() + seconds, self._progress.get().run)
      step = await self._step(browser, state, version)
      running = step != -1 and self._busy()
      lines = []
      labels = {-1: "Sign in with Microsoft", 0: "Prepare the database", 1: "Install the packages", 2: "Sign in with Microsoft"}
      if step == -1:
        self._event("login_required")
      elif state == "initialized":
        self._event("authorized", action="status")
      if browser.failed and step != -1:
        lines.append("<p>A step failed. Check the service log before continuing.</p>")
      if running:
        lines.append("<p>Setup is running.</p>")
      elif step == 3:
        if not browser.failed:
          lines.append("<p>The server is updated. Set SETUP_ENABLED to 0 and restart.</p>")
      else:
        if step == 2:
          lines.append("<p>The first sign-in initializes the administrator.</p>")
        proof = secrets.token_urlsafe(32)
        browser.action = (step, version, proof)
        lines.append('<form method="post" action="/"><input type="hidden" name="step" value="%d"><input type="hidden" name="proof" value="%s">'
                     '<button>%s</button></form>' % (step, proof, labels[step]))
        if step in (-1, 2):
          lines += ["<p><button disabled>%s: coming soon</button></p>" % name for name in COMING_SOON]
      response = HTMLResponse(DOCUMENT % ('<meta http-equiv="refresh" content="2">' if running else "", "\n".join(lines)), headers=NO_STORE)
      if fresh:
        self._issue(response, browser)
      return response
    except Exception as error:
      return self._deny("status_unavailable", error)

  async def run_step(self, http_request: Request) -> Response:
    if self._provider is None:
      return Response(status_code=503, headers=NO_STORE)
    key, browser = self._browser(http_request)
    if not browser or not browser.action:
      return self._deny("missing_action")
    try:
      body = await read_body(http_request, 128)
      if (not body or http_request.query_params
          or http_request.headers.get("content-type", "").split(";")[0] != "application/x-www-form-urlencoded"):
        return self._deny("invalid_form")
      try:
        fields = parse_qsl(body.decode("ascii"), keep_blank_values=True, strict_parsing=True, max_num_fields=2)
        action = StepInput.model_validate(dict(fields))
      except ValueError:
        return self._deny("invalid_form")
      step = action.step
      expected = browser.action
      if not expected or expected[0] != step or not hmac.compare_digest(action.proof.encode(), expected[2].encode()):
        return self._deny("invalid_action")
      browser.action = None
      state, version = await self._inspect()
      if (version != expected[1] or step != await self._step(browser, state, version)
          or self._browsers.get(key) is not browser or browser.expires <= time.monotonic()):
        return self._deny("stale_action")
      if step in (-1, 2):
        await self._connect_identity()
        challenge, nonce = secrets.token_urlsafe(32), secrets.token_urlsafe(32)
        browser.challenge = (step, version, challenge, nonce)
        self._event("sign_in_started", step=step)
        return RedirectResponse(self._identity.sign_in_address(challenge, nonce), status_code=303, headers=NO_STORE)
      if step not in (0, 1) or self._busy():
        return self._deny("step_unavailable")
      self._task = asyncio.create_task(self._run(browser, step, state, version))
      return RedirectResponse("/", status_code=303, headers=NO_STORE)
    except Exception as error:
      return self._deny("action_unavailable", error)

  async def _connect_identity(self) -> None:
    if self._identity is None:
      provider = MicrosoftIdentityProvider(os.environ["ENTRA_CLIENT_ID"], os.environ["ENTRA_AUTH_SECRET"], os.environ["ENTRA_AUTH_REDIRECT"])
      await provider.connect()
      self._identity = provider

  async def complete_sign_in(self, http_request: Request) -> Response:
    if self._provider is None:
      return Response(status_code=503, headers=NO_STORE)
    key, browser = self._browser(http_request)
    pending = browser.challenge if browser else None
    callback = CodeStateErrorInput.model_validate(dict(http_request.query_params))
    if (not pending or not hmac.compare_digest((callback.state or "").encode(), pending[2].encode())
        or any(len(http_request.query_params.getlist(name)) > 1 for name in ("code", "state", "error"))):
      return self._deny("invalid_callback")
    browser.challenge = browser.action = None
    progress = self._progress.get()
    progress.operation = "sign_in"
    if callback.error is not None or not callback.code:
      return self._deny("sign_in_rejected")
    try:
      token = await self._identity.exchange(callback.code)
      if not token:
        return self._deny("invalid_code")
      kid = self._identity.key_id(token)
      claims = await self._identity.verify(token, next((k for k in await self._identity.fetch_keys() if k.kid == kid), None))
      if not hmac.compare_digest((claims.nonce or "").encode(), pending[3].encode()):
        return self._deny("invalid_nonce")
    except Exception as failure:
      self._event("denied", reason="identity_verification", error=type(failure).__name__)
      return Response(status_code=403, headers=NO_STORE)
    try:
      mode, version = await self._inspect()
      if (version != pending[1] or pending[0] != await self._step(browser, mode, version)
          or browser.expires <= time.monotonic() or self._browsers.get(key) is not browser):
        return self._deny("stale_callback")
      provider = self._key("primitives_enums", "identity_provider.%s" % claims.provider)
      link = await self._query("db:system:accounts:identity_read_by_subject:1", (provider, claims.subject))
      if not isinstance(link, dict) or "ref_user_guid" not in link:
        return self._deny("identity_unreadable")
      user = link["ref_user_guid"]
      if mode == "pending" and pending[0] == 2 and user is None:
        if self._busy() or not await self._account(self._context.ref_principal_guid, "SERVICE"):
          return self._deny("claim_unavailable")
        user = await self._claim_admin(claims, provider, key, browser)
      elif mode != "initialized" or pending[0] != -1 or not user:
        return self._deny("identity_ineligible")
      actor = str(uuid.UUID(user)).upper()
      if not await self._authorize(actor):
        return self._deny("service_admin_required")
      # Rotate the cookie on elevation. Nothing about the global step or
      # another browser's login grants access to this browser.
      seconds = int((await self._configuration())["oauth_sign_in_seconds"])
      if seconds <= 0 or browser.expires <= time.monotonic() or self._browsers.pop(key, None) is not browser:
        return self._deny("expired_sign_in")
      response = RedirectResponse("/", status_code=303, headers=NO_STORE)
      self._issue(response, _Browser(time.monotonic() + seconds, browser.run, actor, failed=browser.failed))
      self._event("authorized", action="sign_in")
      return response
    except Exception as failure:
      return self._deny("sign_in_unavailable", failure)

  async def _run(self, browser: _Browser | None, step: int, state: str, version: str) -> None:
    p = self._progress.get()
    try:
      # Check again at execution, after the task has been scheduled.
      if (state, version) != await self._inspect():
        self._event("denied", reason="installation_changed")
        return
      if state == "initialized":
        if browser is None or browser.expires <= time.monotonic() or not await self._authorize(browser.actor):
          self._event("denied", reason="service_admin_required")
          return
      else:
        p.actor = "bootstrap"
      self._event("authorized", step=step)
      if step == 0 and state in ("initialized", "blank"):
        await self._prepare_database(version)
      elif step == 1 and state in ("initialized", "pending") and version == DATABASE_VERSION:
        await self._install_packages()
      else:
        self._event("denied", reason="invalid_step")
        return
      self._event("complete", step=step)
      if browser:
        browser.failed = False
    except BaseException as error:
      if browser:
        browser.failed = True
      self._event("failed", step=step, error=type(error).__name__, outcome="partial_or_unknown", inspect="version_manifest_and_last_commit")
      if not isinstance(error, Exception):
        raise

  async def _prepare_database(self, version: str) -> None:
    if version == "blank":
      await self._apply(self._installer)
    else:
      for path in self._upgrade_scripts(version):
        await self._apply(path)
    if await self._read_version() != DATABASE_VERSION:
      raise RuntimeError("database version did not advance")

  async def _install_packages(self) -> None:
    files = self._files
    manifest = await self._manifest()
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
    for name in install:
      await self._install_package(files[name])

  async def _install_package(self, package: dict) -> None:
    # As the REPL's install: registered unsealed, the rows whose table exists,
    # what is declared and missing, the rest, the seal. One statement a row and
    # no transaction: a failure leaves the package unsealed, and the next press
    # merges it again by key.
    name, rows = package["package"], package["rows"]
    key = self._key(MANIFEST_TABLE, name)
    progress = self._progress.get()
    progress.package = name + "/" + package["version"]
    progress.operation = "register"
    progress.merges = 0
    self._event("start", row_count=len(rows))
    await self._merge(MANIFEST_SCHEMA, MANIFEST_TABLE, {"key_guid": key, "ref_package_guid": key, "pub_name": name,
                                                        "pub_version": package["version"], "pub_last_version": None, "pub_is_sealed": 0})
    physical = await self._tables("db:contracts:db:physical_table_list:1")
    await self._merge_rows([row for row in rows if "%s.%s" % (row["schema"], row["table"]) in physical], key)
    await self._materialize()
    await self._merge_rows([row for row in rows if "%s.%s" % (row["schema"], row["table"]) not in physical], key)
    progress.operation = "seal"
    self._event("start")
    if await self._provider.execute(self._queries["db:service:packages:manifest_seal:1"], (key,), self._context.key_guid) != 1:
      raise RuntimeError("%s was not sealed" % name)
    progress.last = progress.package + ".seal"
    self._event("committed")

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
    progress = self._progress.get()
    progress.operation = "merge.%s.%s" % (schema, table)
    text = await self._management.generate(self._context, "merge_row", schema=schema, table=table, columns=list(data))
    if await self._provider.execute(text, tuple(data.values()), self._context.key_guid) != 1:
      raise RuntimeError("merge not confirmed")
    progress.merges += 1
    progress.last = "%s.%s.%d" % (progress.package, progress.operation, progress.merges)
    if progress.merges == 1 or progress.merges % 100 == 0:
      self._event("committed")

  async def _materialize(self) -> None:
    # Create only: the tables and procedures the rows declare and the database
    # lacks. The rows are read here, the text is the management provider's, the
    # run the worker's: no workflow engine runs in setup mode.
    self._progress.get().operation = "create_missing"
    self._event("start")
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
      await self._script("create_missing", script)

  async def _tables(self, operation: str) -> set[str]:
    return {"%s.%s" % (row["ss_name"], row["st_name"]) for row in await self._query(operation, None) or []}

  async def _claim_admin(self, claims: IdentityClaims, provider: str, key: str, browser: _Browser) -> str:
    entitlements = await self._entitlements()
    if browser.expires <= time.monotonic() or self._browsers.get(key) is not browser:
      raise ValueError("expired initial sign-in")
    user, granted = str(uuid.uuid4()).upper(), self._key("system_security_contexts", "setup")
    p = self._progress.get()
    p.operation = "administrator_claim"
    p.actor = "bootstrap"
    self._event("start")
    params = (
      self._key("system_accounts_identities", "%s.%s" % (claims.provider, claims.subject)), user,
      self._key("primitives_enums", "account_kind.INTERACTIVE"), claims.email, claims.display, provider, claims.subject, claims.tenant,
      self._key("system_accounts_roles", "%s.%s" % (user, ADMINISTRATOR_ROLE)), self._key("service_security_roles", ADMINISTRATOR_ROLE),
      self._key("system_accounts_entitlements", "%s.%s" % (user, entitlements[0]["pub_name"])), entitlements[0]["key_guid"], granted,
    )
    try:
      created = await self._query("db:system:accounts:administrator_claim:1", params)
      if not isinstance(created, dict) or str(created.get("key_guid")).upper() != user:
        raise RuntimeError("claim result unavailable")
    except BaseException as error:
      self._event("failed", outcome="unknown", error=type(error).__name__, inspect="marker_account_and_grants")
      raise
    p.actor = user
    p.context = p.context.model_copy(update={"ref_actor_guid": user})
    p.last = "administrator_and_first_grant"
    self._event("committed", grant=1, total=len(entitlements))
    # The remaining grants are independent commits. A failed one is for
    # operator inspection, never grounds to reopen the initial claim.
    for ordinal, entitlement in enumerate(entitlements[1:], 2):
      name = entitlement["pub_name"]
      p.operation = "entitlement_grant"
      self._event("start", grant=ordinal, total=len(entitlements))
      try:
        affected = await self._provider.execute(self._queries["db:system:accounts:entitlement_grant:1"], (
          self._key("system_accounts_entitlements", "%s.%s" % (user, name)), None, user, entitlement["key_guid"], granted,
        ), self._context.key_guid)
        if affected != 1:
          raise RuntimeError("grant not confirmed")
      except BaseException as failure:
        browser.failed = True
        self._event("failed", grant=ordinal, outcome="partial", error=type(failure).__name__, inspect="account_grants")
        if not isinstance(failure, Exception):
          raise
        continue
      p.last = "grant.%d" % ordinal
      self._event("committed", grant=ordinal, total=len(entitlements))
    return user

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
    self._namespace = uuid.UUID(os.environ["NS_HASH"])
    release = max((path for path in glob.glob(os.path.join(MIGRATIONS, "v*", "kernel.json.gz"))
                   if _version(os.path.basename(os.path.dirname(path))) <= _version(DATABASE_VERSION)),
                  key=lambda path: _version(os.path.basename(os.path.dirname(path))))
    self._folder = os.path.dirname(release)
    self._installer = max(glob.glob(os.path.join(self._folder, "installer_*.sql")), default=None)
    for path in sorted(glob.glob(os.path.join(self._folder, "*.json.gz"))):
      with gzip.open(path, "rt", encoding="utf-8") as f:
        package = json.load(f)
      name = package["package"]
      if (not re.fullmatch(r"[a-z][a-z0-9_]*", name) or os.path.basename(path) != name + ".json.gz"
          or not re.fullmatch(r"\d+\.\d+\.\d+", package["version"])):
        raise ValueError("invalid release package")
      for row in package["rows"]:
        if row["table"].casefold() == "service_system_configuration":
          data = {k.casefold(): v for k, v in row["data"].items()}
          if (str(data.get("pub_key")).strip().upper() == "TEMP_INIT_FLAG"
              or str(uuid.UUID(data["key_guid"])).upper() == self._key("service_system_configuration", "TEMP_INIT_FLAG")):
            raise ValueError("a package cannot set installation state")
      self._files[name] = package
    operations = [row["data"] for name in ("kernel", "core") for row in self._files[name]["rows"] if row["table"] == "db_operations"]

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

  async def _read_version(self) -> str:
    row = await self._query("db:service:system:configuration_read_version:1", None)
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
    await self._script(os.path.basename(path), script)

  async def _script(self, name: str, script: str) -> None:
    p = self._progress.get()
    p.operation = name
    self._event("start")
    batches = await self._worker.run(self._context, script)
    p.last = name if name != "create_missing" else p.package + ".create_missing"
    self._event("committed", batches=batches)
