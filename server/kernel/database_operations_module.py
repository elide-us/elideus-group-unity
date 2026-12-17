import json, logging, re, uuid

from dataclasses import dataclass
from typing import Any
from fastapi import FastAPI

from . import AccessDenied, BaseModule, SecurityContext, kernel_context
from .database_execution_module import DatabaseExecutionModule, GraphFinding, GraphNode, GraphRows, GraphStructure, PackageFile, PackageReport, PackageRow
from .database_execution_providers import EngineQueries
from .environment_variables_module import EnvironmentVariablesModule
from server.helpers import deterministic_guid

logger = logging.getLogger(__name__.split('.')[-1])

# One named-operation request. All three fields are required, in this order;
# there is no default. params is bound positionally in the operation's input
# model order; context is the unit of work the statement runs under.
@dataclass
class DBRequest:
  op: str
  params: dict[str, Any]
  context: SecurityContext

# pub_subject is NVARCHAR(256).
SUBJECT_LENGTH = 256


def _subject(value: object) -> str:
  # The column's limit counts UTF-16 units, not code points, and a lone
  # surrogate cannot be bound. The subject is cut to fit and made bindable,
  # so no caller-supplied text can make a denial write fail.
  return str(value).encode("utf-16-le", "replace")[:SUBJECT_LENGTH * 2].decode("utf-16-le", "ignore")

# ----------------------------------------------------------------------------
# DatabaseOperationsModule
# ----------------------------------------------------------------------------
# Named-operation dispatch over the execution layer.
#
# Callers submit a `DBRequest(op, params, context)` — `op` is the operation's
# name, db:<domain>:<subdomain>:<function>:<version>; `params` is a dict whose
# values are bound positionally to the resolved SQL; `context` is the
# SecurityContext the statement runs under. The module looks the
# op name up in an in-memory cache and dispatches the cached SQL through
# `DatabaseExecutionModule`. On cache miss the row is lazy-loaded from the
# registry of database operations (etg.db_operations) by its name,
# pub_op. That registry is the database's own: it shares no table with the
# RPC registry and carries no role or entitlement.
#
# The SQL text itself is chosen per active provider — the startup match on
# SQL_PROVIDER fixes `_query_column` to one of `pub_query_mssql`,
# `pub_query_postgres`, or `pub_query_mysql`. Callers never see which
# variant ran.
#
# -- Contract ----------------------------------------------------------------
#   query(DBRequest)   -> parsed JSON (dict | list) | None
#   execute(DBRequest) -> rowcount (int) | None
#   flush()            -> clears entire registry cache
#   read_structure(context) -> GraphStructure
#   read_node(context, name) -> GraphNode | None
#   check_package(context, package, files, rows) -> PackageReport
#
# The last three are RPC functions (urn:service:contracts:*:1), what an agent
# reads before it writes a package and checks the package against. They read
# and answer; nothing is written and no source is run. Their reads are named
# operations like any other, so each engine has its own text for them; the
# work is the executor's.
#
# -- The operations gate -----------------------------------------------------
# A request whose context is not a SecurityContext is refused before the op
# is resolved: a denial row (ACCESS, NO_CONTEXT, subject the op) is written
# FIRST through db:system:security:denial_create:1 under the kernel context, then
# AccessDenied is raised. If the denial write fails it is logged and the
# refusal still raises. The same writer is handed to the executor at startup
# (on_refuse), so the execution gate records its refusals without reaching
# up to this module. The registry bootstrap and the lazy lookup below are
# the only inline SQL left in the kernel; both run under the kernel context
# (kernel_context(NS_HASH, hostname), derived here, never passed in).
#
# A return of `None` from `query`/`execute` means the op name did not
# resolve — either unknown, or its row has no SQL for the active provider.
# Successful execution of a query that returns no rows yields whatever the
# provider returns for empty `FOR JSON PATH` (typically `None`); callers
# cannot distinguish "no rows" from "unknown op" on `query`. On `execute`,
# the distinction is `None` (unknown op) vs `0` (op ran, no rows affected).
#
# -- Dependencies ------------------------------------------------------------
#   EnvironmentVariablesModule — SQL_PROVIDER selects the query column;
#     NS_HASH and the hostname derive the kernel context.
#   DatabaseExecutionModule — all SQL goes through its contract.
#
# -- Typical Access Pattern --------------------------------------------------
# Every module that reads or writes the database calls this module, the
# bootstrap-phase modules (configuration, enums, host) included.
#
#   ```mermaid
#   sequenceDiagram
#     participant Caller
#     participant Ops as DatabaseOperationsModule
#     participant Cache as registry cache
#     participant Exec as DatabaseExecutionModule
#
#     Caller->>Ops: query(DBRequest("db:service:security:role_read_all:1", {}, context))
#     Ops->>Ops: gate: context is a SecurityContext
#     Ops->>Cache: lookup by name
#     alt cache hit
#       Cache-->>Ops: {query: "..."}
#     else cache miss
#       Ops->>Exec: query(lookup_sql, name, kernel context)
#       Exec-->>Ops: {query: "..."}
#       Ops->>Cache: store
#     end
#     Ops->>Exec: query(resolved_sql, params, context)
#     Exec-->>Ops: parsed JSON
#     Ops-->>Caller: parsed JSON
#   ```
#
# ----------------------------------------------------------------------------

class DatabaseOperationsModule(BaseModule):
  def __init__(self, app: FastAPI):
    super().__init__(app)
    self._registry: dict[str, str] = {}
    self._db: DatabaseExecutionModule | None = None
    self._query_column: str | None = None
    self._namespace: uuid.UUID | None = None
    self._kernel: SecurityContext | None = None

  async def startup(self):
    self._db = self.get_module(DatabaseExecutionModule)
    await self._db.await_ready()

    env = self.get_module(EnvironmentVariablesModule)
    await env.await_ready()
    self._namespace = uuid.UUID(env.get("NS_HASH"))
    self._kernel = kernel_context(self._namespace, env.get_hostname())
    self._db.on_refuse = self._write_denial

    match env.get("SQL_PROVIDER"):
      case "AZURE_SQL_CONNECTION_STRING":
        self._query_column = "pub_query_mssql"
      case "POSTGRESQL_CONNECTION_STRING":
        self._query_column = "pub_query_postgres"
      case "MYSQL_CONNECTION_STRING":
        self._query_column = "pub_query_mysql"
      case _:
        logger.error("Unknown provider")
        return

    bootstrap_sql = f"""
      SELECT
        [do].[pub_op],
        [do].[{self._query_column}]
      FROM [etg].[db_operations] AS [do]
      WHERE [do].[pub_bootstrap_element] = 1
        AND [do].[{self._query_column}] IS NOT NULL
      FOR JSON PATH;
    """
    raw = await self._db.query(bootstrap_sql, None, self._kernel)
    if raw is None:
      logger.info("No operations found (empty or unseeded)")
      self.raise_ready()
      return

    ops = raw if isinstance(raw, list) else [raw]
    for entry in ops:
      self._registry[entry["pub_op"]] = entry[self._query_column]

    logger.info("Loaded %d operations", len(self._registry))
    self.raise_ready()

  async def on_seal(self):
    pass

  async def on_unseal(self):
    pass

  async def shutdown(self):
    self._registry.clear()

  async def _load_op(self, op: str) -> str | None:
    # The operation's own name seeks its row; a name with no row is unknown.
    sql = f"""
      SELECT
        [do].[{self._query_column}]
      FROM [etg].[db_operations] AS [do]
      WHERE [do].[pub_op] = ?
        AND [do].[{self._query_column}] IS NOT NULL
      FOR JSON PATH, WITHOUT_ARRAY_WRAPPER;
    """
    raw = await self._db.query(sql, (op,), self._kernel)
    if raw is None:
      logger.error("Unable to load op '%s'", op)
      return None
    self._registry[op] = raw[self._query_column]
    return self._registry[op]

  def _flush(self, op: str):
    removed = self._registry.pop(op, None)
    if removed:
      logger.info("Flushed op '%s'", op)

  async def query(self, request: DBRequest) -> Any:
    if not isinstance(request.context, SecurityContext):
      await self._refuse(request.op)
    sql = await self._resolve(request.op)
    if sql is None:
      return None
    params = tuple(request.params.values()) if request.params else ()
    return await self._db.query(sql, params, request.context)

  async def execute(self, request: DBRequest) -> int | None:
    if not isinstance(request.context, SecurityContext):
      await self._refuse(request.op)
    sql = await self._resolve(request.op)
    if sql is None:
      return None
    params = tuple(request.params.values()) if request.params else ()
    return await self._db.execute(sql, params, request.context)

  async def _resolve(self, op: str) -> str | None:
    sql = self._registry.get(op)
    if sql is None:
      sql = await self._load_op(op)
      if sql is None:
        logger.error("Unknown op '%s'", op)
    return sql

  async def _refuse(self, op: Any) -> None:
    # Deny path: the denial row first, then the raise. A failed write is
    # logged; the refusal raises regardless.
    subject = _subject(op)
    try:
      await self._write_denial(subject)
    except Exception as e:
      logger.error("Denial write failed (ACCESS NO_CONTEXT %s): %s", subject, e)
    raise AccessDenied("ACCESS", "NO_CONTEXT", subject)

  async def _write_denial(self, subject: str) -> None:
    # Straight to the execution layer under the kernel context: never back
    # through the gate, so a refusal cannot recurse.
    if self._kernel is None or self._namespace is None:
      raise RuntimeError("no kernel context: the module has not started")
    sql = await self._resolve("db:system:security:denial_create:1")
    if sql is None:
      raise RuntimeError("db:system:security:denial_create:1 is not resolvable")
    # Parameter order is the operation's input model order.
    params = (
      str(uuid.uuid4()).upper(),
      None,
      self._kernel.key_guid,
      deterministic_guid(self._namespace, "primitives_enums", "security_layer.ACCESS"),
      deterministic_guid(self._namespace, "primitives_enums", "denial_reason.NO_CONTEXT"),
      self._kernel.ref_host_guid,
      subject,
    )
    affected = await self._db.execute(sql, params, self._kernel)
    if affected != 1:
      raise RuntimeError("%s affected %s rows, expected 1" % ("db:system:security:denial_create:1", affected))

  async def read_structure(self, context: SecurityContext) -> GraphStructure:
    return self._db.structure(await self._graph(context))

  async def read_node(self, context: SecurityContext, name: str) -> GraphNode | None:
    node = self._db.node(await self._graph(context), name)
    if node is not None and node.kind == "table":
      engine = await self._db.reflect(await self._engine_queries(), context)
      node.engine = next((table for table in engine.tables if table.name == name), None)
    return node

  async def check_package(self, context: SecurityContext, package: str, files: list[PackageFile], rows: list[PackageRow]) -> PackageReport:
    # RPC hands records over as it received them, checked field by field.
    given = [PackageFile.model_validate(f) for f in files]
    declared = [PackageRow.model_validate(r) for r in rows]
    # Refused before a graph is read or a line parsed.
    settings = {row["pub_key"]: row.get("pub_value") for row in await self.query(DBRequest("db:service:system:configuration_read_all:1", {}, context)) or []}
    limit = int(settings["package_check_max_characters"])
    size = sum(len(f.source) for f in given) + sum(len(json.dumps(r.data)) for r in declared)
    refused = []
    if not re.fullmatch(r"[a-z][a-z0-9_]*", package):
      refused.append(GraphFinding(rule="name", place=package[:64], text="a package name is lower case letters, digits and underscores: it is a folder of server/"))
    if size > limit:
      refused.append(GraphFinding(rule="size", place=package[:64], text="%d characters submitted, the limit is %d (package_check_max_characters): send only what is new or changed" % (size, limit)))
    if refused:
      return PackageReport(package=package[:64], is_compliant=False, findings=refused, unchecked=[], components=[], existing=[])
    return await self._db.check(await self._graph(context), package, given, declared)

  async def _graph(self, context: SecurityContext) -> GraphRows:
    operations = {
      "packages": "db:service:packages:manifest_read_all:1",
      "package_dependencies": "db:service:packages:dependency_read_all:1",
      "components": "db:contracts:components:component_read_all:1",
      "component_dependencies": "db:contracts:components:dependency_read_all:1",
      "modules": "db:contracts:modules:module_read_all:1",
      "module_dependencies": "db:contracts:modules:dependency_read_all:1",
      "module_operations": "db:contracts:modules:db_operation_read_all:1",
      "functions": "db:contracts:modules:function_read_all:1",
      "models": "db:contracts:modules:model_read_all:1",
      "module_model_fields": "db:contracts:modules:model_field_read_all:1",
      "operations": "db:contracts:db:operation_read_all:1",
      "operation_models": "db:contracts:db:operation_model_read_all:1",
      "operation_fields": "db:contracts:db:operation_model_field_read_all:1",
      "tables": "db:contracts:db:table_read_all:1",
      "columns": "db:contracts:db:column_read_all:1",
      "indexes": "db:contracts:db:index_read_all:1",
      "constraints": "db:contracts:db:constraint_read_all:1",
      "constraint_columns": "db:contracts:db:constraint_column_read_all:1",
      "types": "db:contracts:primitives:type_read_all:1",
      "enums": "db:contracts:primitives:enum_read_all:1",
      "namespaces": "db:contracts:urn:namespace_read_all:1",
      "domains": "db:contracts:urn:domain_read_all:1",
      "subdomains": "db:contracts:urn:subdomain_read_all:1",
      "urns": "db:contracts:urn:function_read_all:1",
      "grants": "db:contracts:urn:grant_read_all:1",
      "channels": "db:contracts:urn:channel_read_all:1",
      "roles": "db:service:security:role_read_all:1",
      "entitlements": "db:service:security:entitlement_read_all:1",
      "routes": "db:contracts:http:route_read_all:1",
    }
    # A read that does not resolve is refused: a graph with a part missing
    # would call a package compliant that is not.
    rows = {}
    for name, op in operations.items():
      if await self._resolve(op) is None:
        raise RuntimeError("%s is not resolvable: the graph cannot be read" % op)
      rows[name] = await self.query(DBRequest(op, {}, context)) or []
    return GraphRows(**rows)

  async def _engine_queries(self) -> EngineQueries:
    operations = {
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
    return EngineQueries(**{name: await self._resolve(op) for name, op in operations.items()})

  def flush(self):
    self._registry.clear()
    logger.info("Registry cache flushed")