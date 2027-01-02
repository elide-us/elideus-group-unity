import logging, re

from typing import Any

from server.kernel import SecurityContext
from . import BaseDatabaseTransactionProvider, ComposedDatabaseManagementProvider, EngineStructure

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
      case "insert_row":
        return self._generate_insert_row(params["schema"], params["table"], params["columns"])
      case "rebuild":
        return self._generate_rebuild(**params)
      case "procedures":
        return self._generate_procedures(params["procedures"], params["structure"])
      case "drop_removed":
        return self._generate_drop_removed(params["tables"], params["procedures"])
      case "park":
        return self._generate_park(params["schema"], params["table"], params["column"])
      case "owned_keys":
        return self._generate_owned_keys(params["schema"], params["table"])
      case "delete_row":
        return self._generate_delete_row(params["schema"], params["table"])
      case _:
        logger.error("Unknown generate target '%s'", target)
        return None

  async def alter(self, context: SecurityContext, target: str, **params: Any) -> Any:
    match target:
      case "script":
        return await self._run_script(params["script"])
      case _:
        logger.error("alter target '%s' not implemented", target)
        return None

  async def _run_script(self, script: str) -> int:
    # One transaction: a script that fails leaves nothing behind.
    batches = [batch for batch in _BATCH_SEPARATOR.split(script) if batch.strip()]
    async with self._provider.pool.acquire() as conn:
      conn.autocommit = False
      try:
        async with conn.cursor() as cur:
          for batch in batches:
            await cur.execute(batch)
            # An error past a batch's first statement is raised only when its result is reached.
            while await cur.nextset():
              pass
        await conn.commit()
      except BaseException:
        await conn.rollback()
        raise
      finally:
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

  def _generate_rebuild(self, tables: list[dict], columns: list[dict], indexes: list[dict], index_columns: list[dict],
                        constraints: list[dict], constraint_columns: list[dict], structure: EngineStructure) -> str | None:
    # The rows win (Aaron 2026-12-28): the script that rebuilds every declared
    # table the engine holds differently, None when none does. A table differs
    # by its columns' names, order, type, length or nullability, or by the
    # names of its indexes and constraints: an index a release adds to a table
    # that is otherwise the same is a difference too. Each is copied to
    # <table>_MIGRATION, dropped, created from its rows, filled back by column
    # name and given its indexes and constraints again; a column the rows do
    # not declare is not carried back. The caller runs it whole or not at all.
    held = {t.name: t for t in structure.tables}
    by_key = {t["key_guid"]: t for t in tables}
    # A name from a row becomes statement text: only a name passes.
    for row in tables + columns + indexes + index_columns + constraints + constraint_columns:
      for field in ("pub_schema", "pub_name", "dc_referenced_name"):
        if row.get(field) is not None and not _NAME.fullmatch(row[field]):
          raise ValueError("not a name: %r" % row[field])
    declared: dict[str, list[dict]] = {}
    for c in sorted(columns, key=lambda c: c["pub_ordinal"]):
      declared.setdefault(c["ref_table_guid"], []).append(c)
    rebuild = []
    for t in tables:
      name, wanted = "%s.%s" % (t["pub_schema"], t["pub_name"]), declared.get(t["key_guid"], [])
      if name not in held:
        continue
      if not wanted:
        raise ValueError("%s: declared with no column" % name)
      shape = [(c["pub_name"], c["pt_name"], (c.get("pub_max_length") or c.get("pub_default_length")) if c.get("pub_emits_length") else None, bool(c["pub_is_nullable"])) for c in wanted]
      named = {c["pub_name"] for c in constraints if c["ref_table_guid"] == t["key_guid"]} | {i["pub_name"] for i in indexes if i["ref_table_guid"] == t["key_guid"]}
      if (shape != [(c.name, c.type, c.max_length, c.is_nullable) for c in sorted(held[name].columns, key=lambda c: c.position)]
          or named != {c.name for c in held[name].constraints} | {i.name for i in held[name].indexes if i.name}):
        rebuild.append(t)
    if not rebuild:
      return None
    names = {"%s.%s" % (t["pub_schema"], t["pub_name"]) for t in rebuild}
    keys = {t["key_guid"] for t in rebuild}
    first, create, fill, last = [], [], [], []
    # A foreign key that points at a table to be dropped goes first, whoever holds it.
    for table in structure.tables:
      for c in table.constraints:
        if c.kind == "FOREIGN_KEY" and c.referenced_table in names:
          first.append("ALTER TABLE [%s].[%s] DROP CONSTRAINT [%s];" % (*table.name.split(".", 1), c.name))
    for t in rebuild:
      name, wanted = "%s.%s" % (t["pub_schema"], t["pub_name"]), declared[t["key_guid"]]
      if name + "_MIGRATION" in held:
        raise ValueError("%s_MIGRATION exists: a copy from an earlier rebuild was left behind" % name)
      if any(c["pt_name"] == "INT64_IDENTITY" for c in wanted):
        raise ValueError("%s: a table with an identity column is not rebuilt" % name)
      here = "[%s].[%s]" % (t["pub_schema"], t["pub_name"])
      copy = "[%s].[%s_MIGRATION]" % (t["pub_schema"], t["pub_name"])
      physical = {c.name for c in held[name].columns}
      kept = ", ".join("[%s]" % c["pub_name"] for c in wanted if c["pub_name"] in physical)
      gone = sorted(physical - {c["pub_name"] for c in wanted})
      logger.info("Rebuild: %s%s", name, " (not carried back: %s)" % ", ".join(gone) if gone else "")
      # What the table holds and no row declares goes with it, by name.
      stay = {c["pub_name"] for c in constraints if c["ref_table_guid"] == t["key_guid"]} | {i["pub_name"] for i in indexes if i["ref_table_guid"] == t["key_guid"]}
      lost = sorted(({c.name for c in held[name].constraints} | {i.name for i in held[name].indexes if i.name}) - stay)
      if lost:
        logger.warning("Rebuild: %s holds what no row declares, dropped with it: %s", name, ", ".join(lost))
      first += ["SELECT * INTO %s FROM %s;" % (copy, here), "DROP TABLE %s;" % here]
      create.append(self._build_create_table(t, columns))
      if kept:
        fill.append("INSERT INTO %s (%s) SELECT %s FROM %s;" % (here, kept, kept, copy))
      fill.append("IF (SELECT COUNT_BIG(*) FROM %s) <> (SELECT COUNT_BIG(*) FROM %s) THROW 50000, N'rebuild: %s does not hold the rows of its copy', 1;" % (here, copy, name))
      last.append("DROP TABLE %s;" % copy)
    # Keys before the foreign keys that need them; a foreign key of a table
    # that stays comes back when the table it points at was rebuilt.
    again = [self._build_constraint(c, by_key[c["ref_table_guid"]], None, constraint_columns)
             for c in constraints if c["ref_table_guid"] in keys and c["pe_name"] != "FOREIGN_KEY"]
    again += [self._build_create_index(i, by_key[i["ref_table_guid"]], index_columns) for i in indexes if i["ref_table_guid"] in keys]
    for c in constraints:
      if c["pe_name"] != "FOREIGN_KEY" or not (c["ref_table_guid"] in keys or c.get("ref_referenced_table_guid") in keys):
        continue
      referenced = by_key.get(c.get("ref_referenced_table_guid"))
      if referenced is None or c["ref_table_guid"] not in by_key:
        raise ValueError("%s: no declared table at one end" % c["pub_name"])
      # A declared table the engine does not hold yet takes its keys when it is created.
      if "%s.%s" % (by_key[c["ref_table_guid"]]["pub_schema"], by_key[c["ref_table_guid"]]["pub_name"]) not in held:
        continue
      again.append(self._build_constraint(c, by_key[c["ref_table_guid"]], referenced, constraint_columns))
    # A batch is compiled when it runs: each sees the tables the one before left.
    return "\nGO\n".join("\n".join(batch) for batch in (first, create, fill, again, last))

  def _generate_procedures(self, procedures: list[dict], structure: EngineStructure) -> str | None:
    # A declared procedure the engine lacks, or holds with another body, is
    # created or altered from its row; None when every one matches. Both
    # bodies are compared as this provider emits them, so what the catalogue
    # does to a header on its own is no difference.
    held = {p.name: p.body for p in structure.procedures}
    batches = []
    for p in procedures:
      name, body = "%s.%s" % (p["pub_schema"], p["pub_name"]), self._build_procedure_body(p)
      if not held.get(name) or self._build_procedure_body({**p, "pub_body_mssql": held[name]}) != body:
        logger.info("Procedure: %s", name)
        batches.append(body)
    return "\nGO\n".join(batches) or None

  def _generate_drop_removed(self, tables: list[dict], procedures: list[dict]) -> str | None:
    # What the rows no longer declare. A procedure goes. A table goes only
    # when it holds no rows: rows are the installation's, and where they move
    # is not this script's to decide. The caller names a table that stays.
    for row in tables + procedures:
      for field in ("pub_schema", "pub_name"):
        if not _NAME.fullmatch(row[field]):
          raise ValueError("not a name: %r" % row[field])
    batches = ["IF OBJECT_ID(N'[%s].[%s]', N'P') IS NOT NULL DROP PROCEDURE [%s].[%s];" % ((p["pub_schema"], p["pub_name"]) * 2) for p in procedures]
    # The inner statement is compiled only when it is reached: a table already gone is no error.
    batches += ["IF OBJECT_ID(N'[%s].[%s]', N'U') IS NOT NULL\nBEGIN\n  IF NOT EXISTS (SELECT 1 FROM [%s].[%s]) DROP TABLE [%s].[%s];\nEND" % ((t["pub_schema"], t["pub_name"]) * 3) for t in tables]
    return "\nGO\n".join(batches) or None

  def _generate_park(self, schema: str, table: str, column: str) -> str:
    # A row-by-row merge cannot pass through a reorder: for a moment two rows
    # would hold one place under a unique constraint. Every place a package
    # holds that its file could ask for steps aside first, above every place
    # the table holds and the file gives, and the merge puts back each one the
    # file still has. Three parameters: the file's highest place, the package,
    # the file's highest place.
    for name in (schema, table, column):
      if not _NAME.fullmatch(name):
        raise ValueError("not a name: %r" % name)
    return "UPDATE [%s].[%s] SET [%s] = [%s] + (SELECT MAX([%s]) FROM [%s].[%s]) + ? + 1 WHERE [ref_package_guid] = ? AND [%s] BETWEEN 0 AND ?;" % (
      schema, table, column, column, column, schema, table, column)

  def _generate_owned_keys(self, schema: str, table: str) -> str:
    # The keys of the rows one package owns in one table. One parameter: the package.
    for name in (schema, table):
      if not _NAME.fullmatch(name):
        raise ValueError("not a name: %r" % name)
    return "SELECT [key_guid] FROM [%s].[%s] WHERE [ref_package_guid] = ? FOR JSON PATH;" % (schema, table)

  def _generate_delete_row(self, schema: str, table: str) -> str:
    # One row by its key. One parameter: the key.
    for name in (schema, table):
      if not _NAME.fullmatch(name):
        raise ValueError("not a name: %r" % name)
    return "DELETE FROM [%s].[%s] WHERE [key_guid] = ?;" % (schema, table)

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

  def _generate_insert_row(self, schema: str, table: str, columns: list[str]) -> str:
    # One row by its key, one parameter a column in the order given: inserted
    # when no row holds the key, left as it is when one does. For a table
    # whose rows are the installation's once they are there.
    for name in [schema, table] + columns:
      if not _NAME.fullmatch(name):
        raise ValueError("not a name: %r" % name)
    listed = ", ".join("[%s]" % c for c in columns)
    return "MERGE INTO [%s].[%s] AS T USING (SELECT %s) AS S (%s) ON T.[key_guid] = S.[key_guid] WHEN NOT MATCHED THEN INSERT (%s) VALUES (%s);" % (
      schema, table, ", ".join("?" for _ in columns), listed, listed, ", ".join("S.[%s]" % c for c in columns),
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
