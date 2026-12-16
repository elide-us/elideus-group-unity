from __future__ import annotations
import os, sys, json, gzip, uuid, re, ast, shutil, asyncio
from datetime import datetime, timezone

# The kernel carries the database schema version; the installer stamps it.
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from server.kernel import DATABASE_VERSION
from server.helpers import pascal_to_snake, snake_to_pascal

import dotenv

dotenv.load_dotenv()


# =============================================================================
# Connection
# =============================================================================

async def connect(dbname: str | None = None):
  try:
    import aioodbc  # type: ignore
  except Exception as e:
    raise ImportError('aioodbc is required for database operations') from e
  dsn = os.getenv('AZURE_SQL_CONNECTION_STRING')
  if not dsn:
    raise RuntimeError('AZURE_SQL_CONNECTION_STRING not set')
  if dbname:
    parts = []
    replaced = False
    for part in dsn.split(';'):
      if part.upper().startswith('DATABASE=') or part.upper().startswith('INITIAL CATALOG='):
        parts.append('DATABASE=%s' % dbname)
        replaced = True
      else:
        parts.append(part)
    if not replaced:
      parts.append('DATABASE=%s' % dbname)
    dsn = ';'.join(parts)
  conn = await aioodbc.connect(dsn=dsn, autocommit=True)
  print('Connected to database %s' % (dbname or '<from DSN>'))
  return conn


# =============================================================================
# Internal helpers
# =============================================================================

NS_HASH = uuid.UUID(os.getenv('NS_HASH', 'DECAFBAD-CAFE-FADE-BABE-C0FFEE420DAB'))

# Schema the type graph physically lives in (contracts_*). Bare table
# references would otherwise resolve to the login's default schema (dbo);
# everything here is addressed through this schema instead.
KERNEL_SCHEMA = 'etg'

# The package manifest is a control table, not part of the type graph; it
# lives in dbo alongside application data.
MANIFEST_SCHEMA = 'dbo'
MANIFEST_TABLE = 'service_packages_manifest'


def _qt(schema: str, name: str) -> str:
  """Schema-qualified table reference, e.g. [etg].[db_tables]."""
  return '[%s].[%s]' % (schema, name)


def _kt(name: str) -> str:
  """Type-graph table reference in KERNEL_SCHEMA."""
  return _qt(KERNEL_SCHEMA, name)


def _mt() -> str:
  """The package manifest, e.g. [dbo].[service_packages_manifest]."""
  return _qt(MANIFEST_SCHEMA, MANIFEST_TABLE)


def _guid(entity_type: str, natural_key: str) -> str:
  return str(uuid.uuid5(NS_HASH, '%s:%s' % (entity_type, natural_key))).upper()


# Package identities by formula; the kernel DDL seeds the same three values.
KERNEL_GUID = _guid(MANIFEST_TABLE, 'kernel')
CORE_GUID = _guid(MANIFEST_TABLE, 'core')
SETUP_GUID = _guid(MANIFEST_TABLE, 'setup')


def _upper_sql_functions(expr: str | None) -> str | None:
  """Uppercase function-call identifiers in a default-value expression so
  emitted DDL matches conventional SQL style. Identifies functions by the
  trailing parenthesis pattern."""
  if not expr:
    return expr
  return re.sub(r'\b([a-z_][a-z0-9_]*)\s*\(', lambda m: m.group(1).upper() + '(', expr, flags=re.IGNORECASE)


async def _fetch_json(cur):
  parts: list[str] = []
  while True:
    row = await cur.fetchone()
    if not row:
      break
    parts.append(row[0])
  return json.loads(''.join(parts)) if parts else []


async def _query_json(conn, sql: str, params: tuple = ()) -> list:
  async with conn.cursor() as cur:
    await cur.execute(sql, params)
    return await _fetch_json(cur)


async def _execute(conn, sql: str, params: tuple = ()) -> int:
  async with conn.cursor() as cur:
    await cur.execute(sql, params)
    return cur.rowcount


async def _merge(conn, table: str, key_column: str, values: dict,
                 schema: str | None = None) -> None:
  """MERGE one row by key_column. schema defaults to KERNEL_SCHEMA; seed
  rows carry their own schema and pass it explicitly."""
  cols = list(values.keys())
  placeholders = ', '.join('?' for _ in cols)
  col_list = ', '.join('[%s]' % c for c in cols)
  update_set = ', '.join('T.[%s] = S.[%s]' % (c, c) for c in cols if c != key_column)
  sql = (
    'MERGE INTO %(table)s AS T '
    'USING (SELECT %(placeholders)s) AS S (%(col_list)s) '
    'ON T.[%(key)s] = S.[%(key)s] '
    'WHEN MATCHED THEN UPDATE SET %(update_set)s '
    'WHEN NOT MATCHED THEN INSERT (%(col_list)s) VALUES (%(values_list)s);'
  ) % {
    'table': _qt(schema or KERNEL_SCHEMA, table),
    'placeholders': placeholders,
    'col_list': col_list,
    'key': key_column,
    'update_set': update_set if update_set else 'T.[%s] = S.[%s]' % (key_column, key_column),
    'values_list': ', '.join('S.[%s]' % c for c in cols),
  }
  params = tuple(values[c] for c in cols)
  async with conn.cursor() as cur:
    await cur.execute(sql, params)


async def _fk_edges(conn) -> list[tuple[str, str]]:
  """Every foreign key in the live catalog as a (child, parent) pair of
  'schema.table' names, self-references included (_seed_order skips them)."""
  edges = await _query_json(
    conn,
    """SELECT
         ps.name + '.' + pt.name AS child,
         rs.name + '.' + rt.name AS parent
       FROM sys.foreign_keys fk
       JOIN sys.tables pt ON fk.parent_object_id = pt.object_id
       JOIN sys.schemas ps ON pt.schema_id = ps.schema_id
       JOIN sys.tables rt ON fk.referenced_object_id = rt.object_id
       JOIN sys.schemas rs ON rt.schema_id = rs.schema_id
       FOR JSON PATH"""
  )
  return [(e['child'], e['parent']) for e in edges]


# =============================================================================
# Alias generation
# =============================================================================
#
# For a snake_case table name, produce a short alias derived from segment
# initials. On collision with already-assigned aliases, extend by adding
# letters to segments in right-to-left cycles: each cycle adds one letter
# to every segment in reverse order before any segment grows again.
#
# Example for system_schema_failures with prior collisions:
#   ssf  -> ssfa  -> sscfa  -> syscfa  -> syscfai  -> syscefai  -> sysscefai
#
# Segment letter counts cap at the segment's own length; segments at their
# cap are skipped in subsequent cycles.
# =============================================================================

def _generate_alias(name: str, taken: set[str]) -> str:
  segments = name.split('_')
  n = len(segments)
  rounds = [1] * n

  def build() -> str:
    return ''.join(seg[:rounds[i]] for i, seg in enumerate(segments)).lower()

  candidate = build()
  cycle_pos = 0
  max_cycles = sum(len(s) for s in segments)
  while candidate in taken:
    if cycle_pos >= max_cycles:
      raise ValueError('cannot generate unique alias for %s' % name)
    seg_idx = n - 1 - (cycle_pos % n)
    cycle_pos += 1
    if rounds[seg_idx] >= len(segments[seg_idx]):
      continue  # this segment is maxed out; skip
    rounds[seg_idx] += 1
    candidate = build()
  return candidate


# =============================================================================
# populate
# =============================================================================
#
# Reads the live database via INFORMATION_SCHEMA and sys.*, populates the
# db_* cluster with rows describing every table in KERNEL_SCHEMA and
# MANIFEST_SCHEMA, minus tool-support tables: the ones SSMS files under
# "System Tables", marked by the extended property
# microsoft_database_tools_support (e.g. dbo.sysdiagrams). Skips are printed.
#
# Pass-based:
#   1. Tables       -> db_tables        (never pub_seed_element: the
#                      installer's seed set is authored, so _merge leaves it)
#   2. Columns      -> db_columns       (+ pub_exclude_element by the
#                      _excluded_from_seed name rule)
#   3. Indexes      -> db_indexes
#   4. Index cols   -> db_indexes_columns
#   5. Constraints  -> db_constraints   (+ pub_delete_disposition from
#                      sys.foreign_keys.delete_referential_action, whose 0..3
#                      numbering is the constraint_disposition enum)
#   6. Constr cols  -> db_constraints_columns
#   7. Modules      -> modules_* from the Python source (see
#                      "populate: modules" below)
#
# Idempotent via MERGE on deterministic key_guid. The pass flags
# (pub_exclude_element, pub_delete_disposition) are derived: every populate
# run recomputes them from the live catalog, except that an authored
# pub_exclude_element = 1 on an existing column row is kept. pub_seed_element
# is authored (the installer's seed set) and never written here.
#
# Ordinals. Three declaration tables are unique on (parent, pub_ordinal):
# db_columns, db_constraints_columns and
# modules_models_fields. A rebuild that reorders a table's columns
# moves rows across ordinals, which the row-by-row MERGE cannot absorb: the
# live row arriving at ordinal N collides with the stale row still holding N.
# So each of those passes first PARKS every positive ordinal (negated; the
# catalogue's ordinals are all positive, so nothing collides), merges, and
# then fails loud naming every row still parked: that row is a column the
# migration dropped and did not declare. populate never deletes; the
# migration declares. Already-parked rows are left alone (WHERE > 0), so a
# re-run after a failure reports the same rows.
# db_columns.pub_ordinal is a DECLARATION (Aaron 2026-11-02): the
# query ordering, never sys.columns.column_id. The columns pass keeps a
# declared ordinal, takes column_id only on a table with no declarations,
# and refuses a physical column with no row on a declared table.
# =============================================================================

# The parked rows of each ordinal table, named through the parent, for the fail-loud report.
_ORDINAL_TABLES = {
  'db_columns': (
    'SELECT t.pub_schema + \'.\' + t.pub_name + \'.\' + c.pub_name AS pub_name, -c.pub_ordinal AS pub_ordinal, c.key_guid '
    'FROM %s c JOIN %s t ON c.ref_table_guid = t.key_guid '
    'WHERE c.pub_ordinal < 0 ORDER BY 1 FOR JSON PATH'
  ) % (_kt('db_columns'), _kt('db_tables')),
  'db_constraints_columns': (
    'SELECT k.pub_name + \'.\' + c.pub_name AS pub_name, -cc.pub_ordinal AS pub_ordinal, cc.key_guid '
    'FROM %s cc JOIN %s k ON cc.ref_constraint_guid = k.key_guid JOIN %s c ON cc.ref_column_guid = c.key_guid '
    'WHERE cc.pub_ordinal < 0 ORDER BY 1 FOR JSON PATH'
  ) % (_kt('db_constraints_columns'), _kt('db_constraints'), _kt('db_columns')),
  'modules_models_fields': (
    'SELECT m.pub_name + \'.\' + f.pub_name AS pub_name, -f.pub_ordinal AS pub_ordinal, f.key_guid '
    'FROM %s f JOIN %s m ON f.ref_model_guid = m.key_guid '
    'WHERE f.pub_ordinal < 0 ORDER BY 1 FOR JSON PATH'
  ) % (_kt('modules_models_fields'), _kt('modules_models')),
}


async def _park_ordinals(conn, table: str) -> None:
  """Negate every positive pub_ordinal of a (parent, ordinal)-unique table so
  the pass can place live rows at their catalogue ordinals without colliding
  with stale ones. Rows already parked by an earlier failed run stay parked."""
  if table not in _ORDINAL_TABLES:
    raise ValueError('%s is not an ordinal-parked table' % table)
  await _execute(conn, 'UPDATE %s SET [pub_ordinal] = -[pub_ordinal] WHERE [pub_ordinal] > 0' % _kt(table))


async def _check_parked_ordinals(conn, table: str) -> None:
  """Fail loud on every row the pass left parked: each is a dropped column,
  constraint column or model field the migration did not declare."""
  rows = await _query_json(conn, _ORDINAL_TABLES[table])
  if rows:
    lines = ['    %s (ordinal %d, key_guid %s)' % (r['pub_name'], r['pub_ordinal'], r['key_guid']) for r in rows]
    raise RuntimeError(
      '%s: %d row(s) the catalogue no longer has, left parked (negative ordinal); '
      'the migration that dropped them must declare them:\n%s' % (table, len(rows), '\n'.join(lines)))

async def _load_type_lookup(conn) -> tuple[dict[str, str], dict[str, str]]:
  """Reads primitives_types and returns two lookups:
     1. {pub_mssql_sys_type: pub_name} — direct sys.types -> contracts mapping
     2. {pub_name: key_guid}
  Types whose pub_mssql_sys_type is NULL are reached only through
  _resolve_type_name's disambiguation rules.
  """
  rows = await _query_json(
    conn,
    f"SELECT pub_name, pub_mssql_sys_type, key_guid FROM {_kt('primitives_types')} FOR JSON PATH, INCLUDE_NULL_VALUES"
  )
  base_to_name: dict[str, str] = {}
  name_to_guid: dict[str, str] = {}
  for r in rows:
    name_to_guid[r['pub_name']] = r['key_guid']
    if r['pub_mssql_sys_type'] is not None:
      base_to_name[r['pub_mssql_sys_type']] = r['pub_name']
  return base_to_name, name_to_guid


def _resolve_type_name(base_to_name: dict[str, str], sys_type: str,
                       max_length: int | None, precision: int | None,
                       scale: int | None, is_identity: bool) -> str:
  """Resolves a sys.columns type description to a primitives_types
  pub_name. Handles the cases that aren't 1:1 lookups: identity, decimal
  precision/scale variants, and nvarchar(MAX) -> TEXT."""
  st = sys_type.lower()
  if st == 'bigint' and is_identity:
    return 'INT64_IDENTITY'
  if st in ('decimal', 'numeric'):
    if precision == 19 and scale == 5:
      return 'DECIMAL_19_5'
    if precision == 28 and scale == 12:
      return 'DECIMAL_28_12'
    if precision == 38 and scale == 18:
      return 'DECIMAL_38_18'
    raise ValueError('unsupported decimal precision/scale: (%s,%s)' % (precision, scale))
  if st == 'nvarchar' and max_length == -1:
    return 'TEXT'
  if st == 'varbinary' and max_length == -1:
    return 'BINARY'
  if st in base_to_name:
    return base_to_name[st]
  raise ValueError('unmapped sys_type: %s (no primitives_types row with matching pub_mssql_type)' % sys_type)


# Columns the install pipeline sets itself: ownership is injected into every
# row at register/merge time, the sealed flag is flipped by the seal phase,
# and the previous version is read from the manifest row being replaced.
# Never seed data. The installer carries them because it IS the kernel's
# install; a package file never does.
PIPELINE_COLUMNS = ('ref_package_guid', 'pub_is_sealed', 'pub_last_version')

# The tables populate derives from the live schema and the live code. The
# installer never embeds their rows: the DDL it emits IS the schema source,
# the package files carry the module rows, and populate regenerates both.
REFLECTED_TABLES = ('db_tables', 'db_columns', 'db_indexes',
                    'db_indexes_columns', 'db_constraints', 'db_constraints_columns',
                    'modules', 'modules_models', 'modules_models_fields',
                    'modules_functions', 'modules_dependencies')


def _excluded_from_seed(column_name: str) -> bool:
  """Seed-projection rule for db_columns.pub_exclude_element:
  priv_* timestamps come from column DEFAULT at MERGE time and the
  PIPELINE_COLUMNS are set by the install pipeline, so none is seed data.
  make_package and make_installer read the flag; populate sets it."""
  return column_name.startswith('priv_') or column_name in PIPELINE_COLUMNS


def _seed_order(tables: list[str], edges: list[tuple[str, str]]) -> dict[str, int]:
  """Install-order ordinal for the package export set, computed at make time
  (make_package): rank by FK dependency depth so a table sorts after every
  table it references, ties by schema.name. Self-references are ignored; a
  cycle between distinct tables has no valid install order and fails loud.
  Never stored, so it cannot go stale when a foreign key changes; it is not
  db_tables.pub_seed_element, the installer's authored seed set."""
  deps: dict[str, set[str]] = {t: set() for t in tables}
  for child, parent in edges:
    if child != parent:
      deps[child].add(parent)
  depth: dict[str, int] = {}

  def walk(t: str, path: tuple[str, ...]) -> int:
    if t in depth:
      return depth[t]
    if t in path:
      raise ValueError('FK cycle, no install order: %s' % ' -> '.join(path[path.index(t):] + (t,)))
    depth[t] = 1 + max((walk(p, path + (t,)) for p in deps[t]), default=0)
    return depth[t]

  for t in tables:
    walk(t, ())
  ranked = sorted(tables, key=lambda t: (depth[t], t))
  return {t: i + 1 for i, t in enumerate(ranked)}


async def _populate_tables(conn) -> dict[str, str]:
  # ORDER BY ensures alphabetical processing so alias assignment is
  # deterministic across runs against the same set of tables.
  rows = await _query_json(
    conn,
    """SELECT
         s.name AS pub_schema,
         t.name AS pub_name,
         CASE WHEN EXISTS (
           SELECT 1 FROM sys.extended_properties ep
           WHERE ep.class = 1 AND ep.major_id = t.object_id AND ep.minor_id = 0
             AND ep.name = 'microsoft_database_tools_support'
         ) THEN 1 ELSE 0 END AS sys_is_tool_support
       FROM sys.tables t
       JOIN sys.schemas s ON t.schema_id = s.schema_id
       ORDER BY s.name, t.name
       FOR JSON PATH"""
  )
  kept: list[dict] = []
  for r in rows:
    natural = '%s.%s' % (r['pub_schema'], r['pub_name'])
    if r['pub_schema'] not in (KERNEL_SCHEMA, MANIFEST_SCHEMA):
      print('  skipped %s: schema is not %s or %s' % (natural, KERNEL_SCHEMA, MANIFEST_SCHEMA))
    elif r['sys_is_tool_support']:
      print('  skipped %s: microsoft_database_tools_support' % natural)
    else:
      kept.append(r)
  rows = kept
  guids: dict[str, str] = {}
  # An alias is DECLARED once it exists: a table that has a row keeps its
  # alias, so a new table can never take an alias the stored queries,
  # procedures and constraint names already use. Only a table with no row
  # gets a generated one, unique against every alias already taken.
  existing = await _query_json(conn, 'SELECT [key_guid], [pub_alias] FROM %s FOR JSON PATH' % _kt('db_tables'))
  declared_aliases = {e['key_guid'].upper(): e['pub_alias'] for e in existing if e.get('pub_alias')}
  taken_aliases: set[str] = set(declared_aliases.values())
  for r in rows:
    natural = '%s.%s' % (r['pub_schema'], r['pub_name'])
    g = _guid('db_tables', natural)
    alias = declared_aliases.get(g)
    if alias is None:
      alias = _generate_alias(r['pub_name'], taken_aliases)
    taken_aliases.add(alias)
    await _merge(conn, 'db_tables', 'key_guid', {
      'key_guid': g,
      'ref_package_guid': KERNEL_GUID,
      'pub_name': r['pub_name'],
      'pub_schema': r['pub_schema'],
      'pub_alias': alias,
    })
    guids[natural] = g
  print('  tables: %d' % len(guids))
  return guids


async def _populate_columns(conn, table_guids: dict[str, str],
                            base_to_name: dict[str, str],
                            name_to_guid: dict[str, str]) -> dict[str, str]:
  rows = await _query_json(
    conn,
    """SELECT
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
       FOR JSON PATH, INCLUDE_NULL_VALUES"""
  )
  guids: dict[str, str] = {}
  # The ordinal is DECLARED (Aaron 2026-11-02: the query ordering, never the
  # current layout). A column row that exists keeps its pub_ordinal; the
  # catalog's column_id is taken only on a table with no declarations at all
  # (a fresh database after the installer, where physical = declared by
  # construction). A physical column with no row on a declared table is a
  # missing declaration: refused by name, the migration must declare it.
  # pub_exclude_element is set by the _excluded_from_seed rule, and a 1 a
  # migration authored on an existing row is kept (a column that is no seed
  # data by decision, not by name, e.g. a sequence position).
  declared_rows = await _query_json(
    conn, 'SELECT [key_guid], [ref_table_guid], [pub_ordinal], [pub_exclude_element] FROM %s FOR JSON PATH' % _kt('db_columns'))
  declared = {d['key_guid'].upper(): abs(d['pub_ordinal']) for d in declared_rows}
  declared_tables = {d['ref_table_guid'].upper() for d in declared_rows}
  excluded = {d['key_guid'].upper() for d in declared_rows if d['pub_exclude_element']}
  undeclared: list[str] = []
  await _park_ordinals(conn, 'db_columns')
  for r in rows:
    table_natural = '%s.%s' % (r['pub_schema'], r['pub_table'])
    table_guid = table_guids.get(table_natural)
    if not table_guid:
      continue
    column_guid = _guid('db_columns', '%s.%s' % (table_natural, r['pub_name']))
    if column_guid in declared:
      ordinal = declared[column_guid]
    elif table_guid.upper() in declared_tables:
      undeclared.append('%s.%s (physical column_id %d)' % (table_natural, r['pub_name'], r['pub_ordinal']))
      continue
    else:
      ordinal = r['pub_ordinal']
    type_name = _resolve_type_name(
      base_to_name, r['sys_type'], r['sys_max_length'], r['sys_precision'], r['sys_scale'], bool(r['sys_is_identity'])
    )
    type_guid = name_to_guid[type_name]
    max_length = None
    st = r['sys_type'].lower()
    if st in ('nvarchar', 'nchar') and r['sys_max_length'] != -1:
      max_length = r['sys_max_length'] // 2
    elif st in ('varchar', 'char', 'varbinary', 'binary') and r['sys_max_length'] != -1:
      max_length = r['sys_max_length']
    column_natural = '%s.%s.%s' % (r['pub_schema'], r['pub_table'], r['pub_name'])
    g = _guid('db_columns', column_natural)
    default_value = r['pub_default_value']
    if default_value and default_value.startswith('(') and default_value.endswith(')'):
      default_value = default_value[1:-1]
      if default_value.startswith('(') and default_value.endswith(')'):
        default_value = default_value[1:-1]
    await _merge(conn, 'db_columns', 'key_guid', {
      'key_guid': g,
      'ref_table_guid': table_guid,
      'ref_type_guid': type_guid,
      'ref_package_guid': KERNEL_GUID,
      'pub_name': r['pub_name'],
      'pub_ordinal': ordinal,
      'pub_is_nullable': int(bool(r['pub_is_nullable'])),
      'pub_default_value': default_value,
      'pub_max_length': max_length,
      'pub_exclude_element': int(_excluded_from_seed(r['pub_name']) or column_guid in excluded),
    })
    guids[column_natural] = g
  if undeclared:
    raise RuntimeError(
      'db_columns: %d physical column(s) have no declaration on a declared table; '
      'the migration that added them must declare their ordinal:\n%s'
      % (len(undeclared), '\n'.join('    ' + u for u in undeclared)))
  await _check_parked_ordinals(conn, 'db_columns')
  print('  columns: %d' % len(guids))
  return guids


async def _populate_indexes(conn, table_guids: dict[str, str]) -> dict[str, str]:
  rows = await _query_json(
    conn,
    """SELECT
         s.name AS pub_schema,
         t.name AS pub_table,
         i.name AS pub_name,
         i.is_unique AS pub_is_unique,
         CASE WHEN i.type = 1 THEN 1 ELSE 0 END AS pub_is_clustered
       FROM sys.indexes i
       JOIN sys.tables t ON i.object_id = t.object_id
       JOIN sys.schemas s ON t.schema_id = s.schema_id
       WHERE i.is_primary_key = 0
         AND i.is_unique_constraint = 0
         AND i.name IS NOT NULL
       FOR JSON PATH"""
  )
  guids: dict[str, str] = {}
  for r in rows:
    table_natural = '%s.%s' % (r['pub_schema'], r['pub_table'])
    table_guid = table_guids.get(table_natural)
    if not table_guid:
      continue
    natural = '%s.%s.%s' % (r['pub_schema'], r['pub_table'], r['pub_name'])
    g = _guid('db_indexes', natural)
    await _merge(conn, 'db_indexes', 'key_guid', {
      'key_guid': g,
      'ref_table_guid': table_guid,
      'ref_package_guid': KERNEL_GUID,
      'pub_name': r['pub_name'],
      'pub_is_unique': int(bool(r['pub_is_unique'])),
      'pub_is_clustered': int(bool(r['pub_is_clustered'])),
    })
    guids[natural] = g
  print('  indexes: %d' % len(guids))
  return guids


async def _populate_index_columns(conn, index_guids: dict[str, str], column_guids: dict[str, str]) -> int:
  rows = await _query_json(
    conn,
    """SELECT
         s.name AS pub_schema,
         t.name AS pub_table,
         i.name AS pub_index,
         c.name AS pub_column,
         ic.key_ordinal AS pub_ordinal
       FROM sys.index_columns ic
       JOIN sys.indexes i ON ic.object_id = i.object_id AND ic.index_id = i.index_id
       JOIN sys.tables t ON ic.object_id = t.object_id
       JOIN sys.schemas s ON t.schema_id = s.schema_id
       JOIN sys.columns c ON ic.object_id = c.object_id AND ic.column_id = c.column_id
       WHERE i.is_primary_key = 0
         AND i.is_unique_constraint = 0
         AND i.name IS NOT NULL
       FOR JSON PATH"""
  )
  count = 0
  for r in rows:
    index_natural = '%s.%s.%s' % (r['pub_schema'], r['pub_table'], r['pub_index'])
    column_natural = '%s.%s.%s' % (r['pub_schema'], r['pub_table'], r['pub_column'])
    index_guid = index_guids.get(index_natural)
    column_guid = column_guids.get(column_natural)
    if not (index_guid and column_guid):
      continue
    g = _guid('db_indexes_columns', '%s.%s' % (index_natural, r['pub_column']))
    await _merge(conn, 'db_indexes_columns', 'key_guid', {
      'key_guid': g,
      'ref_index_guid': index_guid,
      'ref_column_guid': column_guid,
      'ref_package_guid': KERNEL_GUID,
      'pub_ordinal': r['pub_ordinal'],
    })
    count += 1
  print('  index_columns: %d' % count)
  return count


async def _populate_constraints(conn, table_guids: dict[str, str]) -> dict[str, str]:
  enum_rows = await _query_json(
    conn,
    f"""SELECT e.pub_name, e.key_guid
       FROM {_kt('primitives_enums')} e
       JOIN {_kt('primitives_enums_types')} et ON e.ref_enum_type_guid = et.key_guid
       WHERE et.pub_name = 'constraint_kind'
       FOR JSON PATH"""
  )
  kind_guids = {r['pub_name']: r['key_guid'] for r in enum_rows}
  rows = await _query_json(
    conn,
    """SELECT
         s.name AS pub_schema,
         t.name AS pub_table,
         k.name AS pub_name,
         k.type_desc AS sys_kind,
         rs.name AS ref_schema,
         rt.name AS ref_table_name,
         k.delete_action AS pub_delete_disposition,
         k.is_clustered AS pub_is_clustered,
         k.definition AS pub_expression
       FROM (
         SELECT kc.object_id, kc.parent_object_id, kc.name, 'PRIMARY_KEY' AS type_desc, NULL AS referenced_object_id, NULL AS delete_action, CASE WHEN i.type = 1 THEN 1 ELSE 0 END AS is_clustered, NULL AS definition FROM sys.key_constraints kc JOIN sys.indexes i ON i.object_id = kc.parent_object_id AND i.index_id = kc.unique_index_id WHERE kc.type='PK'
         UNION ALL
         SELECT kc.object_id, kc.parent_object_id, kc.name, 'UNIQUE'      AS type_desc, NULL,                       NULL,                      CASE WHEN i.type = 1 THEN 1 ELSE 0 END, NULL FROM sys.key_constraints kc JOIN sys.indexes i ON i.object_id = kc.parent_object_id AND i.index_id = kc.unique_index_id WHERE kc.type='UQ'
         UNION ALL
         SELECT object_id, parent_object_id, name, 'FOREIGN_KEY' AS type_desc, referenced_object_id,       delete_referential_action, 0, NULL FROM sys.foreign_keys
         UNION ALL
         SELECT object_id, parent_object_id, name, 'CHECK'       AS type_desc, NULL,                       NULL,                      0, definition FROM sys.check_constraints
       ) k
       JOIN sys.tables t ON k.parent_object_id = t.object_id
       JOIN sys.schemas s ON t.schema_id = s.schema_id
       LEFT JOIN sys.tables rt ON k.referenced_object_id = rt.object_id
       LEFT JOIN sys.schemas rs ON rt.schema_id = rs.schema_id
       FOR JSON PATH, INCLUDE_NULL_VALUES"""
  )
  guids: dict[str, str] = {}
  for r in rows:
    table_natural = '%s.%s' % (r['pub_schema'], r['pub_table'])
    table_guid = table_guids.get(table_natural)
    if not table_guid:
      continue
    kind_guid = kind_guids.get(r['sys_kind'])
    if not kind_guid:
      continue
    ref_table_guid = None
    if r.get('ref_table_name'):
      ref_natural = '%s.%s' % (r['ref_schema'], r['ref_table_name'])
      ref_table_guid = table_guids.get(ref_natural)
    natural = '%s.%s.%s' % (r['pub_schema'], r['pub_table'], r['pub_name'])
    g = _guid('db_constraints', natural)
    await _merge(conn, 'db_constraints', 'key_guid', {
      'key_guid': g,
      'ref_table_guid': table_guid,
      'ref_kind_enum_guid': kind_guid,
      'ref_referenced_table_guid': ref_table_guid,
      'ref_package_guid': KERNEL_GUID,
      'pub_name': r['pub_name'],
      'pub_expression': r['pub_expression'],
      'pub_is_clustered': int(bool(r['pub_is_clustered'])),
      'pub_delete_disposition': r['pub_delete_disposition'],
    })
    guids[natural] = g
  print('  constraints: %d' % len(guids))
  return guids


async def _populate_constraint_columns(conn, constraint_guids: dict[str, str], column_guids: dict[str, str]) -> int:
  pk_uq_rows = await _query_json(
    conn,
    """SELECT
         s.name AS pub_schema,
         t.name AS pub_table,
         kc.name AS pub_constraint,
         c.name AS pub_column,
         ic.key_ordinal AS pub_ordinal
       FROM sys.key_constraints kc
       JOIN sys.tables t ON kc.parent_object_id = t.object_id
       JOIN sys.schemas s ON t.schema_id = s.schema_id
       JOIN sys.index_columns ic ON kc.parent_object_id = ic.object_id AND kc.unique_index_id = ic.index_id
       JOIN sys.columns c ON ic.object_id = c.object_id AND ic.column_id = c.column_id
       FOR JSON PATH"""
  )
  fk_rows = await _query_json(
    conn,
    """SELECT
         s.name AS pub_schema,
         t.name AS pub_table,
         fk.name AS pub_constraint,
         c.name AS pub_column,
         rs.name AS ref_schema,
         rt.name AS ref_table,
         rc.name AS ref_column,
         fkc.constraint_column_id AS pub_ordinal
       FROM sys.foreign_key_columns fkc
       JOIN sys.foreign_keys fk ON fkc.constraint_object_id = fk.object_id
       JOIN sys.tables t ON fk.parent_object_id = t.object_id
       JOIN sys.schemas s ON t.schema_id = s.schema_id
       JOIN sys.columns c ON fkc.parent_object_id = c.object_id AND fkc.parent_column_id = c.column_id
       JOIN sys.tables rt ON fk.referenced_object_id = rt.object_id
       JOIN sys.schemas rs ON rt.schema_id = rs.schema_id
       JOIN sys.columns rc ON fkc.referenced_object_id = rc.object_id AND fkc.referenced_column_id = rc.column_id
       FOR JSON PATH"""
  )
  count = 0
  await _park_ordinals(conn, 'db_constraints_columns')
  for r in pk_uq_rows:
    constraint_natural = '%s.%s.%s' % (r['pub_schema'], r['pub_table'], r['pub_constraint'])
    column_natural = '%s.%s.%s' % (r['pub_schema'], r['pub_table'], r['pub_column'])
    constraint_guid = constraint_guids.get(constraint_natural)
    column_guid = column_guids.get(column_natural)
    if not (constraint_guid and column_guid):
      continue
    g = _guid('db_constraints_columns',
              '%s.%s' % (constraint_natural, r['pub_column']))
    await _merge(conn, 'db_constraints_columns', 'key_guid', {
      'key_guid': g,
      'ref_constraint_guid': constraint_guid,
      'ref_column_guid': column_guid,
      'ref_referenced_column_guid': None,
      'ref_package_guid': KERNEL_GUID,
      'pub_ordinal': r['pub_ordinal'],
    })
    count += 1
  for r in fk_rows:
    constraint_natural = '%s.%s.%s' % (r['pub_schema'], r['pub_table'], r['pub_constraint'])
    column_natural = '%s.%s.%s' % (r['pub_schema'], r['pub_table'], r['pub_column'])
    ref_column_natural = '%s.%s.%s' % (r['ref_schema'], r['ref_table'], r['ref_column'])
    constraint_guid = constraint_guids.get(constraint_natural)
    column_guid = column_guids.get(column_natural)
    ref_column_guid = column_guids.get(ref_column_natural)
    if not (constraint_guid and column_guid and ref_column_guid):
      continue
    g = _guid('db_constraints_columns',
              '%s.%s' % (constraint_natural, r['pub_column']))
    await _merge(conn, 'db_constraints_columns', 'key_guid', {
      'key_guid': g,
      'ref_constraint_guid': constraint_guid,
      'ref_column_guid': column_guid,
      'ref_referenced_column_guid': ref_column_guid,
      'ref_package_guid': KERNEL_GUID,
      'pub_ordinal': r['pub_ordinal'],
    })
    count += 1
  await _check_parked_ordinals(conn, 'db_constraints_columns')
  print('  constraint_columns: %d' % count)
  return count


async def populate(conn) -> None:
  print('Populating db_* and modules_*...')
  base_to_name, name_to_guid = await _load_type_lookup(conn)
  table_guids = await _populate_tables(conn)
  column_guids = await _populate_columns(conn, table_guids, base_to_name, name_to_guid)
  index_guids = await _populate_indexes(conn, table_guids)
  await _populate_index_columns(conn, index_guids, column_guids)
  constraint_guids = await _populate_constraints(conn, table_guids)
  await _populate_constraint_columns(conn, constraint_guids, column_guids)
  await _populate_procedures(conn)
  await _populate_modules(conn, name_to_guid)
  print('Populate complete.')


async def _populate_procedures(conn) -> int:
  # Stored procedures are a schema object kind of their own: the body is the
  # definition as the catalog holds it; the builder renders it (see
  # _build_procedure), as the builders do for every other kind. Same schema
  # allowlist and tool-support skip as tables. Stamped CORE, not kernel:
  # procedures are core package data (they travel in core.json.gz and are
  # materialized on install), never bootstrap. populate is temporary and
  # this branch goes with it.
  rows = await _query_json(
    conn,
    """SELECT
         s.name AS pub_schema,
         p.name AS pub_name,
         OBJECT_DEFINITION(p.object_id) AS pub_body_mssql,
         CASE WHEN EXISTS (
           SELECT 1 FROM sys.extended_properties ep
           WHERE ep.class = 1 AND ep.major_id = p.object_id AND ep.minor_id = 0
             AND ep.name = 'microsoft_database_tools_support'
         ) THEN 1 ELSE 0 END AS sys_is_tool_support
       FROM sys.procedures p
       JOIN sys.schemas s ON p.schema_id = s.schema_id
       ORDER BY s.name, p.name
       FOR JSON PATH"""
  )
  n = 0
  for r in rows:
    natural = '%s.%s' % (r['pub_schema'], r['pub_name'])
    if r['pub_schema'] not in (KERNEL_SCHEMA, MANIFEST_SCHEMA):
      print('  skipped %s: schema is not %s or %s' % (natural, KERNEL_SCHEMA, MANIFEST_SCHEMA))
      continue
    if r['sys_is_tool_support']:
      print('  skipped %s: microsoft_database_tools_support' % natural)
      continue
    await _merge(conn, 'db_procedures', 'key_guid', {
      'key_guid': _guid('db_procedures', natural),
      'ref_package_guid': CORE_GUID,
      'pub_schema': r['pub_schema'],
      'pub_name': r['pub_name'],
      'pub_body_mssql': r['pub_body_mssql'],
    })
    n += 1
  print('  procedures: %d' % n)
  return n


# =============================================================================
# populate: modules
# =============================================================================
#
# Reflects server/kernel and server/core by AST (no import) into the
# modules_* cluster: every class that descends from BaseModule,
# BaseProvider or BaseWorker, the abstract bases and the composed providers
# (*Provider classes that stand alone) included, plus the kernel SERVICES:
# the files at the server root and main.py (LifecycleManager, ModuleManager,
# Lifespan, Helpers, Main), which
# exist before and around the modules, are listed with role SERVICE and
# never loaded as modules. Rules:
#   - A function is recorded ONCE, on the class that declares it. A subclass
#     method of the same name is an implementation of that contract, not a
#     new row; its signature must match or populate fails loud.
#   - Option B typing: a function takes ONE input model (its parameters as
#     fields) and returns ONE output model (one field: value / items / item).
#     `void` is the empty model. Models are shared by shape, one row per
#     shape; an input is named by its field names, an output by its type.
#   - An annotation the type graph cannot express (dict, Any, tuple, a type
#     object, a live handle) is recorded as JSON_DOC with a DEFECT note on the
#     function row. Those are the evolution backlog.
#   - Edges: REQUIRES per get_module() call and per constructor parameter
#     annotated with a reflected class; INHERITS per base class.
#   - Ownership follows the folder: server/kernel -> kernel, server/core ->
#     core. A shared model belongs to the first package that used it (kernel
#     is walked first, so core never owns a model the kernel references).
# Idempotent via MERGE on deterministic key_guid, like the schema passes.
# Stale rows are not deleted, also like the schema passes.
# =============================================================================

_PY_TO_TYPE = {'str': 'STRING', 'int': 'INT32', 'bool': 'BOOL', 'float': 'FLOAT64', 'bytes': 'BINARY', 'UUID': 'UUID'}
_UNTYPED_NAMES = {'dict', 'Any', 'tuple', 'IntEnum', 'T', 'type', 'BaseModule', 'BaseDatabaseTransactionProvider',
                  'FastAPI', 'Request', 'Response', 'JSONResponse', 'Exception'}   # live handles of the process root and lifespan: DEFECT placeholders
_COLLECTION_NAMES = {'list', 'set', 'Iterable'}
_RECORD_MODELS = {'DBRequest': 'db_request'}   # + every Pydantic BaseModel class, registered at reflection
_RECORD_MODEL_BASE = 'BaseModel'
_ROOT_BASES = ('BaseModule', 'BaseProvider', 'BaseWorker')


class _Slot:
  """One typed slot: primitive or model, nullable, collection; the source
  annotation text is kept when the slot is a DEFECT placeholder."""
  def __init__(self, kind: str, target: str, nullable: bool = False, collection: bool = False, note: str | None = None):
    self.kind, self.target, self.nullable, self.collection, self.note = kind, target, nullable, collection, note

  def shape(self):
    return (self.kind, self.target, self.nullable, self.collection)


class _Field:
  def __init__(self, name: str, slot: _Slot, default: str | None = None):
    self.name, self.slot, self.default = name, slot, default

  def shape(self):
    return (self.name,) + self.slot.shape() + (self.default,)


def _parse_annotation(node) -> _Slot | None:
  """Annotation AST -> _Slot, or None for void."""
  if node is None or (isinstance(node, ast.Constant) and node.value is None):
    return None
  if isinstance(node, ast.Constant) and isinstance(node.value, str):
    return _parse_annotation(ast.Name(id=node.value))
  if isinstance(node, ast.Name):
    if node.id in _PY_TO_TYPE:
      return _Slot('type', _PY_TO_TYPE[node.id])
    if node.id in _RECORD_MODELS:
      return _Slot('model', _RECORD_MODELS[node.id])
    if node.id in _UNTYPED_NAMES:
      return _Slot('type', 'JSON_DOC', note=node.id)
    raise ValueError('unmapped annotation name %s' % node.id)
  if isinstance(node, ast.BinOp) and isinstance(node.op, ast.BitOr):
    for other, none in ((node.left, node.right), (node.right, node.left)):
      if isinstance(none, ast.Constant) and none.value is None:
        slot = _parse_annotation(other)
        slot.nullable = True
        return slot
    raise ValueError('union without None: %s' % ast.unparse(node))
  if isinstance(node, ast.Attribute) and isinstance(node.value, ast.Name) and node.value.id == 'uuid' and node.attr == 'UUID':
    return _Slot('type', 'UUID')   # uuid.UUID is the registry's UUID primitive
  if isinstance(node, ast.Subscript) and isinstance(node.value, ast.Name):
    if node.value.id in _COLLECTION_NAMES:
      inner = _parse_annotation(node.slice)
      if inner.collection:
        raise ValueError('nested collection: %s' % ast.unparse(node))
      inner.collection = True
      return inner
    if node.value.id in ('dict', 'Dict', 'type', 'Type'):
      return _Slot('type', 'JSON_DOC', note=ast.unparse(node))
  raise ValueError('unmapped annotation %s' % ast.unparse(node))


def _default_literal(node) -> str | None:
  if node is None or (isinstance(node, ast.Constant) and node.value is None):
    return None
  if isinstance(node, ast.Constant):
    return str(node.value)
  raise ValueError('non-constant default %s' % ast.unparse(node))


class _ModuleGraph:
  """The reflected rows before they are merged."""
  def __init__(self):
    self.classes: dict[str, dict] = {}     # name -> {owner, path, bases, abstract, node}
    self.order: list[str] = []
    self.models: dict[str, dict] = {}      # name -> {owner, fields, notes}
    self.by_shape: dict[tuple, str] = {}
    self.functions: list[dict] = []
    self.edges: set[tuple[str, str, str]] = set()   # (module, dependency, kind)
    self.violations: list[str] = []
    self.add_model('void', KERNEL_GUID, [], 'The empty model: a function with no parameters takes it, a function that returns nothing returns it.')
    self.add_model('db_request', KERNEL_GUID, [
      _Field('op', _Slot('type', 'STRING')),
      _Field('params', _Slot('type', 'JSON_DOC', note='dict')),
      _Field('context', _Slot('model', 'security_context')),
    ], 'DBRequest (dataclass): the named-operation request DatabaseOperationsModule dispatches, under a security context.')

  def add_model(self, name: str, owner: str, fields: list, notes: str | None = None) -> str:
    if name in self.models:
      raise ValueError('module model name collision: %s' % name)
    self.models[name] = {'owner': owner, 'fields': fields, 'notes': notes}
    self.by_shape.setdefault(tuple(f.shape() for f in fields), name)
    return name

  def model_for(self, fields: list, suffix: str, owner: str) -> str:
    shape = tuple(f.shape() for f in fields)
    if shape in self.by_shape:
      return self.by_shape[shape]
    if suffix == 'input':
      name = '_'.join(f.name for f in fields) + '_input'
    else:
      f = fields[0]
      name = (f.slot.target.lower()
              + ('_nullable' if f.slot.nullable else '') + ('_elements' if f.slot.collection else '') + '_output')
    return self.add_model(name, owner, fields)

  def ancestors(self, name: str) -> list[str]:
    out, pending = [], list(self.classes[name]['bases'])
    while pending:
      b = pending.pop(0)
      if b in self.classes and b not in out:
        out.append(b)
        pending.extend(self.classes[b]['bases'])
    return out

  def root(self, name: str) -> str | None:
    if name in _ROOT_BASES:
      return name
    for a in self.ancestors(name):
      if a in _ROOT_BASES:
        return a
    return None


def _module_role(graph: _ModuleGraph, name: str) -> str | None:
  """MEP slot: Operations / Maintenance / Interface -> MANAGER; Execution /
  Management -> EXECUTOR; providers -> PROVIDER; workers -> WORKER; the
  files at the server root and main.py -> SERVICE. The standalone modules
  (configuration, enum, environment, logging) are managers. BaseModule
  itself is the base of every slot and has none."""
  if _is_service(graph, name):
    return 'SERVICE'
  root = graph.root(name)
  if root == 'BaseProvider' or (root is None and name.endswith('Provider')):
    return 'PROVIDER'
  if root == 'BaseWorker':
    return 'WORKER'
  if name == 'BaseModule':
    return None
  if name.endswith('ExecutionModule') or name.endswith('ManagementModule'):
    return 'EXECUTOR'
  if _is_single_module_component(graph, name):
    return 'PRIMITIVE'   # a single-module component: its own interface, no executor (Aaron 2026-11-03)
  return 'MANAGER'


def _is_single_module_component(graph: _ModuleGraph, name: str) -> bool:
  component = _component_of(graph, name)
  return sum(1 for n in graph.order if _component_of(graph, n) == component) == 1


# Component derivation (Aaron 2026-11-03: "there is no specific terminology mapping for a module name, but since this is
# the only current implementation the rule is sufficient"). Components are hand-authored rows in components;
# this rule only names which row a module belongs to, and populate refuses a module whose component has no row.
#   server root, main.py, the root bases in server/kernel/__init__.py  -> Server (the tier beside the packages)
#   <x>_(maintenance|management)_module.py                              -> <X>Maintenance  (the privileged composition)
#   <x>_<role>_module.py with a sibling <x>_execution_module.py        -> <X>
#   any other *_module.py (no executor)                                -> its own stem   (a single-module component)
#   <x>_execution_providers/*                                          -> <X>, or <X>Maintenance when the class name carries Management
def _component_of(graph: _ModuleGraph, name: str) -> str:
  path = graph.classes[name]['path']
  if path == 'main.py' or path.count('/') == 1 or path.endswith('/__init__.py') and path.count('/') == 2:
    return 'Server'
  parts = path.split('/')
  if len(parts) == 3 and parts[2].endswith('_module.py'):
    stem = parts[2][:-len('_module.py')]
    tokens = stem.split('_')
    if tokens[-1] in ('maintenance', 'management'):
      return snake_to_pascal('_'.join(tokens[:-1])) + 'Maintenance'
    first = '_'.join(tokens[:-1]) if len(tokens) > 1 and tokens[-1] in ('operations', 'execution', 'interface') else stem
    sibling = '%s/%s/%s_execution_module.py' % (parts[0], parts[1], first)
    if any(c['path'] == sibling for c in graph.classes.values()):
      return snake_to_pascal(first)
    return snake_to_pascal(stem)
  if len(parts) >= 4 and parts[2].endswith('_execution_providers'):
    x = snake_to_pascal(parts[2][:-len('_execution_providers')])
    return x + 'Maintenance' if 'Management' in name else x
  raise ValueError('%s: no component rule for %s' % (name, path))


def _classify_edges(graph: _ModuleGraph) -> list[str]:
  """Re-kind the reflected REQUIRES edges: an edge from a module of the privileged composition <X>Maintenance to a row of
  the SAME role in <X> is EXTENDS (Aaron 2026-11-03: each composed module depends on its concrete pair). Returns the
  edges that violate the matrix: a cross-component REQUIRES whose target is not a Manager (one way in)."""
  violations = []
  for (m, d, kind) in sorted(graph.edges):
    if kind != 'REQUIRES':
      continue
    cm, cd = _component_of(graph, m), _component_of(graph, d)
    rm, rd = _module_role(graph, m), _module_role(graph, d)
    if cm == cd + 'Maintenance' and rm == rd:
      # the privileged composition: a module of <X>Maintenance over its concrete pair of the same role in <X>
      graph.edges.discard((m, d, kind)); graph.edges.add((m, d, 'EXTENDS'))
    elif cm != cd and rd not in ('MANAGER', 'PRIMITIVE'):
      violations.append('%s (%s, %s) -> %s (%s, %s)' % (m, cm, rm, d, cd, rd))
  return violations


def _component_edges(graph: _ModuleGraph) -> set[tuple[str, str, str]]:
  """The component-level dependencies DERIVED from the module edges: (component, dependency, kind), REQUIRES or EXTENDS,
  INHERITS excluded (a base class is a contract, not a dependency). The rows in components_dependencies are
  hand-authored; populate reports any difference (the risk edge Aaron accepted 2026-11-03)."""
  out = set()
  for (m, d, kind) in graph.edges:
    if kind == 'INHERITS':
      continue
    cm, cd = _component_of(graph, m), _component_of(graph, d)
    if cm != cd:
      out.add((cm, cd, kind))
  return out


def _is_service(graph: _ModuleGraph, name: str) -> bool:
  """A kernel service: a module at the server root (server/*.py) or the
  process entry main.py; a file with no class is listed under the identity
  its filename gives it (Aaron 2026-11-03: the C vs C++ distinction)."""
  path = graph.classes[name]['path']
  return path == 'main.py' or (path.startswith('server/') and path.count('/') == 1)


def _is_root_file(root: str, path: str) -> bool:
  rel = os.path.relpath(path, root).replace(os.sep, '/')
  return rel == 'main.py' or (rel.startswith('server/') and rel.count('/') == 1)


def _collect_classes(graph: _ModuleGraph, root: str, pkg: str, owner: str) -> None:
  folder = os.path.join(root, 'server', pkg)
  files = [os.path.join(folder, '__init__.py')]
  if pkg == 'kernel':
    # The kernel services live beside the packages, at the server root, and
    # the process entry main.py beside server/. Every file counts, class or not.
    server = os.path.join(root, 'server')
    files += [os.path.join(root, 'main.py')]
    files += [os.path.join(server, f) for f in sorted(os.listdir(server)) if f.endswith('.py') and f != '__init__.py']
  files += [os.path.join(folder, f) for f in sorted(os.listdir(folder)) if f.endswith('_module.py')]
  for sub in sorted(os.listdir(folder)):
    subdir = os.path.join(folder, sub)
    if os.path.isdir(subdir) and sub.endswith('_providers'):
      files.append(os.path.join(subdir, '__init__.py'))
      # every file in a providers folder counts (a registry beside the channels is a module too), class or not
      files += [os.path.join(subdir, f) for f in sorted(os.listdir(subdir)) if f.endswith('.py') and f != '__init__.py']
  for path in files:
    with open(path, encoding='utf-8') as fh:
      tree = ast.parse(fh.read())
    class_defs = [n for n in tree.body if isinstance(n, ast.ClassDef)]
    if not class_defs and _is_root_file(root, path):
      # A module file with no class takes its class identity from the filename;
      # its module-level functions are its callable surface.
      stem = os.path.splitext(os.path.basename(path))[0]
      body = [n for n in tree.body if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))]
      class_defs = [ast.ClassDef(name=snake_to_pascal(stem), bases=[], keywords=[], body=body, decorator_list=[])]
    for cls in class_defs:
      bases = [b.id for b in cls.bases if isinstance(b, ast.Name)]
      abstract = 'ABC' in bases or any(
        isinstance(fn, (ast.FunctionDef, ast.AsyncFunctionDef)) and any(isinstance(d, ast.Name) and d.id == 'abstractmethod' for d in fn.decorator_list)
        for fn in cls.body)
      graph.classes[cls.name] = {'owner': owner, 'path': os.path.relpath(path, root).replace(os.sep, '/'),
                                 'bases': bases, 'abstract': abstract, 'node': cls}
      graph.order.append(cls.name)


def _signature(graph: _ModuleGraph, cls_name: str, fn, owner: str) -> tuple[str, str, str | None]:
  """(input model, output model, defect note) of one function."""
  notes, fields = [], []
  args = fn.args
  positional = args.posonlyargs + args.args
  defaults = [None] * (len(positional) - len(args.defaults)) + list(args.defaults)
  for a, d in list(zip(positional, defaults)) + list(zip(args.kwonlyargs, args.kw_defaults)):
    if a.arg == 'self':
      continue
    if a.annotation is None:
      raise ValueError('%s.%s: parameter %s has no annotation' % (cls_name, fn.name, a.arg))
    slot = _parse_annotation(a.annotation)
    if slot.note:
      notes.append('param %s: %s' % (a.arg, ast.unparse(a.annotation)))
    fields.append(_Field(a.arg, slot, _default_literal(d)))
  if args.vararg is not None:
    raise ValueError('%s.%s: *args is not representable' % (cls_name, fn.name))
  if args.kwarg is not None:
    slot = _parse_annotation(args.kwarg.annotation)
    notes.append('param **%s: %s' % (args.kwarg.arg, ast.unparse(args.kwarg.annotation)))
    fields.append(_Field(args.kwarg.arg, slot))
  input_model = 'void' if not fields else graph.model_for(fields, 'input', owner)
  ret = _parse_annotation(fn.returns)
  if ret is None:
    output_model = 'void'
  else:
    if ret.note:
      notes.append('return: %s' % ast.unparse(fn.returns))
    field_name = 'elements' if ret.collection else 'element'
    output_model = graph.model_for([_Field(field_name, ret)], 'output', owner)
  return input_model, output_model, ('DEFECT untyped: ' + '; '.join(notes)) if notes else None


def _register_record_models(graph: _ModuleGraph) -> None:
  """A Pydantic model class in a module file is a record model: a row in
  modules_models with one field per annotated attribute, named
  pascal_to_snake(class). Names register first so a model may reference a
  model defined later; the classes leave the module family afterwards."""
  records = [n for n in graph.order if _RECORD_MODEL_BASE in graph.classes[n]['bases']]
  for name in records:
    _RECORD_MODELS[name] = pascal_to_snake(name)
  for name in records:
    info = graph.classes[name]
    fields = []
    for node in info['node'].body:
      if not isinstance(node, ast.AnnAssign) or not isinstance(node.target, ast.Name):
        continue
      slot = _parse_annotation(node.annotation)
      if slot is None:
        raise ValueError('%s.%s: a model field cannot be None-typed' % (name, node.target.id))
      fields.append(_Field(node.target.id, slot, _default_literal(node.value)))
    graph.add_model(_RECORD_MODELS[name], info['owner'], fields,
                    '%s (pydantic): %s' % (name, info['path']))
    del graph.classes[name]
    graph.order.remove(name)


def _reflect_modules(root: str) -> _ModuleGraph:
  graph = _ModuleGraph()
  _collect_classes(graph, root, 'kernel', KERNEL_GUID)
  _collect_classes(graph, root, 'core', CORE_GUID)
  _register_record_models(graph)
  unreflected = sorted({f.slot.target for m in graph.models.values() for f in m['fields'] if f.slot.kind == 'model'} - set(graph.models))
  if unreflected:
    raise ValueError('model field(s) reference model(s) the tree does not define: %s' % ', '.join(unreflected))
  # keep only the module family: the three roots and everything under them,
  # plus the kernel services
  for name in list(graph.order):
    if graph.root(name) is None and not name.endswith('Provider') and not _is_service(graph, name):   # composed providers stand alone
      del graph.classes[name]
      graph.order.remove(name)
  declared: dict[str, dict[str, tuple]] = {}   # class -> {function: (input, output)}
  for name in graph.order:
    info = graph.classes[name]
    cls, owner = info['node'], info['owner']
    inherited: dict[str, tuple] = {}
    for a in reversed(graph.ancestors(name)):
      inherited.update(declared.get(a, {}))
    declared[name] = {}
    for fn in cls.body:
      if not isinstance(fn, (ast.FunctionDef, ast.AsyncFunctionDef)) or fn.name.startswith('_'):
        continue
      input_model, output_model, note = _signature(graph, name, fn, owner)
      if fn.name in inherited:
        if inherited[fn.name] != (input_model, output_model):
          raise ValueError('%s.%s overrides %s with a different signature' % (name, fn.name, inherited[fn.name]))
        continue   # an implementation of the inherited contract, not a new row
      declared[name][fn.name] = (input_model, output_model)
      graph.functions.append({'module': name, 'name': fn.name, 'is_async': isinstance(fn, ast.AsyncFunctionDef),
                              'input': input_model, 'output': output_model, 'owner': owner, 'notes': note})
    for node in ast.walk(cls):
      if (isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr == 'get_module'
          and node.args and isinstance(node.args[0], ast.Name)):
        graph.edges.add((name, node.args[0].id, 'REQUIRES'))
    for fn in cls.body:
      if isinstance(fn, ast.FunctionDef) and fn.name == '__init__':
        for a in fn.args.args:
          if isinstance(a.annotation, ast.Name) and a.annotation.id in graph.classes:
            graph.edges.add((name, a.annotation.id, 'REQUIRES'))
    for b in info['bases']:
      if b in graph.classes:
        graph.edges.add((name, b, 'INHERITS'))
  for (m, d, _) in graph.edges:
    if d not in graph.classes:
      raise ValueError('%s depends on %s, which is not a reflected module' % (m, d))
  graph.violations = _classify_edges(graph)
  return graph


async def _enum_lookup(conn, enum_type: str) -> dict[str, str]:
  rows = await _query_json(
    conn,
    f"""SELECT e.pub_name, e.key_guid
       FROM {_kt('primitives_enums')} e
       JOIN {_kt('primitives_enums_types')} et ON e.ref_enum_type_guid = et.key_guid
       WHERE et.pub_name = ?
       FOR JSON PATH""",
    (enum_type,)
  )
  return {r['pub_name']: r['key_guid'] for r in rows}


async def _populate_modules(conn, name_to_guid: dict[str, str]) -> None:
  root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
  graph = _reflect_modules(root)
  roles = await _enum_lookup(conn, 'module_role')
  kinds = await _enum_lookup(conn, 'module_dependency_kind')
  module_guids = {n: _guid('modules', n) for n in graph.order}
  model_guids = {n: _guid('modules_models', n) for n in graph.models}
  # Components are hand-authored rows; a module whose component has no row is refused (whitelist).
  component_rows = await _query_json(conn, 'SELECT [key_guid], [pub_name] FROM %s FOR JSON PATH' % _kt('components'))
  component_guids = {r['pub_name']: r['key_guid'].upper() for r in component_rows}
  missing = sorted({_component_of(graph, n) for n in graph.order} - set(component_guids))
  if missing:
    raise RuntimeError('components: no row for component(s) %s; the migration must declare them' % ', '.join(missing))
  for name in graph.order:
    info = graph.classes[name]
    role = _module_role(graph, name)
    await _merge(conn, 'modules', 'key_guid', {
      'key_guid': module_guids[name],
      'ref_component_guid': component_guids[_component_of(graph, name)],
      'ref_role_enum_guid': roles[role] if role else None,
      'ref_package_guid': info['owner'],
      'pub_name': name,
      'pub_is_abstract': int(info['abstract']),
      'pub_notes': info['path'],
    })
  print('  modules: %d' % len(graph.order))
  for name, m in graph.models.items():
    await _merge(conn, 'modules_models', 'key_guid', {
      'key_guid': model_guids[name],
      'ref_package_guid': m['owner'],
      'pub_name': name,
      'pub_notes': m['notes'],
    })
  print('  module models: %d' % len(graph.models))
  count = 0
  await _park_ordinals(conn, 'modules_models_fields')
  for name, m in graph.models.items():
    for ordinal, f in enumerate(m['fields'], 1):
      await _merge(conn, 'modules_models_fields', 'key_guid', {
        'key_guid': _guid('modules_models_fields', '%s.%s' % (name, f.name)),
        'ref_model_guid': model_guids[name],
        'ref_type_guid': name_to_guid[f.slot.target] if f.slot.kind == 'type' else None,
        'ref_type_model_guid': model_guids[f.slot.target] if f.slot.kind == 'model' else None,
        'ref_package_guid': m['owner'],
        'pub_name': f.name,
        'pub_ordinal': ordinal,
        'pub_is_nullable': int(f.slot.nullable),
        'pub_is_collection': int(f.slot.collection),
        'pub_default_value': f.default,
        'pub_max_length': None,
      })
      count += 1
  await _check_parked_ordinals(conn, 'modules_models_fields')
  print('  module model fields: %d' % count)
  for f in graph.functions:
    await _merge(conn, 'modules_functions', 'key_guid', {
      'key_guid': _guid('modules_functions', '%s.%s' % (f['module'], f['name'])),
      'ref_module_guid': module_guids[f['module']],
      'ref_input_model_guid': model_guids[f['input']],
      'ref_output_model_guid': model_guids[f['output']],
      'ref_package_guid': f['owner'],
      'pub_name': f['name'],
      'pub_is_async': int(f['is_async']),
      'pub_notes': f['notes'],
    })
  print('  module functions: %d' % len(graph.functions))
  for (m, d, kind) in sorted(graph.edges):
    await _merge(conn, 'modules_dependencies', 'key_guid', {
      'key_guid': _guid('modules_dependencies', '%s.%s' % (m, d)),
      'ref_module_guid': module_guids[m],
      'ref_dependency_guid': module_guids[d],
      'ref_kind_enum_guid': kinds[kind],
      'ref_package_guid': graph.classes[m]['owner'],
    })
  print('  module dependencies: %d' % len(graph.edges))
  for v in graph.violations:
    print('  DEFECT matrix: %s reaches a non-Manager of another component' % v)
  # The risk edge (Aaron 2026-11-03): component-level dependency rows are hand-authored and restate the module edges;
  # derive them here and report every difference, both ways. Nothing enforces agreement until the GUI writes both.
  declared_rows = await _query_json(conn,
    'SELECT c.[pub_name] AS [component], d.[pub_name] AS [dependency], k.[pub_name] AS [kind] FROM %s cd '
    'JOIN %s c ON cd.[ref_component_guid] = c.[key_guid] JOIN %s d ON cd.[ref_dependency_guid] = d.[key_guid] '
    'JOIN %s k ON cd.[ref_kind_enum_guid] = k.[key_guid] FOR JSON PATH'
    % (_kt('components_dependencies'), _kt('components'), _kt('components'), _kt('primitives_enums')))
  declared = {(r['component'], r['dependency'], r['kind']) for r in declared_rows}
  derived = _component_edges(graph)
  for e in sorted(derived - declared):
    print('  DRIFT component edge derived from the modules but not declared: %s %s %s' % e)
  for e in sorted(declared - derived):
    print('  DRIFT component edge declared but no module edge supports it: %s %s %s' % e)
  print('  component dependencies: %d declared, %d derived' % (len(declared), len(derived)))


# =============================================================================
# make_installer
# =============================================================================

async def _read_table_projection(conn, table_name: str, package_guid: str | tuple[str, ...] | None = None) -> tuple[str, list[str], list[dict]]:
  """Reads a table's projected columns (filtering pub_exclude_element = 1)
  and returns (schema, column_names, rows). The projection is sourced from
  db_columns, the same way make_package does it; this keeps
  the installer's seed builders consistent with the install seed format.

  The projection always carries the PIPELINE_COLUMNS: the installer embeds
  them, make_package strips them.
  package_guid: return only the rows that package (or those packages) own.

  Sort: key_guid (the clustered key), the same for every table."""
  table_row = await _query_json(
    conn,
    f"SELECT key_guid, pub_schema FROM {_kt('db_tables')} WHERE pub_name = ? FOR JSON PATH",
    (table_name,)
  )
  if not table_row:
    raise ValueError('table %s not found in db_tables' % table_name)
  table_guid = table_row[0]['key_guid']
  schema = table_row[0]['pub_schema']

  columns = await _read_seed_column_projection(conn, table_guid, keep=PIPELINE_COLUMNS)
  if not columns:
    return (schema, [], [])

  where: list[str] = []
  params: list = []
  if package_guid and 'ref_package_guid' in columns:
    owners = (package_guid,) if isinstance(package_guid, str) else tuple(package_guid)
    where.append('ref_package_guid IN (%s)' % ', '.join('?' * len(owners)))
    params.extend(owners)
  # Clustered key order: no sort, deterministic, not for human reading.
  order_by = 'key_guid'
  select_list = ', '.join(columns)
  sql = (
    'SELECT %s FROM %s%s ORDER BY %s '
    'FOR JSON PATH, INCLUDE_NULL_VALUES'
  ) % (select_list, _qt(schema, table_name), ' WHERE ' + ' AND '.join(where) if where else '', order_by)
  rows = await _query_json(conn, sql, tuple(params))
  return (schema, columns, rows)


async def _read_schema(conn) -> dict:
  tables = await _query_json(
    conn,
    f"""SELECT key_guid, ref_package_guid, pub_name, pub_schema, pub_alias
       FROM {_kt('db_tables')}
       ORDER BY pub_schema, pub_name
       FOR JSON PATH, INCLUDE_NULL_VALUES"""
  )
  columns = await _query_json(
    conn,
    f"""SELECT c.key_guid, c.ref_table_guid, c.pub_name, c.pub_ordinal,
              c.pub_is_nullable, c.pub_default_value, c.pub_max_length,
              t.pub_mssql_type, t.pub_default_length, t.pub_name AS type_name,
              t.pub_emits_length
       FROM {_kt('db_columns')} c
       JOIN {_kt('primitives_types')} t ON c.ref_type_guid = t.key_guid
       ORDER BY c.ref_table_guid, c.pub_ordinal
       FOR JSON PATH, INCLUDE_NULL_VALUES"""
  )
  indexes = await _query_json(
    conn,
    f"""SELECT key_guid, ref_table_guid, pub_name, pub_is_unique, pub_is_clustered
       FROM {_kt('db_indexes')}
       ORDER BY ref_table_guid, pub_name
       FOR JSON PATH"""
  )
  index_columns = await _query_json(
    conn,
    f"""SELECT ic.ref_index_guid, ic.pub_ordinal, c.pub_name AS column_name
       FROM {_kt('db_indexes_columns')} ic
       JOIN {_kt('db_columns')} c ON ic.ref_column_guid = c.key_guid
       ORDER BY ic.ref_index_guid, ic.pub_ordinal
       FOR JSON PATH"""
  )
  constraints = await _query_json(
    conn,
    f"""SELECT cn.key_guid, cn.ref_table_guid, cn.ref_referenced_table_guid,
              cn.pub_name, cn.pub_expression, cn.pub_is_clustered, cn.pub_delete_disposition,
              e.pub_name AS kind_name
       FROM {_kt('db_constraints')} cn
       JOIN {_kt('primitives_enums')} e ON cn.ref_kind_enum_guid = e.key_guid
       ORDER BY cn.ref_table_guid, e.pub_value, cn.pub_name
       FOR JSON PATH, INCLUDE_NULL_VALUES"""
  )
  constraint_columns = await _query_json(
    conn,
    f"""SELECT cc.ref_constraint_guid, cc.pub_ordinal,
              c.pub_name AS column_name,
              rc.pub_name AS ref_column_name
       FROM {_kt('db_constraints_columns')} cc
       JOIN {_kt('db_columns')} c ON cc.ref_column_guid = c.key_guid
       LEFT JOIN {_kt('db_columns')} rc ON cc.ref_referenced_column_guid = rc.key_guid
       ORDER BY cc.ref_constraint_guid, cc.pub_ordinal
       FOR JSON PATH, INCLUDE_NULL_VALUES"""
  )
  procedures = await _query_json(
    conn,
    f"""SELECT key_guid, ref_package_guid, pub_schema, pub_name, pub_body_mssql
       FROM {_kt('db_procedures')}
       ORDER BY pub_schema, pub_name
       FOR JSON PATH"""
  )
  return {
    'tables': tables,
    'columns': columns,
    'indexes': indexes,
    'index_columns': index_columns,
    'constraints': constraints,
    'constraint_columns': constraint_columns,
    'procedures': procedures,
  }


_PROCEDURE_HEADER = re.compile(r'^\s*CREATE\s+(?:OR\s+ALTER\s+)?PROC(?:EDURE)?\b', re.IGNORECASE)


def _build_procedure_body(proc: dict) -> str:
  """Render the stored definition as the scripts re-apply it: LF line endings,
  nothing before the CREATE line (the catalog keeps any comment that shared
  the batch), CREATE OR ALTER PROCEDURE as the header (the catalog blanks
  OR ALTER out), so every emission is idempotent."""
  # Every CR goes, not just CRLF pairs: a body that was once written through a
  # text-mode file carries CR CR LF per line, and a CR is never meaningful here.
  lines = proc['pub_body_mssql'].replace('\r', '').split('\n')
  start = next((i for i, line in enumerate(lines) if _PROCEDURE_HEADER.match(line)), None)
  if start is None:
    raise ValueError('%s.%s: definition has no CREATE PROCEDURE line' % (proc['pub_schema'], proc['pub_name']))
  body = '\n'.join(line.rstrip() for line in lines[start:]).strip()
  return _PROCEDURE_HEADER.sub('CREATE OR ALTER PROCEDURE', body, count=1)


def _build_procedure(proc: dict) -> str:
  # One batch per procedure; the section opens with one GO so the first body
  # starts a batch too.
  return '%s\nGO' % _build_procedure_body(proc)


def _column_ddl(col: dict) -> str:
  ctype = col['pub_mssql_type']
  if col.get('pub_emits_length'):
    length = col.get('pub_max_length') or col.get('pub_default_length')
    if length is None:
      raise ValueError(
        'column %s has type %s which emits length but no length value (pub_max_length or pub_default_length)'
        % (col['pub_name'], col['type_name'])
      )
    ctype = '%s(%d)' % (ctype, length)
  parts = ['[%s]' % col['pub_name'], ctype]
  default_value = col.get('pub_default_value')
  if default_value:
    parts.append('DEFAULT (%s)' % _upper_sql_functions(default_value))
  if col.get('pub_is_nullable'):
    parts.append('NULL')
  else:
    parts.append('NOT NULL')
  return ' '.join(parts)


def _build_create_table(table: dict, columns: list[dict]) -> str:
  table_columns = [c for c in columns if c['ref_table_guid'] == table['key_guid']]
  table_columns.sort(key=lambda c: c['pub_ordinal'])
  col_lines = ['  %s' % _column_ddl(c) for c in table_columns]
  return 'CREATE TABLE [%s].[%s] (\n%s\n);' % (
    table['pub_schema'], table['pub_name'], ',\n'.join(col_lines)
  )


def _build_create_index(idx: dict, table: dict, idx_columns: list[dict]) -> str:
  unique = 'UNIQUE ' if idx.get('pub_is_unique') else ''
  clustered = 'CLUSTERED ' if idx['pub_is_clustered'] else 'NONCLUSTERED '
  cols = [c for c in idx_columns if c['ref_index_guid'] == idx['key_guid']]
  cols.sort(key=lambda c: c['pub_ordinal'])
  col_list = ', '.join('[%s]' % c['column_name'] for c in cols)
  return 'CREATE %s%sINDEX [%s] ON [%s].[%s] (%s);' % (
    unique, clustered, idx['pub_name'], table['pub_schema'], table['pub_name'], col_list
  )


# Maps constraint_disposition enum integer values to the SQL keyword
# emitted in DDL. Mirrors the enum rows seeded in primitives_enums:
#   0 NO_ACTION   -> no clause (engine default)
#   1 CASCADE
#   2 SET_NULL    -> 'SET NULL' (space, not underscore, in DDL)
#   3 SET_DEFAULT -> 'SET DEFAULT'
# Future: when the enums module exists, this lookup moves there and is
# resolved by enum value rather than a hardcoded constant.
_CONSTRAINT_DISPOSITION_DDL: dict[int, str] = {
  1: 'CASCADE',
  2: 'SET NULL',
  3: 'SET DEFAULT',
}


def _build_constraint(con: dict, table: dict, ref_table: dict | None,
                      con_columns: list[dict]) -> str:
  cols = [c for c in con_columns if c['ref_constraint_guid'] == con['key_guid']]
  cols.sort(key=lambda c: c['pub_ordinal'])
  src_cols = ', '.join('[%s]' % c['column_name'] for c in cols)
  match con['kind_name']:
    case 'PRIMARY_KEY':
      body = 'PRIMARY KEY %s (%s)' % ('CLUSTERED' if con['pub_is_clustered'] else 'NONCLUSTERED', src_cols)
    case 'UNIQUE':
      body = 'UNIQUE %s (%s)' % ('CLUSTERED' if con['pub_is_clustered'] else 'NONCLUSTERED', src_cols)
    case 'FOREIGN_KEY':
      ref_cols = ', '.join('[%s]' % c['ref_column_name'] for c in cols)
      body = 'FOREIGN KEY (%s) REFERENCES [%s].[%s] (%s)' % (
        src_cols, ref_table['pub_schema'], ref_table['pub_name'], ref_cols
      )
      # Append ON DELETE clause when an explicit disposition was authored.
      # The integer value is interpreted against the constraint_disposition
      # enum (0=NO_ACTION, 1=CASCADE, 2=SET_NULL, 3=SET_DEFAULT). NULL or 0
      # emits no clause, falling through to the engine default. Future:
      # this lookup moves into the enums module once it exists.
      disposition = con.get('pub_delete_disposition')
      if disposition:
        clause = _CONSTRAINT_DISPOSITION_DDL.get(disposition)
        if clause:
          body += ' ON DELETE %s' % clause
    case 'CHECK':
      body = 'CHECK (%s)' % con['pub_expression']
    case _:
      raise ValueError('unknown constraint kind: %s' % con['kind_name'])
  return 'ALTER TABLE [%s].[%s] ADD CONSTRAINT [%s] %s;' % (
    table['pub_schema'], table['pub_name'], con['pub_name'], body
  )


def _quote_sql_value(v) -> str:
  """Format a Python value as a SQL literal for INSERT statements."""
  if v is None:
    return 'NULL'
  if isinstance(v, bool):
    return '1' if v else '0'
  if isinstance(v, int):
    return str(v)
  return "'%s'" % str(v).replace("'", "''")


def _build_table_seed(schema: str, table_name: str, columns: list[str], rows: list[dict]) -> str:
  """Generic INSERT builder for any table. Takes the projection column list
  and the rows, emits an INSERT statement. Returns empty string for empty
  input. Column list and row values stay aligned because both come from
  the same db_columns projection."""
  if not rows:
    return ''
  col_list = ', '.join(columns)
  lines = ['INSERT INTO %s' % _qt(schema, table_name),
           '  (%s)' % col_list,
           'VALUES']
  vals = []
  for row in rows:
    vals.append('  (%s)' % ', '.join(_quote_sql_value(row[c]) for c in columns))
  return '\n'.join(lines) + '\n' + ',\n'.join(vals) + ';'


async def make_installer(conn, prefix: str = 'installer') -> str:
  print('Reading schema...')
  # The installer is the BOOTSTRAP, nothing more: the tables the kernel owns
  # (the type graph and the manifest / configuration tables), the rows the
  # kernel reads at boot before any package is installed, and the database
  # version. One rule picks those rows: every table flagged in
  # db_tables.pub_seed_element (authored, never derived), ALL its
  # rows whoever owns them, ref_package_guid carried through, emitted in
  # the flag's ordinal order. Every other row belongs to a package file
  # (kernel, core, setup): the kernel's operations, models and module
  # contracts included. A package file declares its own tables (install
  # materializes them, uninstall drops them) and carries its rows.
  seed_tables = await _read_seed_table_list(conn)
  if not seed_tables:
    raise ValueError('no table in %s has pub_seed_element > 0; the installer would carry no seed rows' % _kt('db_tables'))
  seeds: list[tuple[str, str, list[str], list[dict]]] = []
  for t in seed_tables:
    seed_schema, seed_columns, seed_rows = await _read_table_projection(conn, t['pub_name'])
    if not seed_rows:
      raise ValueError('%s is flagged pub_seed_element=%d but has no rows' % (t['pub_name'], t['pub_seed_element']))
    seeds.append((seed_schema, t['pub_name'], seed_columns, seed_rows))
  # Install registers packages against these three rows; an installer
  # without them bootstraps a database no package can install into.
  manifest_rows = next((rows for _, table, _, rows in seeds if table == MANIFEST_TABLE), [])
  missing = {KERNEL_GUID, CORE_GUID, SETUP_GUID} - {r['key_guid'].upper() for r in manifest_rows}
  if missing:
    raise ValueError('the %s seed lacks the kernel, core or setup row (%s); flag it with pub_seed_element and apply the manifest batch before generating' % (_mt(), ', '.join(sorted(missing))))
  # The one deliberate exception to "seed rows are written as read" (Aaron
  # 2026-11-12): sealing is the outcome of a validation, so the installer
  # never vouches for code it has not seen run. The sealed flag of the
  # generating database is not read; every manifest row is written unsealed,
  # on purpose, and only an install's seal phase sets it.
  for row in manifest_rows:
    row['pub_is_sealed'] = 0
  schema = await _read_schema(conn)

  # Only the kernel-owned tables are in the installer; a package's tables
  # are declared in its package file and materialized at install. Indexes
  # and constraints follow their table through table_by_guid.
  schema['tables'] = [t for t in schema['tables'] if (t['ref_package_guid'] or '').upper() == KERNEL_GUID]
  table_by_guid = {t['key_guid']: t for t in schema['tables']}

  types_table = next(
    (t for t in schema['tables'] if t['pub_name'] == 'primitives_types'),
    None,
  )

  # No generation timestamp: the output must be byte-identical to the
  # checked-in kernel DDL when the database round-trips.
  sections: list[str] = []
  sections.append('SET ANSI_NULLS ON;\nGO\nSET QUOTED_IDENTIFIER ON;\nGO\n')

  sections.append('-- =====================================================================')
  sections.append('-- Static prelude: types table')
  sections.append('-- =====================================================================')
  if types_table:
    sections.append(_build_create_table(types_table, schema['columns']))
    types_constraints = [
      c for c in schema['constraints']
      if c['ref_table_guid'] == types_table['key_guid'] and c['kind_name'] != 'FOREIGN_KEY'
    ]
    for con in types_constraints:
      ref_table = table_by_guid.get(con['ref_referenced_table_guid']) if con.get('ref_referenced_table_guid') else None
      sections.append(_build_constraint(con, types_table, ref_table, schema['constraint_columns']))
  sections.append('GO')
  sections.append('')

  sections.append('-- =====================================================================')
  sections.append('-- Generative section')
  sections.append('-- =====================================================================')
  sections.append('-- Tables')
  for table in schema['tables']:
    if types_table and table['key_guid'] == types_table['key_guid']:
      continue
    sections.append(_build_create_table(table, schema['columns']))
  sections.append('GO')
  sections.append('')

  for seed_schema, seed_table, seed_columns, seed_rows in seeds:
    sections.append('-- %s seed' % seed_table)
    sections.append(_build_table_seed(seed_schema, seed_table, seed_columns, seed_rows))
    sections.append('')
  sections.append('GO')
  sections.append('')

  # The database schema version the kernel was built for, keyed by formula.
  # Coded, not seeded: it is the kernel's build version, so
  # service_system_configuration is no seed table.
  sections.append(_build_table_seed(MANIFEST_SCHEMA, 'service_system_configuration',
    ['key_guid', 'ref_package_guid', 'pub_key', 'pub_value'],
    [{'key_guid': _guid('service_system_configuration', 'database_version'), 'ref_package_guid': KERNEL_GUID,
      'pub_key': 'database_version', 'pub_value': DATABASE_VERSION}]))
  sections.append('GO')
  sections.append('')

  sections.append('-- Indexes')
  for idx in schema['indexes']:
    table = table_by_guid.get(idx['ref_table_guid'])
    if not table:
      continue
    sections.append(_build_create_index(idx, table, schema['index_columns']))
  sections.append('')

  # Constraints emitted in two passes: PKs / UNIQUEs / CHECKs first across
  # all tables, then FKs. FKs depend on the referenced table already having
  # its primary or candidate key in place; without splitting, constraints
  # interleave by table guid (non-deterministic) and FKs can land before
  # their target's PK exists.
  sections.append('-- Constraints (PK, UNIQUE, CHECK)')
  for con in schema['constraints']:
    if con['kind_name'] == 'FOREIGN_KEY':
      continue
    table = table_by_guid.get(con['ref_table_guid'])
    if not table:
      continue
    if types_table and con['ref_table_guid'] == types_table['key_guid']:
      continue
    ref_table = table_by_guid.get(con['ref_referenced_table_guid']) if con.get('ref_referenced_table_guid') else None
    sections.append(_build_constraint(con, table, ref_table, schema['constraint_columns']))
  sections.append('')

  sections.append('-- Constraints (FOREIGN KEY)')
  for con in schema['constraints']:
    if con['kind_name'] != 'FOREIGN_KEY':
      continue
    table = table_by_guid.get(con['ref_table_guid'])
    if not table:
      continue
    ref_table = table_by_guid.get(con['ref_referenced_table_guid']) if con.get('ref_referenced_table_guid') else None
    sections.append(_build_constraint(con, table, ref_table, schema['constraint_columns']))

  # Procedures last: their bodies reference the tables above. Kernel-owned
  # only, like the tables; a package's procedures travel in its package file.
  sections.append('')
  sections.append('-- Procedures')
  sections.append('GO')
  for proc in schema['procedures']:
    if (proc['ref_package_guid'] or '').upper() != KERNEL_GUID:
      continue
    sections.append(_build_procedure(proc))

  ts = datetime.now(timezone.utc).strftime('%Y%m%d')
  filename = '%s_%s.sql' % (prefix, ts)
  with open(filename, 'w') as f:
    f.write('\n'.join(sections))
  print('Installer written to %s' % filename)
  return filename


# =============================================================================
# apply
# =============================================================================

async def apply(conn, path: str) -> None:
  with open(path, 'r') as f:
    sql = f.read()
  count = 0
  async with conn.cursor() as cur:
    for stmt in sql.split(';'):
      stmt = stmt.strip()
      if not stmt:
        continue
      await cur.execute(stmt)
      count += 1
  print('Applied %d statements from %s.' % (count, path))
  

# =============================================================================
# make_package
# =============================================================================
#
# Exports ONE package — the rows it owns across the export tables — as
# <name>.json.gz. Fully data-driven: the export table list, the install
# order, and the per-table column projections all come from the database.
#
# Export-set membership: dbo.service_packages_tables, one row per table whose
# rows are package data. Setup-owned, so the list ships in setup.json.gz and
# lists itself. Runtime tables (hosts, the workflow queue and history,
# sequence allocations) are deliberately absent: no package carries them.
#
# Load order: FK dependency depth computed from the live sys.foreign_keys at
# make time (_fk_edges, _seed_order), so a table loads after every table it
# references. Never stored, so a new foreign key cannot leave it stale.
#
# db_tables.pub_seed_element is a different fact: the installer's
# seed set and emission order (make_installer), authored, not populated.
#
# Per-table projection: every column on the table except priv_* timestamps
# and the PIPELINE_COLUMNS (db_columns.pub_exclude_element, which
# populate sets by the _excluded_from_seed rule). All are install-pipeline
# concerns, not seed-data concerns — timestamps come from column DEFAULT at
# MERGE time, ownership and the sealed flag are set by the install pipeline.
#
# Per-table row sort: key_guid, the clustered key. Output is for install
# scripts, not human reading — no sort, deterministic.
#
# Output is the flat-rows shape consumed by install:
#   {package, version, rows: [{schema, table, data}, ...]}
# =============================================================================

async def _read_seed_table_list(conn) -> list[dict]:
  """Returns the INSTALLER's seed set: the tables flagged in pub_seed_element
  (authored, populate never writes it), in that ordinal's emission order.
  The package export set is _read_package_table_list."""
  return await _query_json(
    conn,
    f"""SELECT key_guid, pub_name, pub_schema, pub_seed_element
       FROM {_kt('db_tables')}
       WHERE pub_seed_element > 0
       ORDER BY pub_seed_element
       FOR JSON PATH"""
  )


async def _read_seed_column_projection(conn, table_guid: str,
                                       keep: tuple[str, ...] = ()) -> list[str]:
  """Returns the projected column names for an installer seed or package export table, in pub_ordinal
  order. Excludes columns flagged with pub_exclude_element = 1, except any
  named in keep. The installer keeps the PIPELINE_COLUMNS: the kernel DDL is
  the kernel package's own install, so its embedded seeds carry ownership
  and the sealed flag; a package file never does, install sets them."""
  rows = await _query_json(
    conn,
    f"""SELECT pub_name, pub_exclude_element
       FROM {_kt('db_columns')}
       WHERE ref_table_guid = ?
       ORDER BY pub_ordinal
       FOR JSON PATH""",
    (table_guid,)
  )
  return [r['pub_name'] for r in rows if not r['pub_exclude_element'] or r['pub_name'] in keep]


async def _read_package_table_list(conn) -> list[dict]:
  """Returns the package export set (dbo.service_packages_tables) in install
  order: FK dependency depth over the live sys.foreign_keys among the set's
  own tables, see _seed_order."""
  tables = await _query_json(
    conn,
    f"""SELECT [dt].[key_guid], [dt].[pub_name], [dt].[pub_schema]
       FROM {_qt(MANIFEST_SCHEMA, 'service_packages_tables')} AS [spt]
       JOIN {_kt('db_tables')} AS [dt] ON [dt].[key_guid] = [spt].[ref_table_guid]
       FOR JSON PATH"""
  )
  if not tables:
    raise ValueError('%s is empty; no table is package data' % _qt(MANIFEST_SCHEMA, 'service_packages_tables'))
  by_name = {'%s.%s' % (t['pub_schema'], t['pub_name']): t for t in tables}
  order = _seed_order(list(by_name), [e for e in await _fk_edges(conn) if e[0] in by_name and e[1] in by_name])
  return [by_name[n] for n in sorted(order, key=order.get)]


async def make_package(conn, name: str = 'kernel') -> None:
  """Export ONE package: every row it owns across the export tables, in install
  order, as <name>.json.gz — its own manifest row included, since a package
  owns that row. The version comes from the manifest row. The PIPELINE_COLUMNS
  are not exported: install sets them."""
  pkg_guid = _guid(MANIFEST_TABLE, name)
  manifest = await _query_json(
    conn,
    f"SELECT pub_version FROM {_mt()} WHERE key_guid = ? FOR JSON PATH",
    (pkg_guid,)
  )
  if not manifest:
    raise ValueError('package %s (%s) not found in %s' % (name, pkg_guid, _mt()))
  version = manifest[0]['pub_version']

  package_tables = await _read_package_table_list(conn)
  rows: list[dict] = []
  counts: dict[str, int] = {}
  for t in package_tables:
    table_name = t['pub_name']
    _, _, table_rows = await _read_table_projection(conn, table_name, package_guid=pkg_guid)
    for row in table_rows:
      rows.append({'schema': t['pub_schema'], 'table': table_name,
                   'data': {k: v for k, v in row.items() if k not in PIPELINE_COLUMNS}})
    counts[table_name] = len(table_rows)

  filename = '%s.json.gz' % name
  with gzip.open(filename, 'wt', encoding='utf-8') as f:
    json.dump({'package': name, 'version': version, 'rows': rows}, f, indent=2)

  print('Package written to %s' % filename)
  print('  package: %s v%s' % (name, version))
  for table_name, count in counts.items():
    print('  %-40s %d' % (table_name, count))
  print('  total: %d rows' % len(rows))


# =============================================================================
# make_requirements
# =============================================================================
#
# Writes requirements.txt (runtime) and requirements-dev.txt
# (pub_is_dev_library = 1) at the repo root from the library primitive rows.
# The rows are hand-authored kernel package data and the source of truth;
# both files are output, regenerated whole, so a pin changes in the rows.
#
# One line per library, sorted by pub_name: <name>==<version>, plus that
# library's artifact hashes in pub_artifact order when it has any. No
# timestamp, so regenerating unchanged rows leaves the files unchanged.
# =============================================================================

def _requirements_text(libraries: list[dict], hashes: list[dict]) -> tuple[str, str]:
  """Returns (runtime, dev) file text, LF-terminated; the writer emits CRLF."""
  by_library: dict[str, list[dict]] = {}
  for h in sorted(hashes, key=lambda h: h['pub_artifact']):
    by_library.setdefault(h['ref_library_guid'], []).append(h)
  header = '# Generated by make requirements from [etg].[primitives_libraries]; edit the rows, not this file.'
  runtime, dev = [header], [header]
  for lib in sorted(libraries, key=lambda lib: lib['pub_name'].lower()):
    line = '%s==%s' % (lib['pub_name'], lib['pub_version'])
    # Hashes ride as a trailing comment, not pip's --hash= option: one --hash
    # line switches pip into hash-checking mode, which then demands every
    # transitive dependency be pinned with hashes too. That transitive closure
    # is deferred, so for now the hashes are evidence; --hash= is the later
    # enforcement phase.
    pins = ' '.join('%s:%s' % (h['pub_algorithm'], h['pub_hash']) for h in by_library.get(lib['key_guid'], []))
    if pins:
      line += '  # %s' % pins
    (dev if lib['pub_is_dev_library'] else runtime).append(line)
  return '\n'.join(runtime) + '\n', '\n'.join(dev) + '\n'


async def make_requirements(conn) -> None:
  """Write requirements.txt and requirements-dev.txt at the repo root from
  [etg].[primitives_libraries] and its _hashes rows."""
  libraries = await _query_json(
    conn,
    f"""SELECT pl.key_guid, pl.pub_name, pl.pub_version, pl.pub_is_dev_library
       FROM {_kt('primitives_libraries')} pl
       ORDER BY pl.pub_name
       FOR JSON PATH"""
  )
  hashes = await _query_json(
    conn,
    f"""SELECT plh.ref_library_guid, plh.pub_artifact, plh.pub_algorithm, plh.pub_hash
       FROM {_kt('primitives_libraries_hashes')} plh
       ORDER BY plh.pub_artifact
       FOR JSON PATH"""
  )
  runtime, dev = _requirements_text(libraries, hashes)
  hashed = {h['ref_library_guid'] for h in hashes}
  root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
  for filename, text, is_dev in (('requirements.txt', runtime, False), ('requirements-dev.txt', dev, True)):
    path = os.path.join(root, filename)
    with open(path, 'w', encoding='utf-8', newline='\r\n') as f:
      f.write(text)
    libs = [lib for lib in libraries if bool(lib['pub_is_dev_library']) == is_dev]
    print('Requirements written to %s' % path)
    print('  %-40s %d' % ('libraries', len(libs)))
    print('  %-40s %d' % ('hashed', sum(1 for lib in libs if lib['key_guid'] in hashed)))
  print('  total: %d libraries, %d hashes' % (len(libraries), len(hashes)))


# =============================================================================
# install
# =============================================================================
#
# Full package install pipeline. A package JSON is the same flat-rows
# shape generate_seed emits:
#
#   {
#     "package": "<name>",
#     "version": "<semver>",
#     "rows": [
#       {"schema": "etg", "table": "db_tables",  "data": {...}},
#       {"schema": "etg", "table": "db_columns", "data": {...}},
#       {"schema": "dbo", "table": "<arbitrary>",          "data": {...}},
#       ...
#     ]
#   }
#
# Every row names its target schema explicitly; there is no default. Rows
# are processed in file order within a phase — the author orders them so
# FK dependencies resolve (tables before columns before constraints).
#
# Phases (register first, seal last):
#   1. register        — write the manifest row, pub_is_sealed=0
#   2. seed_schema     — MERGE every row whose target table already exists
#                        physically (the type-graph declarations and any
#                        data for existing tables), auto-injecting
#                        ref_package_guid into every row whose target table
#                        has that column
#   3. materialize     — diff db_tables vs sys.tables; for each
#                        declared-but-missing table, generate and run DDL
#                        (CREATE TABLE + indexes + PK/UNIQUE/CHECK + FKs)
#   4. seed_data       — MERGE the rows deferred from phase 2 (data for
#                        tables materialize just created), same injection
#   5. seal            — flip pub_is_sealed=1 on the manifest row
#
# The phase 2/4 split uses the same test materialize does (is the table in
# sys.tables), so a row is never merged before its table exists.
#
# Mid-install crashes leave pub_is_sealed=0 on the manifest row, so
# re-running detects unsealed packages and the pipeline can resume
# (every step is MERGE-idempotent).
#
# Failure handling: each phase is a try/except boundary. On error, prints
# which phase, which row (if applicable), and the full exception. The
# pipeline halts immediately. DDL in materialize is guarded against
# re-running by a left-anti-join on sys.tables, so re-runs only create
# what's still missing.
# =============================================================================

# Per-table cache (keyed schema.table) of which tables physically have a
# ref_package_guid column. Populated lazily by _table_has_package_column()
# to avoid querying sys.columns for every row in a large package.
_PACKAGE_COL_CACHE: dict[str, bool] = {}


async def _table_has_package_column(conn, schema: str, table: str) -> bool:
  key = '%s.%s' % (schema, table)
  if key in _PACKAGE_COL_CACHE:
    return _PACKAGE_COL_CACHE[key]
  rows = await _query_json(
    conn,
    """SELECT 1 AS ok
       FROM sys.columns c
       JOIN sys.tables t ON c.object_id = t.object_id
       JOIN sys.schemas s ON t.schema_id = s.schema_id
       WHERE s.name = ? AND t.name = ? AND c.name = 'ref_package_guid'
       FOR JSON PATH""",
    (schema, table)
  )
  has = bool(rows)
  _PACKAGE_COL_CACHE[key] = has
  return has


async def _existing_table_names(conn) -> set[str]:
  """Return {schema.table} for every table currently in sys.tables."""
  rows = await _query_json(
    conn,
    """SELECT s.name AS pub_schema, t.name AS pub_name
       FROM sys.tables t
       JOIN sys.schemas s ON t.schema_id = s.schema_id
       FOR JSON PATH"""
  )
  return {'%s.%s' % (r['pub_schema'], r['pub_name']) for r in rows}


async def _materialize(conn) -> None:
  """Phase 2. Read db_*, find tables declared but not in sys.tables,
  generate and execute DDL for them. Reuses the same builders make_installer uses, so
  output is identical to what make_installer would emit for those tables."""
  schema = await _read_schema(conn)
  existing = await _existing_table_names(conn)

  # Filter to tables declared in db_tables that aren't physical yet
  missing = [
    t for t in schema['tables']
    if '%s.%s' % (t['pub_schema'], t['pub_name']) not in existing
  ]
  existing_procedures = await _existing_procedure_names(conn)
  missing_procedures = [
    p for p in schema['procedures']
    if '%s.%s' % (p['pub_schema'], p['pub_name']) not in existing_procedures
  ]
  if not missing and not missing_procedures:
    print('  no tables or procedures to materialize')
    return
  await _materialize_tables(conn, schema, missing)
  # Procedures after tables: their bodies reference them.
  if missing_procedures:
    print('  materializing %d procedure(s):' % len(missing_procedures))
    for proc in missing_procedures:
      print('    %s.%s' % (proc['pub_schema'], proc['pub_name']))
      async with conn.cursor() as cur:
        await cur.execute(_build_procedure_body(proc))


async def _materialize_tables(conn, schema: dict, missing: list[dict]) -> None:
  if not missing:
    print('  no tables to materialize')
    return

  missing_guids = {t['key_guid'] for t in missing}
  table_by_guid = {t['key_guid']: t for t in schema['tables']}

  print('  materializing %d table(s):' % len(missing))
  for t in missing:
    print('    %s.%s' % (t['pub_schema'], t['pub_name']))

  # CREATE TABLE for each missing table
  for table in missing:
    ddl = _build_create_table(table, schema['columns'])
    async with conn.cursor() as cur:
      await cur.execute(ddl)

  # Indexes on missing tables
  for idx in schema['indexes']:
    if idx['ref_table_guid'] not in missing_guids:
      continue
    table = table_by_guid.get(idx['ref_table_guid'])
    if not table:
      continue
    ddl = _build_create_index(idx, table, schema['index_columns'])
    async with conn.cursor() as cur:
      await cur.execute(ddl)

  # Constraints — two passes (PK/UQ/CHECK first, FK second)
  # Each constraint applies only if its owning table is missing AND, for FKs,
  # if the referenced table either already exists or was just created here.
  for con in schema['constraints']:
    if con['kind_name'] == 'FOREIGN_KEY':
      continue
    if con['ref_table_guid'] not in missing_guids:
      continue
    table = table_by_guid.get(con['ref_table_guid'])
    if not table:
      continue
    ref_table = table_by_guid.get(con['ref_referenced_table_guid']) if con.get('ref_referenced_table_guid') else None
    ddl = _build_constraint(con, table, ref_table, schema['constraint_columns'])
    async with conn.cursor() as cur:
      await cur.execute(ddl)

  for con in schema['constraints']:
    if con['kind_name'] != 'FOREIGN_KEY':
      continue
    if con['ref_table_guid'] not in missing_guids:
      continue
    table = table_by_guid.get(con['ref_table_guid'])
    if not table:
      continue
    ref_table = table_by_guid.get(con['ref_referenced_table_guid']) if con.get('ref_referenced_table_guid') else None
    if ref_table is None:
      raise ValueError('FK %s on %s.%s has no resolvable referenced table' % (
        con['pub_name'], table['pub_schema'], table['pub_name']))
    ddl = _build_constraint(con, table, ref_table, schema['constraint_columns'])
    async with conn.cursor() as cur:
      await cur.execute(ddl)


_PROGRESS_WIDTH = 40


def _draw_progress(done: int, total: int, table: str) -> None:
  """Redraws one progress line in place: a 40-character bar, the percent, the
  row count out of the rows in this phase, and the table being written. The
  table name is clipped to the terminal width so the line never wraps.
  Terminal only: a piped or logged run prints nothing here."""
  if not sys.stdout.isatty():
    return
  filled = _PROGRESS_WIDTH * done // total
  bar = '=' * filled
  if filled < _PROGRESS_WIDTH:
    bar += '>' + ' ' * (_PROGRESS_WIDTH - filled - 1)
  head = '\r  [%s] %3d%% %*d/%d  ' % (bar, 100 * done // total, len(str(total)), done, total)
  room = max(shutil.get_terminal_size().columns - len(head), 0)
  sys.stdout.write(head + table[:room].ljust(room))
  sys.stdout.flush()


async def _merge_rows_phase(conn, rows: list, phase_name: str,
                            pkg_guid: str | None = None) -> dict[str, int]:
  """Generic MERGE-each-row helper used by both seed_schema and seed_data
  phases. If pkg_guid is supplied, auto-injects ref_package_guid into each
  row whose target table physically has that column (unless the row already
  sets it explicitly — author override stays intact). Returns count-by-table
  dict on success; raises on first error with row index and table name
  attached to the message."""
  counts: dict[str, int] = {}
  drawn = None
  try:
    for i, row in enumerate(rows):
      if 'schema' not in row or 'table' not in row or 'data' not in row:
        raise ValueError('%s row %d malformed: missing "schema", "table" or "data" key' % (phase_name, i))
      schema = row['schema']
      table = row['table']
      target = '%s.%s' % (schema, table)
      data = dict(row['data'])  # copy so injection doesn't mutate caller's dict
      if 'key_guid' not in data:
        raise ValueError('%s row %d (%s) missing key_guid' % (phase_name, i, target))
      if pkg_guid and 'ref_package_guid' not in data:
        if await _table_has_package_column(conn, schema, table):
          data['ref_package_guid'] = pkg_guid
      try:
        await _merge(conn, table, 'key_guid', data, schema=schema)
      except Exception as e:
        raise RuntimeError('%s row %d (%s, key_guid=%s): %s' % (
          phase_name, i, target, data.get('key_guid'), e)) from e
      counts[target] = counts.get(target, 0) + 1
      # Redraw only when the percent or the table changes, not on every row.
      state = (100 * (i + 1) // len(rows), table)
      if state != drawn:
        _draw_progress(i + 1, len(rows), table)
        drawn = state
  finally:
    # Leave the bar on its own line, finished or failed, before anything else prints.
    if drawn is not None and sys.stdout.isatty():
      sys.stdout.write('\n')
  return counts


def _print_counts(counts: dict[str, int]) -> None:
  for table in sorted(counts.keys()):
    print('    %-40s %d' % (table, counts[table]))


async def install(conn, path: str) -> None:
  # Read package
  opener = gzip.open if path.endswith('.gz') else open
  try:
    with opener(path, 'rt', encoding='utf-8') as f:
      package = json.load(f)
  except FileNotFoundError:
    print('Error: package file not found: %s' % path)
    return
  except json.JSONDecodeError as e:
    print('Error: package file is not valid JSON: %s' % e)
    return

  pkg_name = package.get('package')
  pkg_version = package.get('version')
  if not pkg_name or not pkg_version:
    print('Error: package file missing required "package" or "version" field')
    return

  rows = package.get('rows', [])

  # Rows whose target table is already physical merge now; the rest wait
  # for materialize. Same membership test _materialize uses.
  existing = await _existing_table_names(conn)
  ready_rows = [r for r in rows if '%s.%s' % (r.get('schema'), r.get('table')) in existing]
  deferred_rows = [r for r in rows if '%s.%s' % (r.get('schema'), r.get('table')) not in existing]

  print('Installing %s v%s' % (pkg_name, pkg_version))
  print('  rows: %d (%d ready, %d deferred to materialize)' % (
    len(rows), len(ready_rows), len(deferred_rows)))

  manifest_guid = _guid(MANIFEST_TABLE, pkg_name)

  # ---- Phase 1: register (manifest row, owned by itself, unsealed; the
  # sealed version being replaced becomes pub_last_version; NULL on a first
  # install, where the installer's unsealed row is not a previous version) ----
  print('Phase 1: register')
  try:
    existing = await _query_json(
      conn, f"SELECT pub_version FROM {_mt()} WHERE key_guid = ? AND pub_is_sealed = 1 FOR JSON PATH", (manifest_guid,))
    await _merge(conn, MANIFEST_TABLE, 'key_guid', {
      'key_guid': manifest_guid,
      'ref_package_guid': manifest_guid,
      'pub_name': pkg_name,
      'pub_version': pkg_version,
      'pub_last_version': existing[0]['pub_version'] if existing else None,
      'pub_is_sealed': 0,
    }, schema=MANIFEST_SCHEMA)
    print('    %s v%s registered (unsealed, replacing %s)' % (pkg_name, pkg_version, existing[0]['pub_version'] if existing else 'nothing'))
  except Exception as e:
    print('  FAILED: %s' % e)
    return

  # ---- Phase 2: seed rows whose tables already exist ----
  print('Phase 2: seed_schema')
  try:
    counts = await _merge_rows_phase(conn, ready_rows, 'seed_schema', pkg_guid=manifest_guid)
    _print_counts(counts)
  except Exception as e:
    print('  FAILED: %s' % e)
    return

  # ---- Phase 3: materialize ----
  print('Phase 3: materialize')
  try:
    await _materialize(conn)
  except Exception as e:
    print('  FAILED: %s' % e)
    return

  # ---- Phase 4: seed rows deferred until their tables were materialized ----
  print('Phase 4: seed_data')
  try:
    counts = await _merge_rows_phase(conn, deferred_rows, 'seed_data', pkg_guid=manifest_guid)
    _print_counts(counts)
  except Exception as e:
    print('  FAILED: %s' % e)
    return

  # ---- Phase 5: seal ----
  print('Phase 5: seal')
  try:
    await _execute(
      conn,
      'UPDATE %s SET pub_is_sealed = 1 WHERE key_guid = ?' % _mt(),
      (manifest_guid,)
    )
    print('    %s v%s sealed' % (pkg_name, pkg_version))
  except Exception as e:
    print('  FAILED: %s' % e)
    return

  print('Install complete.')


# =============================================================================
# Package introspection helpers
# =============================================================================

async def _existing_procedure_names(conn) -> set[str]:
  """Return {schema.procedure} for every procedure currently in sys.procedures."""
  rows = await _query_json(
    conn,
    """SELECT s.name AS pub_schema, p.name AS pub_name
       FROM sys.procedures p
       JOIN sys.schemas s ON p.schema_id = s.schema_id
       FOR JSON PATH"""
  )
  return {'%s.%s' % (r['pub_schema'], r['pub_name']) for r in rows}


async def _tables_with_package_ref(conn) -> list[str]:
  """Returns [schema.table] for every table, in any schema, that has a
  ref_package_guid column. Determined at runtime so the list isn't
  hardcoded; package-owned data tables in dbo count as much as the
  type-graph tables in etg."""
  rows = await _query_json(
    conn,
    """SELECT s.name AS pub_schema, t.name AS pub_name
       FROM sys.tables t
       JOIN sys.schemas s ON t.schema_id = s.schema_id
       JOIN sys.columns c ON c.object_id = t.object_id
       WHERE c.name = 'ref_package_guid'
       ORDER BY s.name, t.name
       FOR JSON PATH"""
  )
  return ['%s.%s' % (r['pub_schema'], r['pub_name']) for r in rows]


# =============================================================================
# list_packages
# =============================================================================

async def list_packages(conn) -> None:
  manifest = await _query_json(
    conn,
    f"""SELECT key_guid, pub_name, pub_version, pub_is_sealed
       FROM {_mt()}
       ORDER BY pub_name
       FOR JSON PATH"""
  )
  if not manifest:
    print('No packages installed.')
    return
  pkg_tables = await _tables_with_package_ref(conn)
  ownership: dict[str, dict[str, int]] = {}  # pkg_guid -> {table -> count}
  for tbl in pkg_tables:
    schema_name, table_name = tbl.split('.', 1)
    rows = await _query_json(
      conn,
      "SELECT ref_package_guid AS pkg, COUNT(*) AS n FROM [%s].[%s] WHERE ref_package_guid IS NOT NULL GROUP BY ref_package_guid FOR JSON PATH" % (schema_name, table_name)
    )
    for r in rows:
      ownership.setdefault(r['pkg'].upper(), {})[tbl] = r['n']

  print('Installed packages:')
  for m in manifest:
    sealed = 'sealed' if m['pub_is_sealed'] else 'UNSEALED'
    counts = ownership.get(m['key_guid'].upper(), {})
    total = sum(counts.values())
    print('  %-30s v%-12s %-9s rows=%d' % (m['pub_name'], m['pub_version'], sealed, total))
    if counts:
      for tbl in sorted(counts.keys()):
        print('      %-40s %d' % (tbl, counts[tbl]))


# =============================================================================
# uninstall
# =============================================================================
#
# Reverses install. Removes:
#   1. Drop physical tables owned by the package (rows in db_tables
#      with matching pkg_guid). Their data rows go with the table.
#   2. ext_ columns: db_columns rows owned by pkg whose parent
#      table is NOT owned by the package — emit ALTER TABLE ... DROP COLUMN
#      after dropping any indexes/FKs that reference the column.
#   3. DELETE the manifest row. Every kernel table with ref_package_guid has
#      ON DELETE CASCADE on its FK to the manifest, so the
#      database walks the FK graph and removes every package-owned row in
#      one operation. Junction tables clean themselves via their own
#      ref_package_guid columns; primitives are foundational and have no
#      ref_package_guid, so they're never touched.
#   4. Maintenance pass: sp_updatestats + DBCC FREEPROCCACHE.
#
# Default: dry run. Prints the plan and changes nothing.
# Pass confirm=True to execute.
#
# Hard guard: refuses to uninstall the kernel package.
# =============================================================================

async def _resolve_package(conn, pkg_name: str) -> dict | None:
  rows = await _query_json(
    conn,
    f"SELECT key_guid, pub_name, pub_version, pub_is_sealed FROM {_mt()} WHERE pub_name = ? FOR JSON PATH",
    (pkg_name,)
  )
  return rows[0] if rows else None


async def _scan_owned_rows(conn, pkg_guid: str) -> dict:
  """Inventory what the package owns. Returns:
     {
       'data_tables': [{'schema', 'name', 'guid', 'count', 'physical'}, ...],
       'ext_columns': [{'schema', 'table', 'column', 'column_guid'}, ...],
       'pkg_table_counts': {'db_columns': N, ...},
     }

  pkg_table_counts is a UI summary only: every package-aware kernel table
  is enumerated dynamically via _tables_with_package_ref so the result
  reflects the live schema rather than a hardcoded list. Cascade-on-delete
  handles the actual cleanup at uninstall time; this function just reports
  what's there.
  """
  result: dict = {'data_tables': [], 'procedures': [], 'ext_columns': [], 'pkg_table_counts': {}}

  # Procedures owned by the package
  existing_procedures = await _existing_procedure_names(conn)
  for p in await _query_json(
    conn,
    f"SELECT key_guid, pub_schema, pub_name FROM {_kt('db_procedures')} WHERE ref_package_guid = ? FOR JSON PATH",
    (pkg_guid,)
  ):
    result['procedures'].append({
      'schema': p['pub_schema'],
      'name': p['pub_name'],
      'guid': p['key_guid'],
      'physical': '%s.%s' % (p['pub_schema'], p['pub_name']) in existing_procedures,
    })

  # Tables owned by the package
  owned_tables = await _query_json(
    conn,
    f"SELECT key_guid, pub_schema, pub_name FROM {_kt('db_tables')} WHERE ref_package_guid = ? FOR JSON PATH",
    (pkg_guid,)
  )
  owned_table_guids = {t['key_guid'].upper() for t in owned_tables}

  for t in owned_tables:
    exists = await _query_json(
      conn,
      """SELECT 1 AS ok FROM sys.tables t JOIN sys.schemas s ON t.schema_id = s.schema_id
         WHERE s.name = ? AND t.name = ? FOR JSON PATH""",
      (t['pub_schema'], t['pub_name'])
    )
    if exists:
      cnt = await _query_json(
        conn,
        "SELECT COUNT(*) AS n FROM [%s].[%s] FOR JSON PATH" % (t['pub_schema'], t['pub_name'])
      )
      n = cnt[0]['n'] if cnt else 0
    else:
      n = 0
    result['data_tables'].append({
      'schema': t['pub_schema'],
      'name': t['pub_name'],
      'guid': t['key_guid'],
      'count': n,
      'physical': bool(exists),
    })

  # ext_ columns: db_columns rows owned by pkg but parent table isn't owned
  ext_rows = await _query_json(
    conn,
    f"""SELECT c.key_guid, c.pub_name AS column_name, c.ref_table_guid,
              t.pub_schema, t.pub_name AS table_name
       FROM {_kt('db_columns')} c
       JOIN {_kt('db_tables')} t ON c.ref_table_guid = t.key_guid
       WHERE c.ref_package_guid = ?
       FOR JSON PATH""",
    (pkg_guid,)
  )
  for r in ext_rows:
    if r['ref_table_guid'].upper() not in owned_table_guids:
      result['ext_columns'].append({
        'schema': r['pub_schema'],
        'table': r['table_name'],
        'column': r['column_name'],
        'column_guid': r['key_guid'],
      })

  # Counts per package-aware kernel table — derived from the live schema.
  pkg_tables = await _tables_with_package_ref(conn)
  for tbl in pkg_tables:
    schema_name, table_name = tbl.split('.', 1)
    if table_name == MANIFEST_TABLE:
      continue  # don't count the manifest itself
    rows = await _query_json(
      conn,
      "SELECT COUNT(*) AS n FROM [%s].[%s] WHERE ref_package_guid = ? FOR JSON PATH" % (schema_name, table_name),
      (pkg_guid,)
    )
    n = rows[0]['n'] if rows else 0
    if n > 0:
      result['pkg_table_counts'][table_name] = n

  return result


def _print_uninstall_plan(pkg: dict, scan: dict) -> None:
  print('Uninstall plan for %s v%s:' % (pkg['pub_name'], pkg['pub_version']))
  if not pkg['pub_is_sealed']:
    print('  (package is UNSEALED — uninstall cleans up partial install)')

  if scan['procedures']:
    print('  Drop %d procedure(s):' % len(scan['procedures']))
    for p in scan['procedures']:
      tag = '' if p['physical'] else ' (declared only, not physical)'
      print('    DROP PROCEDURE [%s].[%s]%s' % (p['schema'], p['name'], tag))

  if scan['data_tables']:
    print('  Drop %d table(s):' % len(scan['data_tables']))
    for t in scan['data_tables']:
      tag = '' if t['physical'] else ' (declared only, not physical)'
      print('    DROP TABLE [%s].[%s]  (%d row(s))%s' % (t['schema'], t['name'], t['count'], tag))

  if scan['ext_columns']:
    print('  Drop %d ext column(s) on foreign tables:' % len(scan['ext_columns']))
    for c in scan['ext_columns']:
      print('    ALTER TABLE [%s].[%s] DROP COLUMN [%s]' % (c['schema'], c['table'], c['column']))

  if scan['pkg_table_counts']:
    print('  Owned rows in kernel tables (deleted via cascade on manifest):')
    for tbl in sorted(scan['pkg_table_counts'].keys()):
      print('    %-40s %d' % (tbl, scan['pkg_table_counts'][tbl]))

  print('  DELETE %s row (cascade cleans up owned rows)' % MANIFEST_TABLE)
  print('  Run maintenance pass (sp_updatestats, DBCC FREEPROCCACHE)')


async def _execute_uninstall(conn, pkg: dict, scan: dict) -> None:
  pkg_guid = pkg['key_guid']

  # Step 0: drop physical owned procedures (they reference the tables)
  for p in scan['procedures']:
    if p['physical']:
      ddl = 'DROP PROCEDURE [%s].[%s]' % (p['schema'], p['name'])
      print('    %s' % ddl)
      try:
        await _execute(conn, ddl)
      except Exception as e:
        raise RuntimeError('failed to drop %s.%s: %s' % (p['schema'], p['name'], e)) from e

  # Step 1: drop physical owned tables (rows go with them)
  for t in scan['data_tables']:
    if t['physical']:
      ddl = 'DROP TABLE [%s].[%s]' % (t['schema'], t['name'])
      print('    %s' % ddl)
      try:
        await _execute(conn, ddl)
      except Exception as e:
        raise RuntimeError('failed to drop %s.%s: %s' % (t['schema'], t['name'], e)) from e

  # Step 2: drop ext columns from foreign tables.
  # Indexes/FKs physically referencing the column must go first.
  for c in scan['ext_columns']:
    idx_rows = await _query_json(
      conn,
      """SELECT i.name AS index_name
         FROM sys.indexes i
         JOIN sys.index_columns ic ON i.object_id = ic.object_id AND i.index_id = ic.index_id
         JOIN sys.columns c ON ic.object_id = c.object_id AND ic.column_id = c.column_id
         JOIN sys.tables t ON c.object_id = t.object_id
         JOIN sys.schemas s ON t.schema_id = s.schema_id
         WHERE s.name = ? AND t.name = ? AND c.name = ?
           AND i.is_primary_key = 0 AND i.is_unique_constraint = 0
         FOR JSON PATH""",
      (c['schema'], c['table'], c['column'])
    )
    for ix in idx_rows:
      ddl = 'DROP INDEX [%s] ON [%s].[%s]' % (ix['index_name'], c['schema'], c['table'])
      print('    %s' % ddl)
      await _execute(conn, ddl)

    fk_rows = await _query_json(
      conn,
      """SELECT fk.name AS fk_name
         FROM sys.foreign_keys fk
         JOIN sys.foreign_key_columns fkc ON fkc.constraint_object_id = fk.object_id
         JOIN sys.columns c ON fkc.parent_object_id = c.object_id AND fkc.parent_column_id = c.column_id
         JOIN sys.tables t ON fk.parent_object_id = t.object_id
         JOIN sys.schemas s ON t.schema_id = s.schema_id
         WHERE s.name = ? AND t.name = ? AND c.name = ?
         FOR JSON PATH""",
      (c['schema'], c['table'], c['column'])
    )
    for fk in fk_rows:
      ddl = 'ALTER TABLE [%s].[%s] DROP CONSTRAINT [%s]' % (c['schema'], c['table'], fk['fk_name'])
      print('    %s' % ddl)
      await _execute(conn, ddl)

    ddl = 'ALTER TABLE [%s].[%s] DROP COLUMN [%s]' % (c['schema'], c['table'], c['column'])
    print('    %s' % ddl)
    try:
      await _execute(conn, ddl)
    except Exception as e:
      raise RuntimeError('failed to drop ext column %s.%s.%s: %s' % (
        c['schema'], c['table'], c['column'], e)) from e

  # Step 3: delete the manifest row. ON DELETE CASCADE on every
  # FK_*_package walks the graph and removes every package-owned row
  # across the kernel tables in one operation.
  n = await _execute(
    conn,
    'DELETE FROM %s WHERE key_guid = ?' % _mt(),
    (pkg_guid,)
  )
  print('    DELETE %s: %s row(s) (cascade applied)' % (MANIFEST_TABLE, n))

  # Step 4: maintenance pass
  print('    EXEC sp_updatestats')
  try:
    await _execute(conn, 'EXEC sp_updatestats')
  except Exception as e:
    print('    (sp_updatestats failed: %s)' % e)
  print('    DBCC FREEPROCCACHE')
  try:
    await _execute(conn, 'DBCC FREEPROCCACHE')
  except Exception as e:
    print('    (DBCC FREEPROCCACHE failed: %s)' % e)


async def uninstall(conn, pkg_name: str, confirm: bool = False) -> None:
  if pkg_name == 'kernel':
    print('Refused: cannot uninstall the kernel package.')
    return

  pkg = await _resolve_package(conn, pkg_name)
  if not pkg:
    print('Package not found: %s' % pkg_name)
    return

  scan = await _scan_owned_rows(conn, pkg['key_guid'])
  _print_uninstall_plan(pkg, scan)

  if not confirm:
    print()
    print('This is a dry run. To execute, run: uninstall %s confirm' % pkg_name)
    return

  print()
  print('Executing uninstall...')
  try:
    await _execute_uninstall(conn, pkg, scan)
  except Exception as e:
    print('  FAILED: %s' % e)
    return
  print('Uninstall complete.')


# =============================================================================
# init_admin
# =============================================================================
#
# Makes the person at the keyboard the first administrator. Signs in with a
# Microsoft personal account (azure.identity.InteractiveBrowserCredential,
# tenant 'consumers', scope User.Read); the subject is the part of the
# record's home_account_id before the dot. When a MICROSOFT identity with that
# subject exists it reports and writes nothing. Otherwise, in one transaction,
# under the setup context (system_security_contexts:setup) as the granting
# context and with ref_package_guid NULL on every row (operational data, no
# package owns it): the INTERACTIVE account (random key, enabled, display and
# email = the signed-in username), its MICROSOFT identity, ROLE_GLOBAL_ADMIN
# and one grant of every entitlement. Prints the username and what was
# written; never a token, never an account key.
# =============================================================================

async def init_admin(conn) -> None:
  client_id = os.getenv('ENTRA_CLIENT_ID')
  if not client_id:
    raise RuntimeError('ENTRA_CLIENT_ID not set')
  try:
    from azure.identity import InteractiveBrowserCredential  # type: ignore
  except Exception as e:
    raise ImportError('azure-identity is required for init admin') from e
  credential = InteractiveBrowserCredential(client_id=client_id, tenant_id='consumers')
  print('Opening the browser to sign in...')
  # authenticate() blocks until the browser flow ends; run it off the event loop.
  record = await asyncio.to_thread(credential.authenticate, scopes=['User.Read'])
  subject = str(uuid.UUID(record.home_account_id.split('.')[0])).upper()
  print('Signed in as %s' % record.username)
  provider_guid = _guid('primitives_enums', 'identity_provider.MICROSOFT')
  existing = await _query_json(
    conn,
    f"""SELECT [sai].[key_guid]
       FROM {_qt(MANIFEST_SCHEMA, 'system_accounts_identities')} AS [sai]
       WHERE [sai].[ref_provider_enum_guid] = ? AND [sai].[pub_subject] = ?
       FOR JSON PATH""",
    (provider_guid, subject)
  )
  if existing:
    print('  a MICROSOFT identity for this account already exists; nothing written')
    return
  entitlements = await _query_json(
    conn,
    f"""SELECT [sse].[key_guid], [sse].[pub_name]
       FROM {_qt(MANIFEST_SCHEMA, 'service_security_entitlements')} AS [sse]
       ORDER BY [sse].[pub_name]
       FOR JSON PATH"""
  )
  context_guid = _guid('system_security_contexts', 'setup')
  user_guid = str(uuid.uuid4()).upper()
  await _execute(conn, 'BEGIN TRANSACTION')
  try:
    await _execute(
      conn,
      f"""INSERT INTO {_qt(MANIFEST_SCHEMA, 'system_accounts_users')} ([key_guid], [ref_package_guid], [ref_kind_enum_guid], [pub_email], [pub_display], [pub_is_enabled])
         VALUES (?, NULL, ?, ?, ?, 1)""",
      (user_guid, _guid('primitives_enums', 'account_kind.INTERACTIVE'), record.username, record.username)
    )
    await _execute(
      conn,
      f"""INSERT INTO {_qt(MANIFEST_SCHEMA, 'system_accounts_identities')} ([key_guid], [ref_package_guid], [ref_user_guid], [ref_provider_enum_guid], [pub_subject], [pub_tenant])
         VALUES (?, NULL, ?, ?, ?, ?)""",
      (_guid('system_accounts_identities', 'MICROSOFT.%s' % subject), user_guid, provider_guid, subject, record.tenant_id)
    )
    await _execute(
      conn,
      f"""INSERT INTO {_qt(MANIFEST_SCHEMA, 'system_accounts_roles')} ([key_guid], [ref_package_guid], [ref_user_guid], [ref_role_guid], [ref_granted_context_guid], [pub_granted_on])
         VALUES (?, NULL, ?, ?, ?, SYSDATETIMEOFFSET())""",
      (_guid('system_accounts_roles', '%s.ROLE_GLOBAL_ADMIN' % user_guid), user_guid,
       _guid('service_security_roles', 'ROLE_GLOBAL_ADMIN'), context_guid)
    )
    for e in entitlements:
      await _execute(
        conn,
        f"""INSERT INTO {_qt(MANIFEST_SCHEMA, 'system_accounts_entitlements')} ([key_guid], [ref_package_guid], [ref_user_guid], [ref_entitlement_guid], [ref_granted_context_guid], [pub_granted_on])
           VALUES (?, NULL, ?, ?, ?, SYSDATETIMEOFFSET())""",
        (_guid('system_accounts_entitlements', '%s.%s' % (user_guid, e['pub_name'])), user_guid, e['key_guid'], context_guid)
      )
    await _execute(conn, 'COMMIT TRANSACTION')
  except Exception:
    await _execute(conn, 'IF @@TRANCOUNT > 0 ROLLBACK TRANSACTION')
    raise
  print('  system_accounts_users: 1 (INTERACTIVE, enabled, %s)' % record.username)
  print('  system_accounts_identities: 1 (MICROSOFT)')
  print('  system_accounts_roles: 1 (ROLE_GLOBAL_ADMIN)')
  print('  system_accounts_entitlements: %d (%s)' % (len(entitlements), ', '.join(e['pub_name'] for e in entitlements)))
  print('Init admin complete.')


# =============================================================================
# login
# =============================================================================
#
# The 0.2.6 test of the sign-in flow against a running server (UNITY_URL,
# default http://localhost:8000), standard library only. It needs no
# database connection. It never prints a token.
#   1. Microsoft sign-in in the browser: authorization code with PKCE on the
#      consumers authority, the app registration ENTRA_CLIENT_ID, redirect
#      http://localhost:<port> (the public-client redirect init admin uses);
#      the code is exchanged for the id_token.
#   2. urn:auth:session:sign_in:1 with that id_token and a new fingerprint.
#   3. urn:public:public:version:1 with the bearer: answered.
#   4. urn:auth:session:refresh:1: a new bearer; the first bearer is now
#      refused (its session rotated) and the new one is answered.
#   5. urn:auth:session:sign_out:1: the new bearer is then refused.
# Each step prints PASS or FAIL with the HTTP status and the error, if any.
# =============================================================================

def _http(url: str, data: bytes | None, headers: dict) -> tuple[int, dict | None]:
  import urllib.request, urllib.error
  request = urllib.request.Request(url, data=data, headers=headers, method='POST' if data is not None else 'GET')
  try:
    with urllib.request.urlopen(request, timeout=30) as response:
      body = response.read()
      return response.status, json.loads(body) if body else None
  except urllib.error.HTTPError as e:
    body = e.read()
    try:
      return e.code, json.loads(body) if body else None
    except Exception:
      return e.code, None


def _rpc(base: str, urn: str, params: dict, bearer: str | None = None) -> tuple[int, dict | None]:
  headers = {'Content-Type': 'application/json'}
  if bearer is not None:
    headers['Authorization'] = 'Bearer ' + bearer
  return _http(base + '/rpc', json.dumps({'urn': urn, 'params': params}).encode('utf-8'), headers)


def _microsoft_id_token(client_id: str) -> str:
  import base64, hashlib, secrets, threading, urllib.parse, webbrowser
  from http.server import BaseHTTPRequestHandler, HTTPServer
  verifier = secrets.token_urlsafe(64)
  challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode('ascii')).digest()).rstrip(b'=').decode('ascii')
  state = secrets.token_urlsafe(16)
  received: dict = {}

  class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
      query = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query)
      if 'code' in query or 'error' in query:
        received.update({k: v[0] for k, v in query.items()})
      self.send_response(200)
      self.send_header('Content-Type', 'text/plain; charset=utf-8')
      self.end_headers()
      self.wfile.write(b'Sign-in received. You can close this window.')

    def log_message(self, *args):
      pass

  server = HTTPServer(('localhost', 0), Handler)
  redirect = 'http://localhost:%d' % server.server_port
  authority = 'https://login.microsoftonline.com/consumers/oauth2/v2.0'
  url = authority + '/authorize?' + urllib.parse.urlencode({
    'client_id': client_id, 'response_type': 'code', 'redirect_uri': redirect, 'response_mode': 'query',
    'scope': 'openid profile email', 'state': state, 'nonce': secrets.token_urlsafe(16),
    'code_challenge': challenge, 'code_challenge_method': 'S256', 'prompt': 'select_account'})
  thread = threading.Thread(target=lambda: [server.handle_request() for _ in range(3) if 'code' not in received and 'error' not in received], daemon=True)
  thread.start()
  print('Opening the browser to sign in...')
  webbrowser.open(url)
  thread.join(timeout=300)
  server.server_close()
  if received.get('state') != state or 'code' not in received:
    raise RuntimeError('Microsoft sign-in did not complete (%s)' % received.get('error', 'no answer'))
  status, body = _http(authority + '/token', urllib.parse.urlencode({
    'client_id': client_id, 'grant_type': 'authorization_code', 'code': received['code'], 'redirect_uri': redirect,
    'code_verifier': verifier, 'scope': 'openid profile email'}).encode('ascii'),
    {'Content-Type': 'application/x-www-form-urlencoded'})
  if status != 200 or not isinstance(body, dict) or not body.get('id_token'):
    raise RuntimeError('Microsoft token exchange answered %d (%s)' % (status, (body or {}).get('error', 'no id_token')))
  return body['id_token']


async def login(conn=None) -> None:
  client_id = os.getenv('ENTRA_CLIENT_ID')
  if not client_id:
    raise RuntimeError('ENTRA_CLIENT_ID not set')
  base = os.getenv('UNITY_URL', 'http://localhost:8000').rstrip('/')
  results: list[bool] = []

  def check(step: str, status: int, body, expect: int) -> bool:
    ok = status == expect
    error = body.get('error') if isinstance(body, dict) else None
    print('  %s %s: %d%s' % ('PASS' if ok else 'FAIL', step, status, (' ' + error) if error else ''))
    results.append(ok)
    return ok

  id_token = await asyncio.to_thread(_microsoft_id_token, client_id)
  fingerprint = str(uuid.uuid4())
  status, body = await asyncio.to_thread(_rpc, base, 'urn:auth:session:sign_in:1',
                                         {'provider': 'MICROSOFT', 'token': id_token, 'fingerprint': fingerprint})
  if not check('sign in', status, body, 200):
    return
  first = body['element']
  status, body = await asyncio.to_thread(_rpc, base, 'urn:public:public:version:1', {}, first['bearer'])
  check('version with the bearer', status, body, 200)
  status, body = await asyncio.to_thread(_rpc, base, 'urn:auth:session:refresh:1',
                                         {'refresh_token': first['refresh_token'], 'fingerprint': fingerprint})
  if not check('refresh', status, body, 200):
    return
  second = body['element']
  status, body = await asyncio.to_thread(_rpc, base, 'urn:public:public:version:1', {}, first['bearer'])
  check('the first bearer after refresh is refused', status, body, 401)
  status, body = await asyncio.to_thread(_rpc, base, 'urn:public:public:version:1', {}, second['bearer'])
  check('version with the new bearer', status, body, 200)
  status, body = await asyncio.to_thread(_rpc, base, 'urn:auth:session:sign_out:1',
                                         {'refresh_token': second['refresh_token'], 'fingerprint': fingerprint})
  check('sign out', status, body, 200)
  status, body = await asyncio.to_thread(_rpc, base, 'urn:public:public:version:1', {}, second['bearer'])
  check('the bearer after sign out is refused', status, body, 401)
  print('Login %s: %d of %d steps passed.' % ('complete' if all(results) else 'FAILED', sum(results), len(results)))
