import logging
from abc import ABC, abstractmethod
from typing import Any

from pydantic import BaseModel

from server.kernel import BaseWorker, BaseProvider, SecurityContext

logger = logging.getLogger(__name__.split('.')[-1])

# ----------------------------------------------------------------------------
# EngineQueries, EngineStructure and its parts (future models): Defined here as
# stubs until the Setup package generates Pydantic models from the database.
# ----------------------------------------------------------------------------
# EngineQueries is the text of the catalogue reads, resolved from db_operations
# for the active engine: no provider carries SQL. EngineStructure is what every
# engine answers, in the type graph's own terms: type names are
# primitives_types, kinds are constraint_kind, dispositions are
# constraint_disposition. Nothing above a provider sees an engine's word.
# ----------------------------------------------------------------------------

class EngineQueries(BaseModel):
  types: str
  tables: str
  columns: str
  indexes: str
  index_columns: str
  constraints: str
  key_columns: str
  reference_columns: str
  procedures: str


# type is None where the type graph has no type for the engine's: whoever needs
# the column refuses it, and the tables nobody declares stay readable.
class EngineColumn(BaseModel):
  name: str
  type: str | None
  engine_type: str
  position: int
  is_nullable: bool
  default: str | None
  max_length: int | None


class EngineIndexColumn(BaseModel):
  name: str
  ordinal: int


class EngineIndex(BaseModel):
  name: str
  is_unique: bool
  is_clustered: bool
  columns: list[EngineIndexColumn]


class EngineConstraintColumn(BaseModel):
  name: str
  ordinal: int
  referenced: str | None


class EngineConstraint(BaseModel):
  name: str
  kind: str
  referenced_table: str | None
  expression: str | None
  is_clustered: bool
  delete_disposition: int | None
  columns: list[EngineConstraintColumn]


# A table and a procedure are named <schema>.<name>. is_tool_support marks what
# the engine's own tools put there; the caller decides what to do with it.
class EngineTable(BaseModel):
  name: str
  is_tool_support: bool
  columns: list[EngineColumn]
  indexes: list[EngineIndex]
  constraints: list[EngineConstraint]


class EngineProcedure(BaseModel):
  name: str
  is_tool_support: bool
  body: str


class EngineStructure(BaseModel):
  tables: list[EngineTable]
  procedures: list[EngineProcedure]


# ----------------------------------------------------------------------------
# BaseDatabaseTransactionProvider
# ----------------------------------------------------------------------------
# Primary provider contract. Owns the connection pool for the lifetime of
# DatabaseExecutionModule. One concrete implementation per SQL engine.
# All SELECTs use FOR JSON PATH; query returns parsed JSON; execute returns
# rowcount with -1 as the failure sentinel.
#
# Every statement arrives with the key of the security context it runs
# under. Nothing is sent to the database for it. The provider is where a
# table flagged in the audit setup is logged with that context; that logging
# is not built, and until it is the key is carried and unused here.
#
# reflect reads the engine's catalogue and translates it: the one place that
# knows what an engine calls a type, a length or a default. It reads only.
# ----------------------------------------------------------------------------

class BaseDatabaseTransactionProvider(BaseProvider):
  def __init__(self, dsn: str):
    self._dsn = dsn

  @abstractmethod
  async def connect(self):
    pass

  @abstractmethod
  async def disconnect(self):
    pass

  @abstractmethod
  async def query(self, query: str, params: tuple | None, context_guid: str) -> Any:
    pass

  @abstractmethod
  async def execute(self, query: str, params: tuple | None, context_guid: str) -> int:
    pass

  @abstractmethod
  async def reflect(self, queries: EngineQueries, context_guid: str) -> EngineStructure:
    pass


# ----------------------------------------------------------------------------
# ComposedDatabaseManagementProvider
# ----------------------------------------------------------------------------
# Composed provider contract. Borrows the primary provider's handle (passed
# in constructor as self._provider); does not own the connection pool. The
# transaction provider's query/execute methods are building blocks; this
# layer composes them into higher-level operations that cannot be expressed
# as a single cataloged op row.
#
# Two verbs:
#
#   generate(target, **params) — Composes reads to produce emitted material.
#   The output is a string, dict, or other artifact: a CREATE TABLE DDL
#   built from contract rows, a kernel.sql artifact, a seed JSON document,
#   etc. Does not mutate database state.
#
#   alter(target, **params) — Composes reads and writes to mutate schema.
#   The output is a success/rowcount indicator. Examples: applying a
#   declared schema delta, dropping and rebuilding a constraint, adding
#   a column with data preservation.
#
# Both verbs take the security context first; every statement they issue
# runs under its key.
#
# Single-statement reads belong in DatabaseOperationsModule as cataloged
# op rows, not here. This layer exists for multi-statement, decision-tree
# work whose shape doesn't fit the one-string-in-one-result-out contract.
# ----------------------------------------------------------------------------

class ComposedDatabaseManagementProvider(ABC):
  def __init__(self, provider: BaseDatabaseTransactionProvider):
    self._provider = provider

  @abstractmethod
  async def generate(self, context: SecurityContext, target: str, **params: Any) -> Any:
    pass

  @abstractmethod
  async def alter(self, context: SecurityContext, target: str, **params: Any) -> Any:
    pass


# ----------------------------------------------------------------------------
# BaseDatabaseManagementWorker
# ----------------------------------------------------------------------------
# Subsystem-level ABC extending BaseWorker. Today it carries the lifecycle
# contract it inherits and run(), which setup calls; to the Management
# executor it is still a placeholder. When the core-tier task orchestration substrate
# lands, this class gains the claim/dispatch contract, and a concrete
# MssqlManagementWorker is written to satisfy it.
#
# See docs/future/task_automation_design.md for substrate design thinking.
# ----------------------------------------------------------------------------

class BaseDatabaseManagementWorker(BaseWorker):
  # No provider until a caller has DDL to run: setup is the first.
  def __init__(self, provider: ComposedDatabaseManagementProvider | None = None):
    self._provider = provider

  async def start(self) -> None:
    pass

  async def stop(self) -> None:
    pass

  # One script of DDL, whole or not at all. Answers the batches it ran.
  async def run(self, context: SecurityContext, script: str) -> int:
    raise NotImplementedError
