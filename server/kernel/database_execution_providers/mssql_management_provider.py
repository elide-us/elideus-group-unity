import logging, re

from typing import Any

from server.kernel import SecurityContext
from . import BaseDatabaseTransactionProvider, ComposedDatabaseManagementProvider

logger = logging.getLogger(__name__.split('.')[-1])

_BATCH_SEPARATOR = re.compile(r"^[ \t]*GO[ \t]*$", re.IGNORECASE | re.MULTILINE)
_PROCEDURE_HEADER = re.compile(r"^\s*CREATE\s+(?:OR\s+ALTER\s+)?PROC(?:EDURE)?\b", re.IGNORECASE)
_NAME = re.compile(r"[A-Za-z_][A-Za-z0-9_]*")

# constraint_disposition (hard-coded map): Mirrors the enum rows until the
# lookup is resolved by enum value. 0 NO_ACTION emits no clause.
_CONSTRAINT_DISPOSITION_DDL: dict[int, str] = {
  1: "CASCADE",
  2: "SET NULL",
  3: "SET DEFAULT",
}


class MssqlManagementProvider(ComposedDatabaseManagementProvider):
  def __init__(self, provider: BaseDatabaseTransactionProvider):
    super().__init__(provider)

  async def generate(self, context: SecurityContext, target: str, **params: Any) -> Any:
    match target:
      case "create_table":
        return await self._generate_create_table(context, params["table"])
      case "create_missing":
        return self._generate_create_missing(**params)
      case "merge_row":
        return self._generate_merge_row(params["schema"], params["table"], params["columns"])
      case _:
        logger.error("Unknown generate target '%s'", target)
        return None

  async def alter(self, context: SecurityContext, target: str, **params: Any) -> Any:
    match target:
      case "script":
        return await self._run_script(context, params["script"])
      case _:
        logger.error("alter target '%s' not implemented", target)
        return None

  async def _run_script(self, context: SecurityContext, script: str) -> int:
    # aioodbc's cursor context manager commits on normal exit. Keep one
    # explicit commit boundary so a lost commit reply stays indeterminate.
    batches = [batch for batch in _BATCH_SEPARATOR.split(script) if batch.strip()]
    if not batches:
      raise ValueError("empty script")
    async with self._provider.pool.acquire() as conn:
      conn.autocommit = False
      committing = False
      settled = False
      index = 0
      try:
        cur = await conn.cursor()
        try:
          for index, batch in enumerate(batches, 1):
            await cur.execute(batch)
            # An error past a batch's first statement is raised only when its result is reached.
            while await cur.nextset():
              pass
        finally:
          await cur.close()
        committing = True
        await conn.commit()
        settled = True
      except BaseException as error:
        try:
          await conn.rollback()
          settled = True
        except BaseException as rollback:
          # Never re-enable autocommit with an unresolved transaction.
          logger.error("Script attempt=%s batch=%d outcome=unknown error=%s rollback_error=%s",
                       context.key_guid, index, type(error).__name__, type(rollback).__name__)
          await conn.close()
          raise
        logger.error("Script attempt=%s batch=%d outcome=%s error=%s", context.key_guid, index,
                     "unknown" if committing else "rolled_back", type(error).__name__)
        raise
      else:
        logger.info("Script attempt=%s batches=%d outcome=committed", context.key_guid, index)
      finally:
        if settled:
          conn.autocommit = True
    return len(batches)

  async def _generate_create_table(self, context: SecurityContext, table: str) -> Any:
    sql = """SELECT
         s.name AS pub_schema,
         t.name AS pub_table,
         c.name AS pub_name,
         ty.name AS sys_type,
         c.max_length AS sys_max_length,
         c.precision AS sys_precision,
         c.scale AS sys_scale,
         c.is_nullable AS pub_is_nullable,
         c.is_identity AS sys_is_identity,
         c.column_id AS pub_ordinal,
         OBJECT_DEFINITION(c.default_object_id) AS pub_default_value
       FROM sys.columns c
       JOIN sys.tables t ON c.object_id = t.object_id
       JOIN sys.schemas s ON t.schema_id = s.schema_id
       JOIN sys.types ty ON c.user_type_id = ty.user_type_id
       WHERE t.name = ?
       FOR JSON PATH, INCLUDE_NULL_VALUES"""
    return await self._provider.query(sql, (table,), context.key_guid)

  def _generate_create_missing(self, tables: list[dict], columns: list[dict], indexes: list[dict], index_columns: list[dict],
                               constraints: list[dict], constraint_columns: list[dict], procedures: list[dict],
                               physical_tables: list[dict], physical_procedures: list[dict]) -> str | None:
    # Create only: the script for every declared table and procedure the engine
    # does not hold, None when it holds them all. A changed column, index,
    # constraint or body of an object that exists is not applied, and nothing
    # is dropped. The caller reads the rows; this reads nothing.
    held = {"%s.%s" % (t["ss_name"], t["st_name"]) for t in physical_tables}
    missing = [t for t in tables if "%s.%s" % (t["pub_schema"], t["pub_name"]) not in held]
    batches = []
    if missing:
      by_key = {t["key_guid"]: t for t in tables}
      keys = {t["key_guid"] for t in missing}
      lines = [self._build_create_table(t, columns) for t in missing]
      lines += [self._build_create_index(i, by_key[i["ref_table_guid"]], index_columns) for i in indexes if i["ref_table_guid"] in keys]
      # Foreign keys last: the table one refers to may be among these.
      for foreign in (False, True):
        for c in constraints:
          if c["ref_table_guid"] not in keys or (c["pe_name"] == "FOREIGN_KEY") != foreign:
            continue
          referenced = by_key.get(c.get("ref_referenced_table_guid"))
          if foreign and referenced is None:
            raise ValueError("%s: no declared table for the one it refers to" % c["pub_name"])
          lines.append(self._build_constraint(c, by_key[c["ref_table_guid"]], referenced, constraint_columns))
      batches.append("\n".join(lines))
    # A procedure is alone in its batch, after the tables its body names.
    held = {"%s.%s" % (p["ss_name"], p["sp_name"]) for p in physical_procedures}
    batches += [self._build_procedure_body(p) for p in procedures if "%s.%s" % (p["pub_schema"], p["pub_name"]) not in held]
    return "\nGO\n".join(batches) or None

  def _generate_merge_row(self, schema: str, table: str, columns: list[str]) -> str:
    # One row by its key, one parameter a column in the order given: inserted,
    # or every other column set. The statement the REPL's install writes.
    for name in [schema, table] + columns:
      if not _NAME.fullmatch(name):
        raise ValueError("not a name: %r" % name)
    listed = ", ".join("[%s]" % c for c in columns)
    return "MERGE INTO [%s].[%s] AS T USING (SELECT %s) AS S (%s) ON T.[key_guid] = S.[key_guid] WHEN MATCHED THEN UPDATE SET %s WHEN NOT MATCHED THEN INSERT (%s) VALUES (%s);" % (
      schema, table, ", ".join("?" for _ in columns), listed,
      ", ".join("T.[%s] = S.[%s]" % (c, c) for c in columns if c != "key_guid") or "T.[key_guid] = S.[key_guid]",
      listed, ", ".join("S.[%s]" % c for c in columns),
    )

  # -- DDL builders (protected) ----------------------------------------------
  # The MSSQL text of a declared table, index, constraint or procedure, from
  # contract rows as the db:contracts:db read operations return them. Reached
  # from generate's create_missing, which setup calls; the REPL keeps its own
  # copy as the backup (Aaron 2026-12-18).

  def _upper_sql_functions(self, expr: str | None) -> str | None:
    if not expr:
      return expr
    return re.sub(r"\b([a-z_][a-z0-9_]*)\s*\(", lambda m: m.group(1).upper() + "(", expr, flags=re.IGNORECASE)

  def _column_ddl(self, col: dict) -> str:
    ctype = col["pub_mssql_type"]
    if col.get("pub_emits_length"):
      length = col.get("pub_max_length") or col.get("pub_default_length")
      if length is None:
        raise ValueError(
          "column %s has type %s which emits length but no length value (pub_max_length or pub_default_length)"
          % (col["pub_name"], col["pt_name"])
        )
      ctype = "%s(%d)" % (ctype, length)
    parts = ["[%s]" % col["pub_name"], ctype]
    default_value = col.get("pub_default_value")
    if default_value:
      parts.append("DEFAULT (%s)" % self._upper_sql_functions(default_value))
    if col.get("pub_is_nullable"):
      parts.append("NULL")
    else:
      parts.append("NOT NULL")
    return " ".join(parts)

  def _build_create_table(self, table: dict, columns: list[dict]) -> str:
    table_columns = [c for c in columns if c["ref_table_guid"] == table["key_guid"]]
    table_columns.sort(key=lambda c: c["pub_ordinal"])
    col_lines = ["  %s" % self._column_ddl(c) for c in table_columns]
    return "CREATE TABLE [%s].[%s] (\n%s\n);" % (
      table["pub_schema"], table["pub_name"], ",\n".join(col_lines)
    )

  def _build_create_index(self, idx: dict, table: dict, idx_columns: list[dict]) -> str:
    unique = "UNIQUE " if idx.get("pub_is_unique") else ""
    clustered = "CLUSTERED " if idx["pub_is_clustered"] else "NONCLUSTERED "
    cols = [c for c in idx_columns if c["ref_index_guid"] == idx["key_guid"]]
    cols.sort(key=lambda c: c["pub_ordinal"])
    col_list = ", ".join("[%s]" % c["pub_name"] for c in cols)
    return "CREATE %s%sINDEX [%s] ON [%s].[%s] (%s);" % (
      unique, clustered, idx["pub_name"], table["pub_schema"], table["pub_name"], col_list
    )

  def _build_constraint(self, con: dict, table: dict, ref_table: dict | None, con_columns: list[dict]) -> str:
    cols = [c for c in con_columns if c["ref_constraint_guid"] == con["key_guid"]]
    cols.sort(key=lambda c: c["pub_ordinal"])
    src_cols = ", ".join("[%s]" % c["pub_name"] for c in cols)
    match con["pe_name"]:
      case "PRIMARY_KEY":
        body = "PRIMARY KEY %s (%s)" % ("CLUSTERED" if con["pub_is_clustered"] else "NONCLUSTERED", src_cols)
      case "UNIQUE":
        body = "UNIQUE %s (%s)" % ("CLUSTERED" if con["pub_is_clustered"] else "NONCLUSTERED", src_cols)
      case "FOREIGN_KEY":
        ref_cols = ", ".join("[%s]" % c["dc_referenced_name"] for c in cols)
        body = "FOREIGN KEY (%s) REFERENCES [%s].[%s] (%s)" % (
          src_cols, ref_table["pub_schema"], ref_table["pub_name"], ref_cols
        )
        disposition = con.get("pub_delete_disposition")
        if disposition:
          clause = _CONSTRAINT_DISPOSITION_DDL.get(disposition)
          if clause:
            body += " ON DELETE %s" % clause
      case "CHECK":
        body = "CHECK (%s)" % con["pub_expression"]
      case _:
        raise ValueError("unknown constraint kind: %s" % con["pe_name"])
    return "ALTER TABLE [%s].[%s] ADD CONSTRAINT [%s] %s;" % (
      table["pub_schema"], table["pub_name"], con["pub_name"], body
    )

  def _build_procedure_body(self, proc: dict) -> str:
    # The catalog keeps a comment that shared the batch and blanks OR ALTER out
    # of the header: emit from the CREATE line, as CREATE OR ALTER, with no CR.
    lines = proc["pub_body_mssql"].replace("\r", "").split("\n")
    start = next((i for i, line in enumerate(lines) if _PROCEDURE_HEADER.match(line)), None)
    if start is None:
      raise ValueError("%s.%s: definition has no CREATE PROCEDURE line" % (proc["pub_schema"], proc["pub_name"]))
    body = "\n".join(line.rstrip() for line in lines[start:]).strip()
    return _PROCEDURE_HEADER.sub("CREATE OR ALTER PROCEDURE", body, count=1)
