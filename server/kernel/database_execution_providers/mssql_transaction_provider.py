import logging, aioodbc, json
from typing import Any

from . import (
  BaseDatabaseTransactionProvider, EngineColumn, EngineConstraint, EngineConstraintColumn, EngineIndex, EngineIndexColumn,
  EngineProcedure, EngineQueries, EngineStructure, EngineTable,
)

logger = logging.getLogger(__name__.split('.')[-1])

# The catalogue's own codes, read nowhere but here.
CLUSTERED = 1
MAX_LENGTH = -1
MAX_TYPES = {"nvarchar": "TEXT", "varbinary": "BINARY"}
DECIMALS = {(19, 5): "DECIMAL_19_5", (28, 12): "DECIMAL_28_12", (38, 18): "DECIMAL_38_18"}
CONSTRAINT_KINDS = {"PK": "PRIMARY_KEY", "UQ": "UNIQUE", "F": "FOREIGN_KEY", "C": "CHECK"}

class MssqlTransactionProvider(BaseDatabaseTransactionProvider):
  async def connect(self):
    # autocommit: every statement commits on its own; a write through the kernel is atomic by itself.
    self.pool = await aioodbc.create_pool(dsn=self._dsn, minsize=1, maxsize=5, autocommit=True)
    logger.info("Connection pool created")

  async def disconnect(self):
    if self.pool:
      self.pool.close()
      await self.pool.wait_closed()
      self.pool = None
      logger.info("Connection pool closed")

  async def query(self, query: str, params: tuple | None, context_guid: str) -> Any:
    async with self.pool.acquire() as conn:
      async with conn.cursor() as cur:
        await cur.execute(query, params or ())
        parts = []
        while True:
          row = await cur.fetchone()
          if not row or not row[0]:
            break
          parts.append(row[0])
        if not parts:
          return None
        return json.loads("".join(parts))

  async def execute(self, query: str, params: tuple | None, context_guid: str) -> int:
    try:
      async with self.pool.acquire() as conn:
        async with conn.cursor() as cur:
          await cur.execute(query, params or ())
          return cur.rowcount
    except Exception as e:
      logger.error("Execute failed attempt=%s error=%s", context_guid, type(e).__name__)
      return -1

  async def reflect(self, queries: EngineQueries, context_guid: str) -> EngineStructure:
    rows = {name: await self.query(text, None, context_guid) or [] for name, text in queries}
    types = {row["pub_mssql_sys_type"]: row["pub_name"] for row in rows["types"] if row.get("pub_mssql_sys_type")}
    columns: dict[str, list[EngineColumn]] = {}
    for row in rows["columns"]:
      columns.setdefault(self._name(row), []).append(EngineColumn(
        name=row["sc_name"],
        type=self._type_name(types, row),
        engine_type=row["sty_name"],
        position=row["sc_column_id"],
        is_nullable=row["sc_is_nullable"],
        default=self._default(row.get("sc_default")),
        max_length=self._max_length(row),
      ))
    index_columns: dict[tuple[str, str], list[EngineIndexColumn]] = {}
    for row in rows["index_columns"]:
      index_columns.setdefault((self._name(row), row["si_name"]), []).append(EngineIndexColumn(name=row["sc_name"], ordinal=row["sic_key_ordinal"]))
    indexes: dict[str, list[EngineIndex]] = {}
    for row in rows["indexes"]:
      indexes.setdefault(self._name(row), []).append(EngineIndex(
        name=row["si_name"],
        is_unique=row["si_is_unique"],
        is_clustered=row["si_type"] == CLUSTERED,
        columns=index_columns.get((self._name(row), row["si_name"]), []),
      ))
    constraint_columns: dict[tuple[str, str], list[EngineConstraintColumn]] = {}
    for row in rows["key_columns"]:
      constraint_columns.setdefault((self._name(row), row["skc_name"]), []).append(
        EngineConstraintColumn(name=row["sc_name"], ordinal=row["sic_key_ordinal"], referenced=None))
    for row in rows["reference_columns"]:
      constraint_columns.setdefault((self._name(row), row["sfk_name"]), []).append(
        EngineConstraintColumn(name=row["sc_name"], ordinal=row["sfkc_constraint_column_id"], referenced=row["sc_referenced_name"]))
    constraints: dict[str, list[EngineConstraint]] = {}
    for row in rows["constraints"]:
      constraints.setdefault(self._name(row), []).append(EngineConstraint(
        name=row["sk_name"],
        kind=CONSTRAINT_KINDS[row["sk_type"].strip()],
        referenced_table="%s.%s" % (row["ss_referenced_name"], row["st_referenced_name"]) if row.get("st_referenced_name") else None,
        expression=row.get("scc_definition"),
        is_clustered=row.get("si_type") == CLUSTERED,
        delete_disposition=row.get("sfk_delete_referential_action"),
        columns=constraint_columns.get((self._name(row), row["sk_name"]), []),
      ))
    return EngineStructure(
      tables=[
        EngineTable(name=name, is_tool_support=bool(row["sep_is_tool_support"]), columns=columns.get(name, []), indexes=indexes.get(name, []), constraints=constraints.get(name, []))
        for row in rows["tables"] for name in [self._name(row)]
      ],
      procedures=[
        EngineProcedure(name="%s.%s" % (row["ss_name"], row["sp_name"]), is_tool_support=bool(row["sep_is_tool_support"]), body=row["sp_definition"])
        for row in rows["procedures"]
      ],
    )

  def _name(self, row: dict) -> str:
    return "%s.%s" % (row["ss_name"], row["st_name"])

  def _type_name(self, types: dict[str, str], row: dict) -> str | None:
    # What is not one to one: identity, the decimal shapes, and the MAX lengths.
    name = row["sty_name"].lower()
    if name == "bigint" and row["sc_is_identity"]:
      return "INT64_IDENTITY"
    if name in ("decimal", "numeric"):
      return DECIMALS.get((row["sc_precision"], row["sc_scale"]))
    if row["sc_max_length"] == MAX_LENGTH and name in MAX_TYPES:
      return MAX_TYPES[name]
    return types.get(name)

  def _max_length(self, row: dict) -> int | None:
    # sys.columns counts bytes; a national character is two.
    name, length = row["sty_name"].lower(), row["sc_max_length"]
    if length == MAX_LENGTH:
      return None
    if name in ("nvarchar", "nchar"):
      return length // 2
    return length if name in ("varchar", "char", "varbinary", "binary") else None

  def _default(self, text: str | None) -> str | None:
    # The catalogue wraps a default in one or two pairs of parentheses.
    for _ in range(2):
      if text and text.startswith("(") and text.endswith(")"):
        text = text[1:-1]
    return text
