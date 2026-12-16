"""The 0.2.5 rename, applied in place to a 0.2.4 database from the REPL (ran 2026-12-04).

  migrate 0.2.5            dry run: reads, plans, checks, writes nothing
  migrate 0.2.5 confirm    applies the plan in one transaction

A REPL command and not a .sql file because the keys are uuid5 by formula (the REPL's own
_guid), the aliases are populate's own generator, and the stored queries need a scoped
rewrite. Unwired from scripts/repl.py; kept until the setup module owns migrations.
Handoff: TheOracleMCP entry F052752C-2652-401B-ACF1-7C8DF9279E8E."""
from __future__ import annotations
import copy, re
from collections import Counter, defaultdict
from types import SimpleNamespace

from scriptlib import _build_procedure_body, _execute, _generate_alias, _guid, _query_json

VERSION_FROM, VERSION_TO = '0.2.4', '0.2.5'
PACKAGES = ('kernel', 'core', 'setup')
IDENT = re.compile(r'^[A-Za-z0-9_]+$')

# -- the name map --------------------------------------------------------------------------
# etg: every table loses contracts_; five also align a plural. dbo: ten tables.
ETG_PLURALS = {
  'db_constraint_columns': 'db_constraints_columns',
  'db_index_columns': 'db_indexes_columns',
  'primitives_enum_types': 'primitives_enums_types',
  'urn_domain_roles': 'urn_domains_roles',
  'urn_subdomain_entitlements': 'urn_subdomains_entitlements',
}
DBO_TABLES = {
  'service_package_dependencies': 'service_packages_dependencies',
  'service_package_tables': 'service_packages_tables',
  'service_security_role_groups': 'service_security_roles_groups',
  'system_organization_members': 'system_organizations_members',
  'system_sequence_allocations': 'system_audit_allocations',
  'system_sequences': 'system_audit_sequences',
  'system_user_entitlements': 'system_accounts_entitlements',
  'system_user_identities': 'system_accounts_identities',
  'system_user_roles': 'system_accounts_roles',
  'system_users': 'system_accounts_users',
}
# An operation is db:<table's domain>:<table's subdomain>:<topic>_<verb>:1.
# old 'domain:subdomain' -> (new 'domain:subdomain', noun), for every function of the group.
OP_GROUPS = {
  'account:identities': ('system:accounts', 'identity'),
  'account:organization_members': ('system:organizations', 'member'),
  'account:organizations': ('system:organizations', 'organization'),
  'account:user_entitlements': ('system:accounts', 'entitlement'),
  'account:user_roles': ('system:accounts', 'role'),
  'account:users': ('system:accounts', 'user'),
  'audit:tables': ('service:audit', 'table'),
  'audit:transactions': ('system:audit', 'transaction'),
  'discord:channels': ('system:discord', 'channel'),
  'discord:guilds': ('system:discord', 'guild'),
  'security:contexts': ('system:security', 'context'),
  'security:denials': ('system:security', 'denial'),
  'security:entitlements': ('service:security', 'entitlement'),
  'security:role_groups': ('service:security', 'role_group'),
  'security:roles': ('service:security', 'role'),
  'service:configuration': ('service:system', 'configuration'),
  'service:host': ('service:hosts', 'host'),
  'system:sequence': ('system:audit', 'sequence'),
  'workflow:definitions': ('service:workflow', 'definition'),
  'workflow:history': ('system:workflow', 'history'),
  'workflow:queue': ('system:workflow', 'queue'),
}
# The contracts operations were verb_noun; each is written out.
OP_EXPLICIT = {
  'db:contracts:db:check_physical_table_exists:1': 'db:contracts:db:physical_table_check:1',
  'db:contracts:db:check_table_has_package_column:1': 'db:contracts:db:package_column_check:1',
  'db:contracts:db:delete_manifest_row:1': 'db:service:packages:manifest_delete:1',
  'db:contracts:db:free_proc_cache:1': 'db:contracts:db:proc_cache_free:1',
  'db:contracts:db:list_fks_on_column:1': 'db:contracts:db:column_fk_list:1',
  'db:contracts:db:list_indexes_on_column:1': 'db:contracts:db:column_index_list:1',
  'db:contracts:db:list_manifest_rows:1': 'db:service:packages:manifest_read_all:1',
  'db:contracts:db:list_package_ext_columns:1': 'db:contracts:db:column_read_package_ext:1',
  'db:contracts:db:list_package_owned_tables:1': 'db:contracts:db:table_read_package_owned:1',
  'db:contracts:db:list_physical_tables:1': 'db:contracts:db:physical_table_list:1',
  'db:contracts:db:list_physical_tables_with_package_column:1': 'db:contracts:db:physical_table_list_with_package_column:1',
  'db:contracts:db:read_columns:1': 'db:contracts:db:column_read_all:1',
  'db:contracts:db:read_constraint_columns:1': 'db:contracts:db:constraint_column_read_all:1',
  'db:contracts:db:read_constraints:1': 'db:contracts:db:constraint_read_all:1',
  'db:contracts:db:read_index_columns:1': 'db:contracts:db:index_column_read_all:1',
  'db:contracts:db:read_indexes:1': 'db:contracts:db:index_read_all:1',
  'db:contracts:db:read_seed_column_projection:1': 'db:contracts:db:column_read_seed_projection:1',
  'db:contracts:db:read_seed_table_list:1': 'db:contracts:db:table_read_seed_list:1',
  'db:contracts:db:read_tables:1': 'db:contracts:db:table_read_all:1',
  'db:contracts:db:set_manifest_sealed:1': 'db:service:packages:manifest_seal:1',
  'db:contracts:db:update_statistics:1': 'db:contracts:db:statistics_update:1',
  'db:contracts:enums:read_all:1': 'db:contracts:primitives:enum_read_all:1',
  'db:contracts:modules:read_all:1': 'db:contracts:modules:module_read_all:1',
  'db:contracts:modules:read_dependencies:1': 'db:contracts:modules:dependency_read_all:1',
  'db:contracts:urn:read_functions:1': 'db:contracts:urn:function_read_all:1',
  'db:contracts:urn:read_grants:1': 'db:contracts:urn:grant_read_all:1',
}
# Operation models more than one operation uses keep their own word.
SHARED_OP_MODELS = {'host_key_input', 'sequence_issue_input', 'sequence_issue_output', 'workflow_queue_outcome_input'}
# Two names on service_system_configuration still carried an older table name and alias.
LEFTOVER_CONSTRAINTS = {'PK_system_configuration': 'PK_service_system_configuration', 'UQ_sc_key': 'UQ_ssc_key'}
FIXED_ACCOUNTS = ('service', 'anonymous', 'system')
DECLARE = re.compile(r'\[(dbo|etg)\]\.\[(\w+)\](?:\s+WITH\s*\([^)]*\))?\s+AS\s+\[(\w+)\]')


def new_table(schema: str, old: str) -> str:
  if schema == 'etg' and old.startswith('contracts_'):
    bare = old[len('contracts_'):]
    return ETG_PLURALS.get(bare, bare)
  return DBO_TABLES.get(old, old) if schema == 'dbo' else old


def new_op(op: str) -> str:
  if op in OP_EXPLICIT:
    return OP_EXPLICIT[op]
  ns, dom, sub, fn, ver = op.split(':')
  group = OP_GROUPS.get('%s:%s' % (dom, sub))
  if not group:
    return op
  return '%s:%s:%s_%s:%s' % (ns, group[0], group[1], fn, ver)


# -- key rules: a row's natural key from its own data and its parents' natural keys -----------
def _fmt(v) -> str:
  return ('1' if v else '0') if isinstance(v, bool) else str(v)


def _generic(cols: list[str], sep: str):
  def rule(d, c):
    parts = []
    for col in cols:
      if d[col] is None:
        raise KeyError(col)
      parts.append(c.nat(d[col]) if col.startswith('ref_') else _fmt(d[col]))
    return sep.join(parts)
  return rule


# Written out where the key is not one unique constraint. A table may have two: a seeded
# grant is keyed by the account's name, a run-time grant by the account's key.
WRITTEN = {
  'contracts_db_tables': [lambda d, c: '%s.%s' % (d['pub_schema'], d['pub_name'])],
  'contracts_db_columns': [lambda d, c: '%s.%s' % (c.nat(d['ref_table_guid']), d['pub_name'])],
  'contracts_db_indexes': [lambda d, c: '%s.%s' % (c.nat(d['ref_table_guid']), d['pub_name'])],
  'contracts_db_constraints': [lambda d, c: '%s.%s' % (c.nat(d['ref_table_guid']), d['pub_name'])],
  'contracts_db_index_columns': [lambda d, c: '%s.%s' % (c.nat(d['ref_index_guid']), c.row(d['ref_column_guid'])['pub_name'])],
  'contracts_db_constraint_columns': [lambda d, c: '%s.%s' % (c.nat(d['ref_constraint_guid']), c.row(d['ref_column_guid'])['pub_name'])],
  'contracts_db_procedures': [lambda d, c: '%s.%s' % (d['pub_schema'], d['pub_name'])],
  'contracts_entrypoints': [lambda d, c: d['pub_name']],
  'contracts_primitives_libraries_functions': [lambda d, c: d['pub_name']],
  'service_package_dependencies': [lambda d, c: '%s.%s' % (c.row(d['ref_package_guid'])['pub_name'], c.row(d['ref_dependency_guid'])['pub_name'])],
  'system_users': [lambda d, c: c.fixed[d['key_guid']]],
  'system_user_identities': [lambda d, c: '%s.%s' % (c.row(d['ref_provider_enum_guid'])['pub_name'], d['pub_subject'])],
  'system_user_roles': [
    lambda d, c: '%s.%s' % (c.nat(d['ref_user_guid']), c.row(d['ref_role_guid'])['pub_name']),
    lambda d, c: '%s.%s' % (c.key(d['ref_user_guid']), c.row(d['ref_role_guid'])['pub_name']),
  ],
  'system_user_entitlements': [
    lambda d, c: '%s.%s' % (c.nat(d['ref_user_guid']), c.row(d['ref_entitlement_guid'])['pub_name']),
    lambda d, c: '%s.%s' % (c.key(d['ref_user_guid']), c.row(d['ref_entitlement_guid'])['pub_name']),
  ],
}


def _unique_constraints(rows: dict) -> dict[str, list[list[str]]]:
  tables = {t['key_guid']: t['pub_name'] for t in rows['contracts_db_tables']}
  cols = {c['key_guid']: c['pub_name'] for c in rows['contracts_db_columns']}
  enums = {e['key_guid']: e['pub_name'] for e in rows['contracts_primitives_enums']}
  members = defaultdict(list)
  for x in rows['contracts_db_constraint_columns']:
    members[x['ref_constraint_guid']].append(x)
  out = defaultdict(list)
  for k in rows['contracts_db_constraints']:
    if enums[k['ref_kind_enum_guid']] == 'UNIQUE':
      out[tables[k['ref_table_guid']]].append([cols[x['ref_column_guid']] for x in sorted(members[k['key_guid']], key=lambda x: x['pub_ordinal'])])
  return out


def _discover(rows: dict):
  """Per row, the rule that reproduces its present key under the present table name.
  A row no rule reproduces was keyed at random (an account, a queue entry): its key stays."""
  by_key = {d['key_guid']: (t, d) for t, rs in rows.items() for d in rs}
  fixed = {d['key_guid']: n for d in rows.get('system_users', []) for n in FIXED_ACCOUNTS if _guid('system_users', n) == d['key_guid']}
  uniq = _unique_constraints(rows)
  candidates = {t: WRITTEN.get(t, []) + [_generic(cols, sep) for cols in uniq.get(t, []) for sep in ('.', ':')] for t in rows}
  nat, rule_of, busy = {}, {}, set()
  ctx = SimpleNamespace(fixed=fixed, row=lambda k: by_key[k][1], key=lambda k: k)

  def natural(k):
    if k in nat:
      return nat[k]
    if k in busy or k not in by_key:
      raise KeyError(k)
    busy.add(k)
    try:
      t, d = by_key[k]
      for rule in candidates[t]:
        try:
          n = rule(d, ctx)
        except (KeyError, TypeError):
          continue
        if _guid(t, n) == k:
          nat[k], rule_of[k] = n, rule
          return n
      raise KeyError(k)
    finally:
      busy.discard(k)

  ctx.nat = natural
  for k in by_key:
    try:
      natural(k)
    except KeyError:
      pass
  return rule_of, fixed


# -- names ---------------------------------------------------------------------------------
class Names:
  def __init__(self, rows: dict):
    declared = [(t['pub_schema'], new_table(t['pub_schema'], t['pub_name']), t) for t in rows['contracts_db_tables']]
    taken, self.tables = set(), {}
    for schema, name, t in sorted(declared, key=lambda x: (x[0], x[1])):   # populate's order
      alias = _generate_alias(name, taken)
      taken.add(alias)
      self.tables[t['pub_name']] = (schema, name, t['pub_alias'], alias)
    self.table = {o: v[1] for o, v in self.tables.items()}
    self.old_alias = {o: v[2] for o, v in self.tables.items()}
    self.alias = {v[2]: v[3] for v in self.tables.values()}
    self.ops = {o['pub_op']: new_op(o['pub_op']) for o in rows['contracts_db_operations']}
    self.op_models = self._op_models(rows)
    self.module_models = {m['pub_name']: self._module_model(m['pub_name']) for m in rows['contracts_modules_models']}
    renamed = sorted((o for o, n in self.table.items() if o != n), key=len, reverse=True)
    self._table_sql = re.compile(r'\[(dbo|etg)\]\.\[(%s)\]' % '|'.join(map(re.escape, renamed)))
    self._table_word = re.compile(r'(?<![A-Za-z0-9_])(%s)(?![A-Za-z0-9_])' % '|'.join(map(re.escape, renamed)))

  def _op_models(self, rows: dict) -> dict[str, str]:
    use = defaultdict(list)
    for o in rows['contracts_db_operations']:
      for side in ('input', 'output'):
        if o.get('ref_%s_model_guid' % side):
          use[o['ref_%s_model_guid' % side]].append((o['pub_op'], side))
    out = {}
    for m in rows['contracts_db_operations_models']:
      name, users = m['pub_name'], use[m['key_guid']]
      if name in SHARED_OP_MODELS or not users:
        out[name] = name
        continue
      # a model follows the operation it is named for, else the one operation that uses it
      named_for = [u for u in users if name in ('%s_%s_%s_%s' % (*u[0].split(':')[1:4], u[1]), '%s_%s' % (u[0].split(':')[3], u[1]))]
      op, side = (named_for or users)[0]
      out[name] = '%s_%s_%s_%s' % (*self.ops[op].split(':')[1:4], side)
    return out

  @staticmethod
  def _module_model(name: str) -> str:
    # <type> + _nullable + _elements + _output: the _item term goes, _items becomes _elements
    if name.endswith('_output'):
      name = re.sub(r'_item(?=(_nullable)?(_items)?_output$)', '', name)
      name = re.sub(r'_items_output$', '_elements_output', name)
    return re.sub(r'^decoration(?=$|_output$)', 'security_context_decoration', name)

  def sql(self, text):
    """Table names, then only the aliases this text declares for a registered table
    ([schema].[table] AS [alias]) and the derived names built on them ([alias_what]).
    A local alias that happens to equal a table's (sys.schemas AS [ss]) is left alone."""
    if not text:
      return text, {}
    mine = {a: self.alias[a] for _, table, a in DECLARE.findall(text) if self.old_alias.get(table) == a and self.alias[a] != a}
    text = self._table_sql.sub(lambda m: '[%s].[%s]' % (m.group(1), self.table[m.group(2)]), text)
    derived = {}
    if mine:
      def swap(m):
        if m.group(2):
          derived[m.group(1) + m.group(2)] = mine[m.group(1)] + m.group(2)
        return '[%s%s]' % (mine[m.group(1)], m.group(2) or '')
      text = re.sub(r'\[(%s)(_\w+)?\]' % '|'.join(sorted(mine, key=len, reverse=True)), swap, text)
    return text, derived

  def prose(self, text):
    if not text:
      return text
    text = self._table_word.sub(lambda m: self.table[m.group(1)], text)
    return re.sub(r'(?<![A-Za-z0-9_])contracts_(?=[a-z_]*\*)', '', text)

  def constraint(self, name: str, old_table: str) -> str:
    if name in LEFTOVER_CONSTRAINTS:
      return LEFTOVER_CONSTRAINTS[name]
    if name.startswith('PK_'):
      return 'PK_' + self.table[old_table] if name == 'PK_' + old_table else name
    prefix, alias, rest = (name.split('_', 2) + ['', ''])[:3]
    return '%s_%s_%s' % (prefix, self.tables[old_table][3], rest) if alias == self.tables[old_table][2] else name


def _rename(rows: dict, names: Names) -> dict:
  """A renamed copy of every row. key_guid and every reference still hold the old keys."""
  table_of = {t['key_guid']: t['pub_name'] for t in rows['contracts_db_tables']}
  model_of = {m['key_guid']: m['pub_name'] for m in rows['contracts_modules_models']}
  derived_of, out = defaultdict(dict), {}
  for t in sorted(rows, key=lambda t: t != 'contracts_db_operations'):   # operations first: they name the derived fields
    out[t] = []
    for d in rows[t]:
      d = copy.deepcopy(d)
      if t == 'contracts_db_tables':
        _, d['pub_name'], _, d['pub_alias'] = names.tables[d['pub_name']]
      elif t in ('contracts_db_constraints', 'contracts_db_indexes'):
        d['pub_name'] = names.constraint(d['pub_name'], table_of[d['ref_table_guid']])
      elif t == 'contracts_db_operations':
        d['pub_op'] = names.ops[d['pub_op']]
        d['pub_query_mssql'], derived = names.sql(d['pub_query_mssql'])
        if derived and d.get('ref_output_model_guid'):
          derived_of[d['ref_output_model_guid']].update(derived)
      elif t == 'contracts_db_operations_models':
        d['pub_name'] = names.op_models[d['pub_name']]
      elif t == 'contracts_db_operations_models_fields':
        d['pub_name'] = derived_of[d['ref_model_guid']].get(d['pub_name'], d['pub_name'])
      elif t == 'contracts_db_procedures':
        d['pub_body_mssql'], _ = names.sql(d['pub_body_mssql'])
      elif t == 'contracts_modules_models':
        if d['pub_name'] == 'decoration' and d.get('pub_notes'):
          d['pub_notes'] = re.sub(r'\bDecoration\b', 'SecurityContextDecoration', d['pub_notes'])
        d['pub_name'] = names.module_models[d['pub_name']]
      elif t == 'contracts_modules_models_fields':
        if model_of[d['ref_model_guid']].endswith('_output'):
          d['pub_name'] = {'value': 'element', 'item': 'element', 'items': 'elements'}.get(d['pub_name'], d['pub_name'])
      elif t == 'service_system_configuration' and d['pub_key'] == 'database_version':
        d['pub_value'] = VERSION_TO
      elif t == 'service_packages_manifest' and d['pub_name'] in PACKAGES:
        d['pub_version'] = VERSION_TO
      if d.get('pub_notes'):
        d['pub_notes'] = names.prose(d['pub_notes'])
      out[t].append(d)
  return out


def plan(rows: dict) -> SimpleNamespace:
  """Everything the migration will do, computed from the rows as read. Pure: no database."""
  rule_of, fixed = _discover(rows)
  names = Names(rows)
  renamed = _rename(rows, names)
  by_key = {d['key_guid']: (t, d) for t, rs in renamed.items() for d in rs}
  nat = {}
  ctx = SimpleNamespace(fixed=fixed, row=lambda k: by_key[k][1])

  def natural(k):
    if k not in nat:
      nat[k] = rule_of[k](by_key[k][1], ctx)
    return nat[k]

  def key(k):
    return _guid(names.table[by_key[k][0]], natural(k)) if k in rule_of else k

  ctx.nat, ctx.key = natural, key
  keymap = {k: key(k) for k in by_key if key(k) != k}
  updates = []
  for t, rs in rows.items():
    for old, new in zip(rs, renamed[t]):
      changed = {c: v for c, v in new.items() if old[c] != v}
      if changed:
        updates.append((names.tables[t][0], t, old['key_guid'], changed))
  unruled = Counter(t for t, rs in rows.items() for d in rs if d['key_guid'] not in rule_of)
  return SimpleNamespace(names=names, renamed=renamed, keymap=keymap, updates=updates, unruled=unruled,
                         procedures=[d for d in renamed.get('contracts_db_procedures', [])])


# -- the database --------------------------------------------------------------------------
_TABLES = """SELECT s.name AS [schema], t.name AS [name]
   FROM sys.tables t JOIN sys.schemas s ON t.schema_id = s.schema_id
   WHERE s.name IN ('dbo', 'etg') AND NOT EXISTS (
     SELECT 1 FROM sys.extended_properties ep
     WHERE ep.class = 1 AND ep.major_id = t.object_id AND ep.minor_id = 0 AND ep.name = 'microsoft_database_tools_support')
   FOR JSON PATH"""
_CONSTRAINTS = """SELECT s.name AS [schema], t.name AS [table], o.name AS [name]
   FROM sys.objects o JOIN sys.tables t ON o.parent_object_id = t.object_id JOIN sys.schemas s ON t.schema_id = s.schema_id
   WHERE o.type IN ('PK', 'UQ', 'F', 'C') AND s.name IN ('dbo', 'etg')
   FOR JSON PATH"""
_INDEXES = """SELECT s.name AS [schema], t.name AS [table], i.name AS [name]
   FROM sys.indexes i JOIN sys.tables t ON i.object_id = t.object_id JOIN sys.schemas s ON t.schema_id = s.schema_id
   WHERE i.type > 0 AND i.is_primary_key = 0 AND i.is_unique_constraint = 0 AND s.name IN ('dbo', 'etg')
   FOR JSON PATH"""
_GUID_COLUMNS = """SELECT s.name AS [schema], t.name AS [table], c.name AS [name]
   FROM sys.columns c JOIN sys.tables t ON c.object_id = t.object_id JOIN sys.schemas s ON t.schema_id = s.schema_id
   WHERE c.system_type_id = 36 AND s.name IN ('dbo', 'etg')
   FOR JSON PATH"""


def _q(*parts: str) -> str:
  for p in parts:
    if not IDENT.match(p):
      raise ValueError('not a plain identifier: %r' % p)
  return '.'.join('[%s]' % p for p in parts)


async def _catalog(conn) -> SimpleNamespace:
  tables = {(t['schema'], t['name']) for t in await _query_json(conn, _TABLES)}
  return SimpleNamespace(
    tables=tables,
    constraints=[(c['schema'], c['table'], c['name']) for c in await _query_json(conn, _CONSTRAINTS) if (c['schema'], c['table']) in tables],
    indexes=[(i['schema'], i['table'], i['name']) for i in await _query_json(conn, _INDEXES) if (i['schema'], i['table']) in tables],
    guid_columns=[(c['schema'], c['table'], c['name']) for c in await _query_json(conn, _GUID_COLUMNS) if (c['schema'], c['table']) in tables],
  )


def _check(rows: dict, p: SimpleNamespace, cat: SimpleNamespace) -> list[str]:
  """Reasons not to run. Empty means the plan is safe to apply."""
  problems = []
  names = p.names
  declared = {(t['pub_schema'], t['pub_name']) for t in rows['contracts_db_tables']}
  if declared != cat.tables:
    problems.append('declared tables differ from the physical ones: %s' % sorted(declared ^ cat.tables)[:6])
  table_of = {t['key_guid']: t['pub_name'] for t in rows['contracts_db_tables']}
  decl_names = {(table_of[d['ref_table_guid']], d['pub_name']) for t in ('contracts_db_constraints', 'contracts_db_indexes') for d in rows[t]}
  phys_names = {(t, n) for _, t, n in cat.constraints + cat.indexes}
  if decl_names != phys_names:
    problems.append('declared constraints and indexes differ from the physical ones: %s' % sorted(decl_names ^ phys_names)[:6])
  etg_unruled = {t: n for t, n in p.unruled.items() if names.tables[t][0] == 'etg'}
  if etg_unruled:
    problems.append('etg rows whose key no formula reproduces: %s' % etg_unruled)
  # A package's row in a renamed table is keyed by formula; one that is not would keep a key the code no longer computes.
  # Package data is the export set only: a run-time row (a sequence allocation) carries a package guid and a random key.
  export = {table_of[d['ref_table_guid']] for d in rows['service_package_tables']}
  seeded = Counter(t for t, rs in rows.items() if t in export and names.table[t] != t for d in rs
                   if d.get('ref_package_guid') and d['key_guid'] not in p.keymap)
  if seeded:
    problems.append('package rows of renamed tables that would keep their key: %s' % dict(seeded))
  all_keys = {d['key_guid'] for rs in rows.values() for d in rs}
  after = [p.keymap.get(k, k) for k in all_keys]
  if len(set(after)) != len(after):
    problems.append('new keys collide')
  aliases = [v[3] for v in names.tables.values()]
  if len(set(aliases)) != len(aliases):
    problems.append('new aliases collide')
  new_names = [(v[0], v[1]) for v in names.tables.values()]
  if len(set(new_names)) != len(new_names):
    problems.append('new table names collide')
  return problems


def _report(rows: dict, p: SimpleNamespace, cat: SimpleNamespace) -> None:
  names = p.names
  renamed = [(v[0], o, v[1]) for o, v in sorted(names.tables.items()) if o != v[1]]
  moved = Counter()
  for t, rs in rows.items():
    moved[t] = sum(1 for d in rs if d['key_guid'] in p.keymap)
  cons = sum(1 for _, t, n in cat.constraints if names.constraint(n, t) != n)
  idx = sum(1 for _, t, n in cat.indexes if names.constraint(n, t) != n)
  print('  tables: %d declared, %d renamed; aliases changed: %d' % (len(names.tables), len(renamed), sum(1 for v in names.tables.values() if v[2] != v[3])))
  print('  constraints renamed: %d of %d; indexes renamed: %d of %d' % (cons, len(cat.constraints), idx, len(cat.indexes)))
  print('  operations renamed: %d of %d' % (sum(1 for o, n in names.ops.items() if o != n), len(names.ops)))
  print('  rows: %d; keys changed: %d; rows with a changed value: %d' % (sum(len(rs) for rs in rows.values()), len(p.keymap), len(p.updates)))
  print('  %-46s %-40s %6s %6s %6s' % ('table', 'becomes', 'rows', 're-key', 'kept'))
  for t in sorted(rows, key=lambda t: (names.tables[t][0], t)):
    schema, new = names.tables[t][0], names.tables[t][1]
    print('  %-46s %-40s %6d %6d %6d' % ('%s.%s' % (schema, t), new if new != t else '.', len(rows[t]), moved[t], len(rows[t]) - moved[t]))


async def migrate(conn, confirm: bool = False) -> None:
  version = await _query_json(conn, "SELECT [pub_value] FROM [dbo].[service_system_configuration] WHERE [pub_key] = 'database_version' FOR JSON PATH")
  if not version or version[0]['pub_value'] != VERSION_FROM:
    print('Error: this migrates a %s database; database_version is %s' % (VERSION_FROM, version[0]['pub_value'] if version else 'not set'))
    return
  print('Reading...')
  cat = await _catalog(conn)
  declared = await _query_json(conn, 'SELECT [pub_schema], [pub_name] FROM [etg].[contracts_db_tables] FOR JSON PATH')
  rows = {}
  for t in sorted(declared, key=lambda t: (t['pub_schema'], t['pub_name'])):
    rows[t['pub_name']] = await _query_json(conn, 'SELECT * FROM %s FOR JSON PATH, INCLUDE_NULL_VALUES' % _q(t['pub_schema'], t['pub_name']))
  if len(rows) != len(declared):
    print('Error: a table name is declared in both schemas')
    return
  p = plan(rows)
  names = p.names
  _report(rows, p, cat)
  problems = _check(rows, p, cat)
  for line in problems:
    print('  PROBLEM: %s' % line)
  if problems:
    print('Nothing written.')
    return
  if not confirm:
    print('Dry run: nothing written. "migrate %s confirm" applies it.' % VERSION_TO)
    return

  print('Applying in one transaction...')
  await _execute(conn, 'SET XACT_ABORT ON')
  await _execute(conn, 'BEGIN TRANSACTION')
  try:
    # Foreign keys off while the keys move; switched back on WITH CHECK below, which is the proof.
    for schema, table in sorted(cat.tables):
      await _execute(conn, 'ALTER TABLE %s NOCHECK CONSTRAINT ALL' % _q(schema, table))
    for schema, table, key, changed in p.updates:
      cols = list(changed)
      await _execute(conn, 'UPDATE %s SET %s WHERE [key_guid] = ?' % (_q(schema, table), ', '.join('%s = ?' % _q(c) for c in cols)),
                     tuple(changed[c] for c in cols) + (key,))
    print('  values: %d rows' % len(p.updates))
    await _execute(conn, 'CREATE TABLE #keymap ([old_guid] UNIQUEIDENTIFIER NOT NULL PRIMARY KEY, [new_guid] UNIQUEIDENTIFIER NOT NULL)')
    pairs = sorted(p.keymap.items())
    for i in range(0, len(pairs), 500):
      chunk = pairs[i:i + 500]
      await _execute(conn, 'INSERT INTO #keymap ([old_guid], [new_guid]) VALUES %s' % ', '.join('(?, ?)' for _ in chunk),
                     tuple(v for pair in chunk for v in pair))
    touched = 0
    for schema, table, column in sorted(cat.guid_columns):
      touched += await _execute(conn, 'UPDATE t SET t.%s = m.[new_guid] FROM %s AS t JOIN #keymap AS m ON m.[old_guid] = t.%s' % (
        _q(column), _q(schema, table), _q(column)))
    print('  keys: %d mapped, %d values rewritten in %d columns' % (len(pairs), touched, len(cat.guid_columns)))
    for schema, table, name in sorted(cat.indexes):
      if names.constraint(name, table) != name:
        await _execute(conn, 'EXEC sp_rename ?, ?, ?', ('%s.%s.%s' % (schema, table, name), names.constraint(name, table), 'INDEX'))
    for schema, table, name in sorted(cat.constraints):
      if names.constraint(name, table) != name:
        await _execute(conn, 'EXEC sp_rename ?, ?, ?', ('%s.%s' % (schema, name), names.constraint(name, table), 'OBJECT'))
    for old, (schema, new, _, _) in sorted(names.tables.items()):
      if old != new:
        await _execute(conn, 'EXEC sp_rename ?, ?, ?', ('%s.%s' % (schema, old), new, 'OBJECT'))
    print('  renamed: tables, constraints, indexes')
    for proc in p.procedures:   # their bodies name the renamed tables
      await _execute(conn, _build_procedure_body(proc))
    print('  procedures: %d' % len(p.procedures))
    for schema, table in sorted(cat.tables):
      await _execute(conn, 'ALTER TABLE %s WITH CHECK CHECK CONSTRAINT ALL' % _q(schema, names.tables[table][1]))
    print('  constraints: every table checked')
    after = await _catalog(conn)
    want_tables = {(v[0], v[1]) for v in names.tables.values()}
    want_names = {(names.tables[t][1], names.constraint(n, t)) for _, t, n in cat.constraints + cat.indexes}
    if after.tables != want_tables or {(t, n) for _, t, n in after.constraints + after.indexes} != want_names:
      raise RuntimeError('the catalog does not hold the planned names')
    await _execute(conn, 'DROP TABLE #keymap')
    await _execute(conn, 'COMMIT TRANSACTION')
  except Exception:
    await _execute(conn, 'IF @@TRANCOUNT > 0 ROLLBACK TRANSACTION')
    print('Rolled back: nothing changed.')
    raise
  finally:
    await _execute(conn, 'SET XACT_ABORT OFF')
  print('Migrated to %s. Next: boot, populate, make installer, make package.' % VERSION_TO)
