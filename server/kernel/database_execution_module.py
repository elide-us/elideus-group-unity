import ast, asyncio, logging, os, re, uuid

from concurrent.futures import ThreadPoolExecutor
from collections import Counter, deque
from typing import Any, Awaitable, Callable
from fastapi import FastAPI
from pydantic import BaseModel

from . import AccessDenied, BaseModule, SecurityContext
from .environment_variables_module import EnvironmentVariablesModule
from server.helpers import deterministic_guid, discover_classes, pascal_to_snake, snake_to_pascal
from .database_execution_providers import BaseDatabaseTransactionProvider, EngineQueries, EngineStructure, EngineTable

logger = logging.getLogger(__name__.split('.')[-1])

# ----------------------------------------------------------------------------
# GraphRows (future model): Defined here as a stub until the Setup package
# generates Pydantic models from the database.
# ----------------------------------------------------------------------------
# The graph as the rows hold it: what each read answers, as it answers it.
# DatabaseOperationsModule reads them; the shapes are those operations' models.
# ----------------------------------------------------------------------------

class GraphRows(BaseModel):
  packages: list[dict]
  package_dependencies: list[dict]
  components: list[dict]
  component_dependencies: list[dict]
  modules: list[dict]
  module_dependencies: list[dict]
  module_operations: list[dict]
  functions: list[dict]
  models: list[dict]
  module_model_fields: list[dict]
  operations: list[dict]
  operation_models: list[dict]
  operation_fields: list[dict]
  tables: list[dict]
  columns: list[dict]
  indexes: list[dict]
  constraints: list[dict]
  constraint_columns: list[dict]
  types: list[dict]
  enums: list[dict]
  namespaces: list[dict]
  domains: list[dict]
  subdomains: list[dict]
  urns: list[dict]
  grants: list[dict]
  channels: list[dict]
  roles: list[dict]
  entitlements: list[dict]
  routes: list[dict]


# ----------------------------------------------------------------------------
# The graph's answers (future models): Defined here as stubs until the Setup
# package generates Pydantic models from the database.
# ----------------------------------------------------------------------------

class GraphField(BaseModel):
  name: str
  type: str
  is_nullable: bool
  is_collection: bool
  default: str | None
  max_length: int | None


# One edge as one end sees it: direction is OUT or IN, node the other end.
class GraphEdge(BaseModel):
  direction: str
  relation: str
  kind: str
  node: str


class GraphNode(BaseModel):
  kind: str
  name: str
  package: str | None
  notes: str | None
  input: list[GraphField]
  output: list[GraphField]
  edges: list[GraphEdge]
  engine: EngineTable | None


class GraphRule(BaseModel):
  name: str
  text: str


class GraphPackage(BaseModel):
  name: str
  version: str
  depends_on: list[str]


# implemented_by names the modules that inherit from this one: for a provider
# contract, its engines and services.
class GraphModule(BaseModel):
  name: str
  role: str | None
  path: str | None
  is_abstract: bool
  implemented_by: list[str]
  depends_on: list[str]
  functions: list[str]
  operations: list[str]


class GraphComponent(BaseModel):
  name: str
  package: str
  responsibility: str | None
  depends_on: list[str]
  modules: list[GraphModule]


class GraphStructure(BaseModel):
  packages: list[GraphPackage]
  roles: list[GraphRule]
  edges: list[GraphRule]
  rules: list[GraphRule]
  components: list[GraphComponent]


class PackageFile(BaseModel):
  path: str
  source: str


# One declared row: table is <schema>.<name>, data its columns as a package
# file carries them.
class PackageRow(BaseModel):
  table: str
  data: dict


class GraphFinding(BaseModel):
  rule: str
  place: str
  text: str


class PackageReport(BaseModel):
  package: str
  is_compliant: bool
  findings: list[GraphFinding]
  unchecked: list[str]
  components: list[GraphComponent]
  existing: list[GraphRule]


# ----------------------------------------------------------------------------
# Reflection
# ----------------------------------------------------------------------------
# Derives the module rows from source text: what populate writes and what a
# package is checked against, so the two can never disagree. It parses and
# never imports or runs. Every refusal is collected as a finding: populate
# raises on any, the package check answers them all.
#
#   - Every class that descends from BaseModule, BaseProvider or BaseWorker,
#     the composed providers (*Provider classes that stand alone) included,
#     plus the kernel SERVICES: the files at the server root and main.py, which
#     exist before and around the modules, listed and never loaded as modules.
#   - A function is recorded ONCE, on the class that declares it. A subclass
#     method of the same name implements that contract, it is no new row; its
#     signature must match.
#   - A function takes ONE input model (its parameters as fields) and returns
#     ONE output model (one field: element or elements). void is the empty
#     model. Models are shared by shape, one row per shape.
#   - An annotation the type graph cannot express (dict, Any, tuple, a type
#     object, a live handle) is JSON_DOC with a DEFECT note on the function
#     row. Those are the evolution backlog.
#   - Edges: REQUIRES per get_module() call and per constructor parameter
#     annotated with a reflected class; INHERITS per base class; and one edge
#     to each database operation a class names.
#   - Ownership follows the folder, server/<package>/. A shared model belongs
#     to the first package that used it: packages are walked in install order,
#     so no package owns a model an earlier one references.
# ----------------------------------------------------------------------------

PY_TO_TYPE = {"str": "STRING", "int": "INT32", "bool": "BOOL", "float": "FLOAT64", "bytes": "BINARY", "UUID": "UUID"}
UNTYPED_NAMES = {"dict", "Any", "tuple", "IntEnum", "T", "type", "BaseModule", "BaseDatabaseTransactionProvider",
                 "FastAPI", "Request", "Response", "JSONResponse", "Exception"}   # live handles of the process root and lifespan: DEFECT placeholders
COLLECTION_NAMES = {"list", "set", "Iterable"}
RECORD_BASE = "BaseModel"
ROOT_BASES = ("BaseModule", "BaseProvider", "BaseWorker")
OPERATION_NAME = re.compile(r"db:[a-z0-9_]+:[a-z0-9_]+:[a-z0-9]+(_[a-z0-9]+)+:[0-9]+")
SQL_TEXT = re.compile(r"\s*(SELECT\s.*\sFROM\s|INSERT\s+INTO\s|UPDATE\s.*\sSET\s|DELETE\s+FROM\s|MERGE\s+(INTO\s)?|TRUNCATE\s+TABLE\s|(CREATE|ALTER|DROP)\s+(TABLE|VIEW|INDEX|PROC|SCHEMA|TRIGGER))", re.IGNORECASE | re.DOTALL)


def _function_defs(node) -> list:
  return [n for n in node.body if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))]


class ReflectedSlot:
  """One typed slot: primitive or model, nullable, collection; the source
  annotation text is kept when the slot is a DEFECT placeholder."""
  def __init__(self, kind: str, target: str, nullable: bool = False, collection: bool = False, note: str | None = None):
    self.kind, self.target, self.nullable, self.collection, self.note = kind, target, nullable, collection, note

  def shape(self):
    return (self.kind, self.target, self.nullable, self.collection)


class ReflectedField:
  def __init__(self, name: str, slot: ReflectedSlot, default: str | None = None):
    self.name, self.slot, self.default = name, slot, default

  def shape(self):
    return (self.name,) + self.slot.shape() + (self.default,)


class Reflection:
  """The reflected rows of a source tree, before anything is merged. sources is
  {path: text}; packages is {folder name: package key}, in install order."""
  def __init__(self, sources: dict[str, str], packages: dict[str, str]):
    self.sources = sources
    self.packages = packages
    self.classes: dict[str, dict] = {}     # name -> {owner, path, bases, abstract, node}
    self.order: list[str] = []
    self.models: dict[str, dict] = {}      # name -> {owner, fields, notes}
    self.by_shape: dict[tuple, str] = {}
    self.records: dict[str, str] = {"DBRequest": "db_request"}
    self.functions: list[dict] = []
    self.edges: set[tuple[str, str, str]] = set()   # (module, dependency, kind)
    self.operations: set[tuple[str, str]] = set()   # (module, operation name)
    self.violations: list[str] = []
    self.faults: list[GraphFinding] = []
    self._roots: dict[str, str | None] = {}
    self._components: dict[str, str | None] = {}
    self._members: Counter = Counter()
    self._files: set[str] = set()
    kernel = next(iter(packages.values()))
    self._add_model("void", kernel, [], "The empty model: a function with no parameters takes it, a function that returns nothing returns it.")
    self._add_model("db_request", kernel, [
      ReflectedField("op", ReflectedSlot("type", "STRING")),
      ReflectedField("params", ReflectedSlot("type", "JSON_DOC", note="dict")),
      ReflectedField("context", ReflectedSlot("model", "security_context")),
    ], "DBRequest (dataclass): the named-operation request DatabaseOperationsModule dispatches, under a security context.")
    duplicates: list[tuple[str, str]] = []
    for name, owner in packages.items():
      duplicates += self._collect_classes(name, owner)
    self._register_records()
    for name in list(self.order):
      if self.root(name) is None and not name.endswith("Provider") and not self.is_service(name):   # composed providers stand alone
        del self.classes[name]
        self.order.remove(name)
    for name, path in duplicates:
      if name in self.classes or name in self.records:
        self._fault("name", path, "the class %s is already defined in another file; module rows are keyed by class name" % name)
    # The family is settled: each class's component is derived once.
    self._files = {c["path"] for c in self.classes.values()}
    self._components = {name: self._component(name) for name in self.order}
    self._members = Counter(self._components.values())
    declared: dict[str, dict[str, tuple]] = {}   # class -> {function: (input, output)}
    for name in self.order:
      self._reflect_class(name, declared)
    for edge in sorted(self.edges):
      if edge[1] not in self.classes:
        self._fault("edge", self.classes[edge[0]]["path"], "%s depends on %s, which is not a reflected module" % edge[:2])
        self.edges.discard(edge)
    self._classify_edges()

  def _fault(self, rule: str, place: str, text: str) -> None:
    self.faults.append(GraphFinding(rule=rule, place=place, text=text))

  # -- Classes ---------------------------------------------------------------

  def _paths(self, package: str) -> list[str]:
    folder = "server/%s/" % package
    paths = [folder + "__init__.py"]
    if package == next(iter(self.packages)):
      # The kernel services live beside the packages, at the server root, and
      # the process entry main.py beside server/. Every file counts, class or not.
      paths += ["main.py"] + sorted(p for p in self.sources if is_root_file(p) and p not in ("main.py", "server/__init__.py"))
    inside = sorted(p[len(folder):] for p in self.sources if p.startswith(folder))
    paths += [folder + p for p in inside if "/" not in p and p.endswith("_module.py")]
    for sub in sorted({p.split("/")[0] for p in inside if "/" in p and p.split("/")[0].endswith("_providers")}):
      # every file in a providers folder counts (a registry beside the channels is a module too), class or not
      paths.append(folder + sub + "/__init__.py")
      paths += [folder + p for p in inside if p.startswith(sub + "/") and p.count("/") == 1 and not p.endswith("/__init__.py")]
    return [p for p in paths if p in self.sources]

  def _collect_classes(self, package: str, owner: str) -> list[tuple[str, str]]:
    duplicates = []
    for path in self._paths(package):
      try:
        tree = ast.parse(self.sources[path])
      except SyntaxError as e:
        self._fault("syntax", path, "line %s does not parse: %s" % (e.lineno, e.msg))
        continue
      class_defs = [n for n in tree.body if isinstance(n, ast.ClassDef)]
      if not class_defs and is_root_file(path):
        # A module file with no class takes its class identity from the filename;
        # its module-level functions are its callable surface.
        stem = path.rsplit("/", 1)[-1].removesuffix(".py")
        class_defs = [ast.ClassDef(name=snake_to_pascal(stem), bases=[], keywords=[], body=_function_defs(tree), decorator_list=[])]
      for cls in class_defs:
        bases = [b.id for b in cls.bases if isinstance(b, ast.Name)]
        abstract = "ABC" in bases or any(isinstance(d, ast.Name) and d.id == "abstractmethod" for fn in _function_defs(cls) for d in fn.decorator_list)
        if cls.name in self.classes:
          duplicates.append((cls.name, path))
          continue
        self.classes[cls.name] = {"owner": owner, "path": path, "bases": bases, "abstract": abstract, "node": cls}
        self.order.append(cls.name)
    return duplicates

  def ancestors(self, name: str) -> list[str]:
    out, pending = {}, deque(self.classes[name]["bases"])
    while pending:
      b = pending.popleft()
      if b in self.classes and b not in out:
        out[b] = None
        pending.extend(self.classes[b]["bases"])
    return list(out)

  def root(self, name: str) -> str | None:
    if name not in self._roots:
      self._roots[name] = next((n for n in [name] + self.ancestors(name) if n in ROOT_BASES), None)
    return self._roots[name]

  def is_service(self, name: str) -> bool:
    return is_root_file(self.classes[name]["path"])

  # -- Models ----------------------------------------------------------------

  def _add_model(self, name: str, owner: str, fields: list, notes: str | None = None) -> str:
    if name in self.models:
      self._fault("name", name, "module model name collision: %s" % name)
      return name
    self.models[name] = {"owner": owner, "fields": fields, "notes": notes}
    self.by_shape.setdefault(tuple(f.shape() for f in fields), name)
    return name

  def _model_for(self, fields: list, suffix: str, owner: str, place: str) -> str:
    shape = tuple(f.shape() for f in fields)
    if shape in self.by_shape:
      return self.by_shape[shape]
    if suffix == "input":
      name = "_".join(f.name for f in fields) + "_input"
    else:
      slot = fields[0].slot
      name = slot.target.lower() + ("_nullable" if slot.nullable else "") + ("_elements" if slot.collection else "") + "_output"
    if name in self.models:
      self._fault("name", place, "%s exists with other types: the same parameter names need the same types everywhere" % name)
      return name
    return self._add_model(name, owner, fields)

  def _register_records(self) -> None:
    # Names register first, so a model may reference one defined later; the
    # classes leave the module family afterwards.
    records = [n for n in self.order if RECORD_BASE in self.classes[n]["bases"]]
    for name in records:
      self.records[name] = pascal_to_snake(name)
    for name in records:
      info = self.classes[name]
      fields = []
      for node in info["node"].body:
        if not isinstance(node, ast.AnnAssign) or not isinstance(node.target, ast.Name):
          continue
        place = "%s %s.%s" % (info["path"], name, node.target.id)
        slot = self._parse_annotation(node.annotation, place)
        if slot is None:
          self._fault("type", place, "a model field cannot be None-typed")
          continue
        fields.append(ReflectedField(node.target.id, slot, self._default_literal(node.value, place)))
      self._add_model(self.records[name], info["owner"], fields, "%s (pydantic): %s" % (name, info["path"]))
      del self.classes[name]
      self.order.remove(name)

  def _parse_annotation(self, node, place: str) -> ReflectedSlot | None:
    """Annotation AST -> slot, or None for void. What has no type is a finding and stands as JSON_DOC."""
    if node is None or (isinstance(node, ast.Constant) and node.value is None):
      return None
    if isinstance(node, ast.Constant) and isinstance(node.value, str):
      return self._parse_annotation(ast.Name(id=node.value), place)
    if isinstance(node, ast.Name):
      if node.id in PY_TO_TYPE:
        return ReflectedSlot("type", PY_TO_TYPE[node.id])
      if node.id in self.records:
        return ReflectedSlot("model", self.records[node.id])
      if node.id in UNTYPED_NAMES:
        return ReflectedSlot("type", "JSON_DOC", note=node.id)
      return self._untyped(node, place, "unmapped annotation name")
    if isinstance(node, ast.BinOp) and isinstance(node.op, ast.BitOr):
      for other, none in ((node.left, node.right), (node.right, node.left)):
        if isinstance(none, ast.Constant) and none.value is None:
          slot = self._parse_annotation(other, place) or self._untyped(node, place, "a union of None alone")
          slot.nullable = True
          return slot
      return self._untyped(node, place, "union without None")
    if isinstance(node, ast.Attribute) and isinstance(node.value, ast.Name) and node.value.id == "uuid" and node.attr == "UUID":
      return ReflectedSlot("type", "UUID")   # uuid.UUID is the registry's UUID primitive
    if isinstance(node, ast.Subscript) and isinstance(node.value, ast.Name):
      if node.value.id in COLLECTION_NAMES:
        inner = self._parse_annotation(node.slice, place) or self._untyped(node, place, "a collection of None")
        if inner.collection:
          return self._untyped(node, place, "nested collection")
        inner.collection = True
        return inner
      if node.value.id in ("dict", "Dict", "type", "Type"):
        return ReflectedSlot("type", "JSON_DOC", note=ast.unparse(node))
    return self._untyped(node, place, "unmapped annotation")

  def _untyped(self, node, place: str, reason: str) -> ReflectedSlot:
    text = ast.unparse(node)
    self._fault("type", place, "%s: %s" % (reason, text))
    return ReflectedSlot("type", "JSON_DOC", note=text)

  def _default_literal(self, node, place: str) -> str | None:
    if node is None or (isinstance(node, ast.Constant) and node.value is None):
      return None
    if isinstance(node, ast.Constant):
      return str(node.value)
    self._fault("type", place, "non-constant default %s" % ast.unparse(node))
    return None

  # -- Functions and edges ---------------------------------------------------

  def _reflect_class(self, name: str, declared: dict[str, dict[str, tuple]]) -> None:
    info = self.classes[name]
    cls, owner = info["node"], info["owner"]
    inherited: dict[str, tuple] = {}
    for a in reversed(self.ancestors(name)):
      inherited.update(declared.get(a, {}))
    declared[name] = {}
    for fn in _function_defs(cls):
      if fn.name.startswith("_"):
        continue
      input_model, output_model, note = self._signature(name, fn, owner)
      if fn.name in inherited:
        if inherited[fn.name] != (input_model, output_model):
          self._fault("contract", "%s %s.%s" % (info["path"], name, fn.name), "overrides %s with a different signature" % (inherited[fn.name],))
        continue   # an implementation of the inherited contract, not a new row
      declared[name][fn.name] = (input_model, output_model)
      self.functions.append({"module": name, "name": fn.name, "is_async": isinstance(fn, ast.AsyncFunctionDef),
                             "input": input_model, "output": output_model, "owner": owner, "notes": note})
    for node in ast.walk(cls):
      if (isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr == "get_module"
          and node.args and isinstance(node.args[0], ast.Name)):
        self.edges.add((name, node.args[0].id, "REQUIRES"))
      if isinstance(node, ast.Constant) and isinstance(node.value, str) and OPERATION_NAME.fullmatch(node.value):
        self.operations.add((name, node.value))
    for fn in _function_defs(cls):
      if fn.name == "__init__":
        for a in fn.args.args:
          if isinstance(a.annotation, ast.Name) and a.annotation.id in self.classes:
            self.edges.add((name, a.annotation.id, "REQUIRES"))
    for b in info["bases"]:
      if b in self.classes:
        self.edges.add((name, b, "INHERITS"))

  def _signature(self, cls_name: str, fn, owner: str) -> tuple[str, str, str | None]:
    """(input model, output model, defect note) of one function."""
    place = "%s %s.%s" % (self.classes[cls_name]["path"], cls_name, fn.name)
    notes, fields = [], []
    args = fn.args
    positional = args.posonlyargs + args.args
    defaults = [None] * (len(positional) - len(args.defaults)) + list(args.defaults)
    for a, d in list(zip(positional, defaults)) + list(zip(args.kwonlyargs, args.kw_defaults)):
      if a.arg == "self":
        continue
      if a.annotation is None:
        self._fault("type", place, "parameter %s has no annotation" % a.arg)
        continue
      slot = self._parse_annotation(a.annotation, place) or self._untyped(a.annotation, place, "a parameter of None alone")
      if slot.note:
        notes.append("param %s: %s" % (a.arg, ast.unparse(a.annotation)))
      fields.append(ReflectedField(a.arg, slot, self._default_literal(d, place)))
    if args.vararg is not None:
      self._fault("type", place, "*%s is not representable" % args.vararg.arg)
    if args.kwarg is not None:
      slot = self._parse_annotation(args.kwarg.annotation, place) or ReflectedSlot("type", "JSON_DOC")
      notes.append("param **%s: %s" % (args.kwarg.arg, ast.unparse(args.kwarg.annotation) if args.kwarg.annotation else "untyped"))
      fields.append(ReflectedField(args.kwarg.arg, slot))
    input_model = "void" if not fields else self._model_for(fields, "input", owner, place)
    ret = self._parse_annotation(fn.returns, place)
    if ret is None:
      output_model = "void"
    else:
      if ret.note:
        notes.append("return: %s" % ast.unparse(fn.returns))
      output_model = self._model_for([ReflectedField("elements" if ret.collection else "element", ret)], "output", owner, place)
    return input_model, output_model, ("DEFECT untyped: " + "; ".join(notes)) if notes else None

  def role(self, name: str) -> str | None:
    """The kind of work: Operations / Maintenance / Interface -> MANAGER;
    Execution / Management -> EXECUTOR; providers -> PROVIDER; workers ->
    WORKER; the files at the server root and main.py -> SERVICE. A component of
    one module is a PRIMITIVE. BaseModule itself is the base of every module
    and has none."""
    if self.is_service(name):
      return "SERVICE"
    root = self.root(name)
    if root == "BaseProvider" or (root is None and name.endswith("Provider")):
      return "PROVIDER"
    if root == "BaseWorker":
      return "WORKER"
    if name == "BaseModule":
      return None
    if name.endswith("ExecutionModule") or name.endswith("ManagementModule"):
      return "EXECUTOR"
    if self._members[self.component(name)] == 1:
      return "PRIMITIVE"   # its own interface, no executor (Aaron 2026-11-03)
    return "MANAGER"

  # Component derivation (Aaron 2026-11-03: "there is no specific terminology mapping for a module name, but since this is
  # the only current implementation the rule is sufficient"). Components are hand-authored rows; this rule only names
  # which row a module belongs to, and a module whose component has no row is refused.
  def component(self, name: str) -> str | None:
    return self._components[name]

  def _component(self, name: str) -> str | None:
    parts = self.classes[name]["path"].split("/")
    if len(parts) < 3 or (len(parts) == 3 and parts[2] == "__init__.py"):
      return "Server"
    if len(parts) == 3 and parts[2].endswith("_module.py"):
      stem = parts[2].removesuffix("_module.py")
      tokens = stem.split("_")
      if tokens[-1] in ("maintenance", "management"):
        return snake_to_pascal("_".join(tokens[:-1])) + "Maintenance"
      first = "_".join(tokens[:-1]) if len(tokens) > 1 and tokens[-1] in ("operations", "execution", "interface") else stem
      sibling = "%s/%s/%s_execution_module.py" % (parts[0], parts[1], first)
      return snake_to_pascal(first if sibling in self._files else stem)
    if len(parts) >= 4 and parts[2].endswith("_execution_providers"):
      stem = snake_to_pascal(parts[2].removesuffix("_execution_providers"))
      return stem + "Maintenance" if "Management" in name else stem
    return None

  def _classify_edges(self) -> None:
    """An edge from a module of the privileged composition <X>Maintenance to
    one of the SAME role in <X> is EXTENDS. A REQUIRES across components whose
    target is not a Manager or a Primitive is a violation: one way in."""
    for (m, d, kind) in sorted(self.edges):
      if kind != "REQUIRES":
        continue
      cm, cd = self.component(m), self.component(d)
      rm, rd = self.role(m), self.role(d)
      if cm == "%sMaintenance" % cd and rm == rd:
        self.edges.discard((m, d, kind))
        self.edges.add((m, d, "EXTENDS"))
      elif cm != cd and rd not in OPEN_ROLES:
        self.violations.append("%s (%s, %s) -> %s (%s, %s)" % (m, cm, rm, d, cd, rd))

  def component_edges(self) -> set[tuple[str, str, str]]:
    """The component dependencies the module edges imply. INHERITS is left
    out: a base class is a contract, not a dependency."""
    out = set()
    for (m, d, kind) in self.edges:
      cm, cd = self.component(m), self.component(d)
      if kind != "INHERITS" and cm != cd:
        out.add((cm, cd, kind))
    return out


def is_root_file(path: str) -> bool:
  return path == "main.py" or (path.startswith("server/") and path.count("/") == 1)


def read_sources(root: str) -> dict[str, str]:
  """The deployed tree as {path: text}: main.py and everything under server/."""
  paths = [os.path.join(root, "main.py")]
  for folder, _, names in os.walk(os.path.join(root, "server")):
    paths += [os.path.join(folder, n) for n in names if n.endswith(".py")]
  sources = {}
  for path in sorted(paths):
    with open(path, encoding="utf-8") as fh:
      sources[os.path.relpath(path, root).replace(os.sep, "/")] = fh.read()
  return sources

# ----------------------------------------------------------------------------
# Graph
# ----------------------------------------------------------------------------
# The rows of the type graph, walkable: every node by its key and by its name.
# ----------------------------------------------------------------------------

# What a package is checked against, by the name a finding carries.
RULES = (
  ("placement", "A package's code lives in server/<package>/ and nowhere else. Nothing is added at the server root. Read the responsibilities below first: code goes to the component whose responsibility it is; a new component is for work no component has."),
  ("role", "A component is an Operations module (MANAGER, its one way in) over an Execution module (EXECUTOR, the logic), with providers (PROVIDER, translation to something external) in <x>_execution_providers/ where there is something external, and workers (WORKER). A component of one module is a PRIMITIVE."),
  ("edge", "A module reaches another component only through its MANAGER or PRIMITIVE, by get_module. Two modules with no edge between them may be detached on purpose: the responsibility says what carries the work across. An absent edge is never a gap to close."),
  ("component", "A module's component is named from its file: <x>_operations_module.py and <x>_execution_module.py are <X>. Every component has a row with its responsibility, and its dependencies are declared and match the module edges."),
  ("name", "A module class is named from its file and is unique in the tree. Two functions with the same parameter names have the same parameter types. A table is <domain>_<subdomain>_<topic>: two to four terms, lower case. An operation is db:<domain>:<subdomain>:<noun>_<verb>:<version>."),
  ("type", "Every parameter, return and model field has an annotation the type graph can express: str, int, bool, float, bytes, uuid.UUID, a pydantic record, list[...] of those, each or None. A default is a constant."),
  ("untyped", "dict, Any and live handles are recorded as untyped. A record is the answer."),
  ("contract", "A method that overrides one has its signature."),
  ("operation", "Every database operation a module names is a row, with its query text."),
  ("sql", "No SQL text in a Python module: the text is the operation's row, one column per engine."),
  ("reference", "Every ref_ column is NOT NULL and has a foreign key, and every key a row refers to exists in the graph, in a package this one depends on, or earlier in the same list."),
  ("urn", "A urn function is bound to a public function of a MANAGER or PRIMITIVE that takes context first. A domain has a role and a subdomain an entitlement, or nothing in it can be called."),
  ("syntax", "A file parses, and a row is of a table of the graph."),
)
OPEN_ROLES = ("MANAGER", "PRIMITIVE")
CONTEXT_FIELD = "context"
TABLE_NAME = re.compile(r"[a-z0-9]+(_[a-z0-9]+){1,3}")
# The rows a reference can be followed to, by table.
KEYED = {
  "dbo.service_packages_manifest": "packages",
  "dbo.service_security_roles": "roles",
  "dbo.service_security_entitlements": "entitlements",
  "etg.components": "components",
  "etg.modules": "modules",
  "etg.modules_functions": "functions",
  "etg.modules_models": "models",
  "etg.db_operations": "operations",
  "etg.db_operations_models": "operation_models",
  "etg.db_tables": "tables",
  "etg.db_columns": "columns",
  "etg.db_indexes": "indexes",
  "etg.db_constraints": "constraints",
  "etg.primitives_types": "types",
  "etg.urn_namespaces": "namespaces",
  "etg.urn_domains": "domains",
  "etg.urn_subdomains": "subdomains",
  "etg.urn_functions": "urns",
}


def _key(value) -> str:
  return str(value or "").upper()


def _grouped(rows: list[dict], column: str) -> dict[str, list[dict]]:
  out: dict[str, list[dict]] = {}
  for row in rows:
    out.setdefault(_key(row.get(column)), []).append(row)
  return out


class Graph:
  def __init__(self, rows: GraphRows):
    self.rows = rows
    self.package_names = {_key(r["key_guid"]): r["pub_name"] for r in rows.packages}
    self.enums = {_key(m["key_guid"]): m["pub_name"] for t in rows.enums for m in t.get("pe_members") or []}
    self.components = {_key(r["key_guid"]): r for r in rows.components}
    self.modules = {_key(r["key_guid"]): r for r in rows.modules}
    self.functions = {_key(r["key_guid"]): r for r in rows.functions}
    self.models = {_key(r["key_guid"]): r for r in rows.models}
    self.operations = {_key(r["key_guid"]): r for r in rows.operations}
    self.tables = {_key(r["key_guid"]): r for r in rows.tables}
    self.columns = {_key(r["key_guid"]): r for r in rows.columns}
    self.urns = {_key(r["key_guid"]): r for r in rows.urns}
    self.model_fields = _grouped(rows.module_model_fields, "ref_model_guid")
    self.operation_fields = _grouped(rows.operation_fields, "ref_model_guid")
    self.table_columns = _grouped(rows.columns, "ref_table_guid")
    self.by_module = _grouped(rows.functions, "ref_module_guid")
    self.called = _grouped(rows.module_operations, "ref_module_guid")
    self.implementers: dict[str, list[str]] = {}
    for d in rows.module_dependencies:
      if d["pub_kind"] == "INHERITS":
        self.implementers.setdefault(d["pub_dependency"], []).append(d["pub_module"])

  # -- Names -----------------------------------------------------------------

  def package(self, row: dict) -> str | None:
    return self.package_names.get(_key(row.get("ref_package_guid")))

  def function_name(self, row: dict) -> str:
    return "%s.%s" % (self.modules[_key(row["ref_module_guid"])]["pub_name"], row["pub_name"])

  def table_name(self, row: dict) -> str:
    return "%s.%s" % (row["pub_schema"], row["pub_name"])

  def urn_name(self, row: dict) -> str:
    return "urn:%s:%s:%s:%s" % (row["pub_domain"], row["pub_subdomain"], row["pub_name"], row["pub_version"])

  def component_name(self, module: dict) -> str | None:
    row = self.components.get(_key(module.get("ref_component_guid")))
    return row["pub_name"] if row else None

  def role(self, module: dict) -> str | None:
    return self.enums.get(_key(module.get("ref_role_enum_guid")))

  # -- Contracts -------------------------------------------------------------

  def model(self, guid) -> list[GraphField]:
    fields = sorted(self.model_fields.get(_key(guid), []), key=lambda f: f["pub_ordinal"])
    return [GraphField(
      name=f["pub_name"],
      type=self.models[_key(f["ref_type_model_guid"])]["pub_name"] if f.get("ref_type_model_guid") else f["pt_name"],
      is_nullable=f["pub_is_nullable"],
      is_collection=f["pub_is_collection"],
      default=f.get("pub_default_value"),
      max_length=None,
    ) for f in fields]

  def operation_model(self, guid) -> list[GraphField]:
    fields = sorted(self.operation_fields.get(_key(guid), []), key=lambda f: f["pub_ordinal"])
    return [self._column(f) for f in fields]

  def _column(self, row: dict) -> GraphField:
    return GraphField(name=row["pub_name"], type=row["pt_name"], is_nullable=row["pub_is_nullable"], is_collection=False,
                      default=row.get("pub_default_value"), max_length=row.get("pub_max_length"))

  def references(self) -> list[tuple[str, str, str]]:
    """Every declared foreign key as (table, column, referenced table)."""
    columns = _grouped(self.rows.constraint_columns, "ref_constraint_guid")
    out = []
    for c in self.rows.constraints:
      if c["pe_name"] == "FOREIGN_KEY" and _key(c.get("ref_referenced_table_guid")) in self.tables:
        table, target = self.tables[_key(c["ref_table_guid"])], self.tables[_key(c["ref_referenced_table_guid"])]
        out += [(self.table_name(table), column["pub_name"], self.table_name(target)) for column in columns.get(_key(c["key_guid"]), [])]
    return out

  # -- Answers ---------------------------------------------------------------

  def structure(self) -> GraphStructure:
    needs = _grouped(self.rows.package_dependencies, "ref_package_guid")
    kinds = {t["pub_name"]: t.get("pe_members") or [] for t in self.rows.enums}
    return GraphStructure(
      packages=[GraphPackage(name=p["pub_name"], version=p["pub_version"], depends_on=sorted(self.package_names[_key(d["ref_dependency_guid"])] for d in needs.get(_key(p["key_guid"]), [])))
                for p in self.rows.packages],
      roles=[GraphRule(name=m["pub_name"], text=m.get("pub_notes") or "") for m in kinds.get("module_role", [])],
      edges=[GraphRule(name=m["pub_name"], text=m.get("pub_notes") or "") for m in kinds.get("module_dependency_kind", [])],
      rules=[GraphRule(name=name, text=text) for name, text in RULES],
      components=self.component_list(),
    )

  def component_list(self) -> list[GraphComponent]:
    depends: dict[str, list[str]] = {}
    for d in self.rows.component_dependencies:
      depends.setdefault(d["pub_component"], []).append("%s %s" % (d["pub_kind"], d["pub_dependency"]))
    modules = _grouped(self.rows.modules, "ref_component_guid")
    return [GraphComponent(
      name=c["pub_name"],
      package=self.package(c) or "",
      responsibility=c.get("pub_notes"),
      depends_on=sorted(depends.get(c["pub_name"], [])),
      modules=[self._module(m) for m in sorted(modules.get(_key(c["key_guid"]), []), key=lambda m: m["pub_name"])],
    ) for c in sorted(self.rows.components, key=lambda c: (self.package(c) or "", c["pub_name"]))]

  def _module(self, row: dict) -> GraphModule:
    name, key = row["pub_name"], _key(row["key_guid"])
    return GraphModule(
      name=name,
      role=self.role(row),
      path=row.get("pub_notes"),
      is_abstract=row["pub_is_abstract"],
      implemented_by=sorted(self.implementers.get(name, [])),
      depends_on=sorted("%s %s" % (d["pub_kind"], d["pub_dependency"]) for d in self.rows.module_dependencies if d["pub_module"] == name),
      functions=sorted(f["pub_name"] for f in self.by_module.get(key, [])),
      operations=sorted(self.operations[_key(o["ref_operation_guid"])]["pub_op"] for o in self.called.get(key, [])),
    )

  def node(self, name: str) -> GraphNode | None:
    """One node by its name: a urn, an operation, <schema>.<table>,
    <Module>.<function>, a module, a component, a package or a model. The kinds
    are tried in that order; no two kinds share a name's form but the last
    four, and a component is written as a module is not."""
    for kind, rows, label in (
      ("urn", self.urns, self.urn_name),
      ("operation", self.operations, lambda r: r["pub_op"]),
      ("table", self.tables, self.table_name),
      ("function", self.functions, self.function_name),
      ("module", self.modules, lambda r: r["pub_name"]),
      ("component", self.components, lambda r: r["pub_name"]),
      ("package", {_key(r["key_guid"]): r for r in self.rows.packages}, lambda r: r["pub_name"]),
      ("model", self.models, lambda r: r["pub_name"]),
    ):
      for key, row in rows.items():
        if label(row) == name:
          given, answer, edges = getattr(self, "_%s_node" % kind)(key, row)
          return GraphNode(kind=kind, name=name, package=name if kind == "package" else self.package(row), notes=row.get("pub_notes"),
                           input=given, output=answer, edges=edges, engine=None)
    return None

  def _edge(self, direction: str, relation: str, kind: str, node: str) -> GraphEdge:
    return GraphEdge(direction=direction, relation=relation, kind=kind, node=node)

  def _urn_node(self, key: str, row: dict):
    roles = {_key(r["key_guid"]): r["pub_name"] for r in self.rows.roles}
    entitlements = {_key(r["key_guid"]): r["pub_name"] for r in self.rows.entitlements}
    target = "%s.%s" % (row["pub_module"], row["pub_function"])
    edges = [self._edge("OUT", "BOUND_TO", "function", target)]
    for g in self.rows.grants:
      if _key(g["key_guid"]) == key:
        if g.get("ref_role_guid"):
          edges.append(self._edge("OUT", "NEEDS", "role", roles[_key(g["ref_role_guid"])]))
        if g.get("ref_entitlement_guid"):
          edges.append(self._edge("OUT", "NEEDS", "entitlement", entitlements[_key(g["ref_entitlement_guid"])]))
    edges += [self._edge("OUT", "OFFERED_ON", "channel", self.enums[_key(c["ref_channel_enum_guid"])]) for c in self.rows.channels if _key(c["key_guid"]) == key]
    edges += [self._edge("IN", "PROXIES_TO", "route", r["pub_path"]) for r in self.rows.routes if r.get("pub_urn") == self.urn_name(row)]
    function = next((f for f in self.functions.values() if self.function_name(f) == target), None)
    return (self.model(function["ref_input_model_guid"]), self.model(function["ref_output_model_guid"]), edges) if function else ([], [], edges)

  def _operation_node(self, key: str, row: dict):
    edges = [self._edge("IN", "CALLS", "module", self.modules[_key(o["ref_module_guid"])]["pub_name"]) for o in self.rows.module_operations if _key(o["ref_operation_guid"]) == key]
    return self.operation_model(row.get("ref_input_model_guid")), self.operation_model(row.get("ref_output_model_guid")), edges

  def _table_node(self, key: str, row: dict):
    name = self.table_name(row)
    columns = sorted(self.table_columns.get(key, []), key=lambda c: c["pub_ordinal"])
    edges = [self._edge("OUT", column, "table", target) for table, column, target in self.references() if table == name]
    edges += [self._edge("IN", column, "table", table) for table, column, target in self.references() if target == name]
    return [], [self._column(c) for c in columns], edges

  def _function_node(self, key: str, row: dict):
    edges = [self._edge("IN", "DECLARES", "module", self.modules[_key(row["ref_module_guid"])]["pub_name"])]
    edges += [self._edge("OUT", relation, "model", self.models[_key(row[column])]["pub_name"]) for relation, column in (("TAKES", "ref_input_model_guid"), ("RETURNS", "ref_output_model_guid"))]
    name = self.function_name(row)
    edges += [self._edge("IN", "BOUND_TO", "urn", self.urn_name(u)) for u in self.urns.values() if "%s.%s" % (u["pub_module"], u["pub_function"]) == name]
    edges += [self._edge("IN", "SERVED_BY", "route", r["pub_path"]) for r in self.rows.routes if "%s.%s" % (r["pub_module"], r.get("pub_function")) == name]
    return self.model(row["ref_input_model_guid"]), self.model(row["ref_output_model_guid"]), edges

  def _module_node(self, key: str, row: dict):
    name = row["pub_name"]
    edges = [self._edge("IN", "CONTAINS", "component", self.component_name(row))] if self.component_name(row) else []
    if self.role(row):
      edges.append(self._edge("OUT", "HAS_ROLE", "role", self.role(row)))
    for d in self.rows.module_dependencies:
      if d["pub_module"] == name:
        edges.append(self._edge("OUT", d["pub_kind"], "module", d["pub_dependency"]))
      if d["pub_dependency"] == name:
        edges.append(self._edge("IN", d["pub_kind"], "module", d["pub_module"]))
    edges += [self._edge("OUT", "DECLARES", "function", self.function_name(f)) for f in self.by_module.get(key, [])]
    edges += [self._edge("OUT", "CALLS", "operation", self.operations[_key(o["ref_operation_guid"])]["pub_op"]) for o in self.called.get(key, [])]
    return [], [], edges

  def _component_node(self, key: str, row: dict):
    name = row["pub_name"]
    edges = [self._edge("OUT", "CONTAINS", "module", m["pub_name"]) for m in self.rows.modules if _key(m.get("ref_component_guid")) == key]
    for d in self.rows.component_dependencies:
      if d["pub_component"] == name:
        edges.append(self._edge("OUT", d["pub_kind"], "component", d["pub_dependency"]))
      if d["pub_dependency"] == name:
        edges.append(self._edge("IN", d["pub_kind"], "component", d["pub_component"]))
    return [], [], edges

  def _package_node(self, key: str, row: dict):
    edges = [self._edge("OUT", "OWNS", "component", c["pub_name"]) for c in self.rows.components if _key(c.get("ref_package_guid")) == key]
    edges += [self._edge("OUT", "OWNS", "table", self.table_name(t)) for t in self.rows.tables if _key(t.get("ref_package_guid")) == key]
    for d in self.rows.package_dependencies:
      if _key(d["ref_package_guid"]) == key:
        edges.append(self._edge("OUT", "REQUIRES", "package", self.package_names[_key(d["ref_dependency_guid"])]))
      if _key(d["ref_dependency_guid"]) == key:
        edges.append(self._edge("IN", "REQUIRES", "package", self.package_names[_key(d["ref_package_guid"])]))
    return [], [], edges

  def _model_node(self, key: str, row: dict):
    edges = []
    for f in self.rows.functions:
      for relation, column in (("TAKES", "ref_input_model_guid"), ("RETURNS", "ref_output_model_guid")):
        if _key(f[column]) == key:
          edges.append(self._edge("IN", relation, "function", self.function_name(f)))
    for f in self.rows.module_model_fields:
      if _key(f["ref_model_guid"]) == key and f.get("ref_type_model_guid"):
        edges.append(self._edge("OUT", f["pub_name"], "model", self.models[_key(f["ref_type_model_guid"])]["pub_name"]))
      if _key(f.get("ref_type_model_guid")) == key:
        edges.append(self._edge("IN", f["pub_name"], "model", self.models[_key(f["ref_model_guid"])]["pub_name"]))
    return [], self.model(key), edges


# ----------------------------------------------------------------------------
# PackageCheck
# ----------------------------------------------------------------------------
# One package, its files laid over the deployed source and its rows over the
# graph. Nothing is run and nothing is written. The deployed tree has findings
# of its own: with files or rows submitted only what they add is answered; with
# neither, what stands in the package today.
# ----------------------------------------------------------------------------

class PackageCheck:
  def __init__(self, graph: Graph, sources: dict[str, str], namespace: uuid.UUID, package: str, files: list[PackageFile], rows: list[PackageRow]):
    self.graph, self.namespace, self.package = graph, namespace, package
    self.files, self.rows = files, rows
    self.findings: list[GraphFinding] = []
    self.unchecked: set[str] = set()
    self.guid = deterministic_guid(namespace, "service_packages_manifest", package)
    self.folder = "server/%s/" % package
    self.packages = package_order(graph.rows)
    self.packages.setdefault(package, self.guid)
    self.deployed = Reflection(sources, self.packages)
    laid = dict(sources)
    for f in files:
      if self._placed(f.path, sources):
        laid[f.path] = f.source
    self.sources = laid
    self.reflection = Reflection(laid, self.packages)

  def _find(self, rule: str, place: str, text: str) -> None:
    self.findings.append(GraphFinding(rule=rule, place=place, text=text))

  def _placed(self, path: str, sources: dict[str, str]) -> bool:
    clean = re.fullmatch(r"(main|server(/[a-z0-9_]+)+)\.py", path) is not None
    if clean and (path.startswith(self.folder) or (self.package == next(iter(self.packages)) and path in sources and is_root_file(path))):
      return True
    self._find("placement", path[:256], "not a .py file of %s; it was not read" % self.folder)
    return False

  def report(self) -> PackageReport:
    declared = self._declared_rows()
    self._check_rows(declared)
    self._check_components(declared)
    self._check_operations(declared)
    self._check_urns(declared)
    added = self._code_findings(self.reflection, self.sources)
    if self.files or self.rows:
      standing = {(f.rule, f.place, f.text) for f in self._code_findings(self.deployed, {p: s for p, s in self.sources.items() if p not in {f.path for f in self.files}})}
      added = [f for f in added if (f.rule, f.place, f.text) not in standing]
    self.findings += added
    components = self._components(declared)
    shown = {c.name for c in components}
    return PackageReport(
      package=self.package,
      is_compliant=not self.findings and not self.unchecked,   # what was not checked is not known to comply
      findings=self.findings,
      unchecked=sorted(self.unchecked),
      components=components,
      existing=[GraphRule(name=c["pub_name"], text=c.get("pub_notes") or "") for c in sorted(self.graph.rows.components, key=lambda c: c["pub_name"]) if c["pub_name"] not in shown],
    )

  # -- Code ------------------------------------------------------------------

  def _owned(self, name: str) -> bool:
    return self.reflection.classes[name]["path"].startswith(self.folder)

  def _code_findings(self, reflection: Reflection, sources: dict[str, str]) -> list[GraphFinding]:
    found = list(reflection.faults)
    found += [GraphFinding(rule="edge", place=v.split(" ", 1)[0], text="%s reaches a component past its Manager" % v) for v in reflection.violations]
    for f in reflection.functions:
      path = reflection.classes[f["module"]]["path"]
      if f["notes"] and path.startswith(self.folder):
        found.append(GraphFinding(rule="untyped", place="%s %s.%s" % (path, f["module"], f["name"]), text=f["notes"].removeprefix("DEFECT untyped: ")))
    for path, text in sources.items():
      if path.startswith(self.folder):
        found += self._sql_findings(path, text)
    if not (self.files or self.rows):
      found = [f for f in found if f.place.startswith(self.folder) or (f.place in reflection.classes and reflection.classes[f.place]["path"].startswith(self.folder))]
    return found

  def _sql_findings(self, path: str, text: str) -> list[GraphFinding]:
    try:
      tree = ast.parse(text)
    except SyntaxError:
      return []
    prose = {id(n.value) for n in ast.walk(tree) if isinstance(n, ast.Expr) and isinstance(n.value, ast.Constant)}
    out: dict[tuple[str, str], GraphFinding] = {}
    for owner in tree.body:
      for node in ast.walk(owner):
        if isinstance(node, ast.JoinedStr):
          value = "".join(v.value if isinstance(v, ast.Constant) else "x" for v in node.values)
        elif isinstance(node, ast.Constant) and isinstance(node.value, str) and id(node) not in prose:
          value = node.value
        else:
          continue
        if SQL_TEXT.match(value):
          place, quote = "%s %s" % (path, getattr(owner, "name", "module level")), " ".join(value[:400].split())[:80]
          out[(place, quote)] = GraphFinding(rule="sql", place=place, text="SQL text: %s" % quote)
    return list(out.values())

  # -- Rows ------------------------------------------------------------------

  def _declared_rows(self) -> dict[str, list[dict]]:
    tables = {self.graph.table_name(t): _key(t["key_guid"]) for t in self.graph.rows.tables}
    declared: dict[str, list[dict]] = {}
    for i, row in enumerate(self.rows, 1):
      place = "row %d %s" % (i, row.table[:128])
      if row.table not in tables:
        self._find("syntax", place, "no such table in the graph or earlier in the list")
        continue
      if not isinstance(row.data.get("key_guid"), str):
        self._find("syntax", place, "the row has no key_guid")
        continue
      declared.setdefault(row.table, []).append({**row.data, "_place": place, "_order": i})
      if row.table == "etg.db_tables":
        tables["%s.%s" % (row.data.get("pub_schema"), row.data.get("pub_name"))] = _key(row.data["key_guid"])
    return declared

  def _check_rows(self, declared: dict[str, list[dict]]) -> None:
    targets = {(table, column): target for table, column, target in self.graph.references()}
    columns = {self.graph.table_name(t): {c["pub_name"]: c for c in self.graph.table_columns.get(_key(t["key_guid"]), [])} for t in self.graph.rows.tables}
    known = {table: {_key(r["key_guid"]): r for r in getattr(self.graph.rows, name)} for table, name in KEYED.items()}
    known["etg.primitives_enums"] = {key: {} for key in self.graph.enums}
    for kind, table, names in (("modules", "etg.modules", self.reflection.order), ("modules_models", "etg.modules_models", self.reflection.models),
                               ("modules_functions", "etg.modules_functions", ["%s.%s" % (f["module"], f["name"]) for f in self.reflection.functions])):
      for name in names:
        known[table].setdefault(deterministic_guid(self.namespace, kind, name), {})
    reachable = self._reachable()
    seen: dict[str, set[str]] = {}
    listed = {table: {_key(r["key_guid"]) for r in rs} for table, rs in declared.items()}
    for table, row in sorted(((t, r) for t, rs in declared.items() for r in rs), key=lambda p: p[1]["_order"]):
      place, shape = row["_place"], columns.get(table)
      for column, value in row.items():
        if column.startswith("_"):
          continue
        if shape is not None and column not in shape:
          self._find("syntax", place, "%s has no column %s" % (table, column))
          continue
        if not column.startswith("ref_"):
          continue
        if column == "ref_package_guid":
          if _key(value) != self.guid and table != "dbo.service_packages_dependencies":
            self._find("reference", place, "the install sets ref_package_guid; a row carries none")
          continue
        if value is None:
          if shape is not None and not shape[column]["pub_is_nullable"]:
            self._find("reference", place, "%s is null" % column)
          continue
        target = targets.get((table, column))
        if target is None:
          if shape is not None:
            self._find("reference", place, "%s has no foreign key" % column)
          continue
        if _key(value) in seen.get(target, set()):
          continue
        if _key(value) in listed.get(target, ()):
          self._find("reference", place, "%s refers to a %s row later in the list" % (column, target))
        elif target not in known:
          self.unchecked.add("%s.%s -> %s" % (table, column, target))
        elif _key(value) not in known[target]:
          self._find("reference", place, "%s refers to no %s row: %s" % (column, target, _key(value)[:64]))
        else:
          owner = self.graph.package(known[target][_key(value)])
          if owner is not None and owner not in reachable:
            self._find("reference", place, "%s refers to a row of package %s, which %s does not depend on" % (column, owner, self.package))
      for column, c in (shape or {}).items():
        if column.startswith("ref_") and column != "ref_package_guid" and column not in row and not c["pub_is_nullable"]:
          self._find("reference", place, "%s is missing" % column)
      seen.setdefault(table, set()).add(_key(row["key_guid"]))
    self._check_tables(declared)

  def _reachable(self) -> set[str]:
    needs: dict[str, set[str]] = {}
    names = self.graph.package_names
    for d in self.graph.rows.package_dependencies:
      needs.setdefault(names[_key(d["ref_package_guid"])], set()).add(names[_key(d["ref_dependency_guid"])])
    for row in self.rows:
      if row.table == "dbo.service_packages_dependencies" and _key(row.data.get("ref_dependency_guid")) in names:
        needs.setdefault(self.package, set()).add(names[_key(row.data["ref_dependency_guid"])])
    reached, pending = set(), [self.package]
    while pending:
      name = pending.pop()
      if name not in reached:
        reached.add(name)
        pending += needs.get(name, ())
    return reached

  def _check_tables(self, declared: dict[str, list[dict]]) -> None:
    kinds = {name: key for key, name in self.graph.enums.items() if name == "FOREIGN_KEY"}
    foreign = {_key(c["key_guid"]) for c in declared.get("etg.db_constraints", []) if _key(c.get("ref_kind_enum_guid")) == kinds.get("FOREIGN_KEY")}
    keyed = {_key(c.get("ref_column_guid")) for c in declared.get("etg.db_constraints_columns", []) if _key(c.get("ref_constraint_guid")) in foreign}
    aliases = {t["pub_alias"] for t in self.graph.rows.tables}
    for t in declared.get("etg.db_tables", []):
      if not TABLE_NAME.fullmatch(str(t.get("pub_name"))):
        self._find("name", t["_place"], "table %s is not <domain>_<subdomain>_<topic>" % t.get("pub_name"))
      if t.get("pub_alias") in aliases and _key(t["key_guid"]) not in self.graph.tables:
        self._find("name", t["_place"], "alias %s is taken" % t.get("pub_alias"))
      aliases.add(t.get("pub_alias"))
    for c in declared.get("etg.db_columns", []):
      if str(c.get("pub_name")).startswith("ref_"):
        if c.get("pub_is_nullable"):
          self._find("reference", c["_place"], "column %s is nullable" % c["pub_name"])
        if _key(c["key_guid"]) not in keyed:
          self._find("reference", c["_place"], "column %s has no foreign key" % c["pub_name"])

  def _check_components(self, declared: dict[str, list[dict]]) -> None:
    named = {c["pub_name"] for c in self.graph.rows.components} | {c.get("pub_name") for c in declared.get("etg.components", [])}
    for c in declared.get("etg.components", []):
      if not str(c.get("pub_notes") or "").strip():
        self._find("component", c["_place"], "component %s states no responsibility" % c.get("pub_name"))
    for name in self.reflection.order:
      component = self.reflection.component(name)
      if self._owned(name) and component not in named:
        self._find("component", "%s %s" % (self.reflection.classes[name]["path"], name), "no component rule for this path" if component is None else "component %s has no row" % component)
    keys = {_key(c["key_guid"]): c.get("pub_name") for c in self.graph.rows.components + declared.get("etg.components", [])}
    standing = {(d["pub_component"], d["pub_dependency"], d["pub_kind"]) for d in self.graph.rows.component_dependencies}
    added = {(keys.get(_key(d.get("ref_component_guid"))), keys.get(_key(d.get("ref_dependency_guid"))), self.graph.enums.get(_key(d.get("ref_kind_enum_guid")))) for d in declared.get("etg.components_dependencies", [])}
    added = {e for e in added if None not in e}   # an unresolved reference is a finding already
    before, after = self.deployed.component_edges(), self.reflection.component_edges()
    if self.files or self.rows:
      undeclared, unsupported = after - before - standing - added, (added | (standing & before)) - after
    else:
      mine = {self.reflection.component(n) for n in self.reflection.order if self._owned(n)}
      undeclared, unsupported = {e for e in after - standing if e[0] in mine}, {e for e in standing - after if e[0] in mine}
    for edge in sorted(undeclared):
      self._find("component", edge[0], "depends on %s (%s) and no row declares it" % edge[1:])
    for edge in sorted(unsupported):
      self._find("component", edge[0], "a row declares %s (%s) and no module edge supports it" % edge[1:])

  def _check_operations(self, declared: dict[str, list[dict]]) -> None:
    for o in declared.get("etg.db_operations", []):
      if not OPERATION_NAME.fullmatch(str(o.get("pub_op"))):
        self._find("name", o["_place"], "%s is not db:<domain>:<subdomain>:<noun>_<verb>:<version>" % o.get("pub_op"))
      if not any(o.get(c) for c in ("pub_query_mssql", "pub_query_postgres", "pub_query_mysql")):
        self._find("operation", o["_place"], "%s has no query text" % o.get("pub_op"))
    named = {o["pub_op"] for o in self.graph.rows.operations} | {o.get("pub_op") for o in declared.get("etg.db_operations", [])}
    for module, op in sorted(self.reflection.operations):
      if op not in named and self._owned(module):
        self._find("operation", "%s %s" % (self.reflection.classes[module]["path"], module), "%s has no row" % op)

  def _check_urns(self, declared: dict[str, list[dict]]) -> None:
    for table, mapping, column, text in (
      ("etg.urn_domains", "etg.urn_domains_roles", "ref_domain_guid", "domain %s has no role"),
      ("etg.urn_subdomains", "etg.urn_subdomains_entitlements", "ref_subdomain_guid", "subdomain %s has no entitlement"),
    ):
      gated = {_key(g.get(column)) for g in declared.get(mapping, [])}
      for row in declared.get(table, []):
        if _key(row["key_guid"]) not in gated:
          self._find("urn", row["_place"], text % row.get("pub_name") + ": nothing in it can be called")
    functions = {deterministic_guid(self.namespace, "modules_functions", "%s.%s" % (f["module"], f["name"])): f for f in self.reflection.functions}
    for u in declared.get("etg.urn_functions", []):
      f = functions.get(_key(u.get("ref_module_function_guid")))
      if f is None:
        self._find("urn", u["_place"], "%s is bound to no function of the tree" % u.get("pub_name"))
        continue
      place = "%s %s.%s" % (u["_place"], f["module"], f["name"])
      if self.reflection.role(f["module"]) not in OPEN_ROLES:
        self._find("urn", place, "the module is not a MANAGER or PRIMITIVE")
      fields = self.reflection.models[f["input"]]["fields"]
      if not fields or fields[0].name != CONTEXT_FIELD:
        self._find("urn", place, "the function does not take context first")

  # -- What it would become --------------------------------------------------

  def _components(self, declared: dict[str, list[dict]]) -> list[GraphComponent]:
    r = self.reflection
    notes = {c["pub_name"]: c.get("pub_notes") for c in self.graph.rows.components + declared.get("etg.components", []) if c.get("pub_name")}
    members, depends, functions, operations, children, needs = ({} for _ in range(6))
    for n in r.order:
      members.setdefault(r.component(n) or "", []).append(n)
    for m, d, k in r.edges:
      depends.setdefault(m, []).append("%s %s" % (k, d))
      if k == "INHERITS":
        children.setdefault(d, []).append(m)
    for f in r.functions:
      functions.setdefault(f["module"], []).append(f["name"])
    for m, op in r.operations:
      operations.setdefault(m, []).append(op)
    for c, d, k in r.component_edges():
      needs.setdefault(c, []).append("%s %s" % (k, d))
    out = []
    # Only what the submission touches, each component whole; read_structure
    # answers the rest.
    given = {f.path for f in self.files}
    for component in sorted({r.component(n) or "" for n in r.order if r.classes[n]["path"] in given} | {c.get("pub_name") or "" for c in declared.get("etg.components", [])}):
      out.append(GraphComponent(
        name=component, package=self.package, responsibility=notes.get(component),
        depends_on=sorted(needs.get(component, [])),
        modules=[GraphModule(
          name=n, role=r.role(n), path=r.classes[n]["path"], is_abstract=r.classes[n]["abstract"],
          implemented_by=sorted(children.get(n, [])),
          depends_on=sorted(depends.get(n, [])),
          functions=sorted(functions.get(n, [])),
          operations=sorted(operations.get(n, [])),
        ) for n in sorted(members.get(component, []))],
      ))
    return out


def package_order(rows: GraphRows) -> dict[str, str]:
  """{package name: key}, each after everything it depends on."""
  names = {_key(p["key_guid"]): p["pub_name"] for p in rows.packages}
  needs = _grouped(rows.package_dependencies, "ref_package_guid")
  out: dict[str, str] = {}

  def place(key: str, path: tuple[str, ...]) -> None:
    if key in path:
      raise ValueError("package dependency cycle: %s" % " -> ".join(names[k] for k in path + (key,)))
    for d in needs.get(key, []):
      place(_key(d["ref_dependency_guid"]), path + (key,))
    out.setdefault(names[key], key)

  for key in sorted(names, key=names.get):
    place(key, ())
  return out

# ----------------------------------------------------------------------------
# DatabaseExecutionModule
# ----------------------------------------------------------------------------
# Provider-agnostic SQL execution.
#
# Selects one concrete database provider at startup based on the SQL_PROVIDER
# environment variable, opens its connection pool, and exposes two methods —
# `query` and `execute` — that route through the `BaseDatabaseTransactionProvider`
# contract. Callers above this layer never import or reference a provider
# class directly; the provider is an implementation detail of this module.
#
# This module is the single point of coupling between the provider contract
# and a concrete implementation. Adding a new database backend means: write
# a `BaseDatabaseTransactionProvider` subclass, add a branch to the match in `startup()`.
#
# -- Contract ----------------------------------------------------------------
#   query(sql, params, context)   -> parsed JSON (dict | list) | None
#   execute(sql, params, context) -> rowcount (int)
#   reflect(queries, context)     -> EngineStructure: the engine's report of its
#                                    own tables and procedures
#   structure(rows)               -> GraphStructure: where code belongs
#   node(rows, name)              -> GraphNode | None: one node, edges both ways
#   check(rows, package, files, declared) -> PackageReport
#
# The last three are the same on every engine and touch no database: the
# Manager hands them the graph's rows. Reading the graph is no DDL and nothing
# here reaches the protected tier.
#
# `query` returns parsed JSON because every provider is required to run
# SELECTs as `FOR JSON PATH` and return the parsed structure. `execute`
# returns rowcount as a success code; this is not nullable.
#
# -- The execution gate ------------------------------------------------------
# Every statement runs under a SecurityContext; its key_guid is handed to the
# provider with the statement (nothing is sent to the database for it). A call
# whose context is not a SecurityContext is refused: a denial row (ACCESS,
# NO_CONTEXT, subject the refused method) is written FIRST, then AccessDenied
# is raised. If the denial write fails it is logged and the refusal still
# raises. The writer is on_refuse: its Manager, DatabaseOperationsModule, sets
# it at startup (it resolves db:system:security:denial_create:1 and writes under the
# kernel context). This module never reaches the layer above it.
#
# -- Dependencies ------------------------------------------------------------
#   EnvironmentVariablesModule — reads SQL_PROVIDER and the DSN env var that
#   SQL_PROVIDER names.
#
# -- Typical Access Pattern --------------------------------------------------
# `DatabaseOperationsModule` is the canonical caller.
#
#   ```mermaid
#   sequenceDiagram
#     participant Ops as DatabaseOperationsModule
#     participant Exec as DatabaseExecutionModule
#     participant Prov as BaseDatabaseTransactionProvider
#     participant Impl as MssqlTransactionProvider
#
#     Ops->>Exec: query(sql, params, context)
#     Exec->>Prov: query(sql, params, context.key_guid)
#     Prov->>Impl: query(sql, params, context_guid)
#     Impl-->>Prov: parsed JSON
#     Prov-->>Exec: parsed JSON
#     Exec-->>Ops: parsed JSON
#   ```
# No other module issues statements through this one; DatabaseManagementModule
# borrows the primary provider for the composed management provider.
#
# ----------------------------------------------------------------------------

class DatabaseExecutionModule(BaseModule):
  def __init__(self, app: FastAPI):
    super().__init__(app)
    self._provider: BaseDatabaseTransactionProvider | None = None
    self._namespace: uuid.UUID | None = None
    # One package check at a time, on a thread of its own: the loop's shared
    # threads are the database driver's, and a check must never hold them.
    self._checks = ThreadPoolExecutor(max_workers=1, thread_name_prefix="package-check")
    # The denial writer, set by the Manager at its startup: takes the subject.
    self.on_refuse: Callable[[str], Awaitable[None]] | None = None

  async def on_seal(self):
    pass

  async def on_unseal(self):
    pass
  
  async def startup(self):
    env = self.get_module(EnvironmentVariablesModule)
    await env.await_ready()
    self._namespace = uuid.UUID(env.get("NS_HASH"))

    provider_name = env.get("SQL_PROVIDER")
    if provider_name is None:
      logger.error("Variable 'SQL_PROVIDER' is not present.")
      return
    
    if not provider_name:
      logger.error("Variable 'SQL_PROVIDER' is not set. You must configure one database provider.")
      return

    providers = discover_classes(f"{__package__}.database_execution_providers", "_provider")

    if provider_name == "AZURE_SQL_CONNECTION_STRING":
      dsn = env.get(provider_name)
      if dsn is None:
        logger.error("Provider '%s' not available", provider_name)
        return
      self._provider = providers["mssql_transaction_provider"](dsn)

    # elif provider_name == "POSTGRESQL_CONNECTION_STRING":
    #   dsn = env.get(provider_name)
    #   if dsn is None:
    #     logging.error("DatabaseConnectionModule: %s not available", provider_name)
    #     return
    #   self._provider = providers["postgres_transaction_provider"](dsn)

    # elif provider_name == "MYSQL_CONNECTION_STRING":
    #   dsn = env.get(provider_name)
    #   if dsn is None:
    #     logging.error("DatabaseConnectionModule: %s not available", provider_name)
    #     return
    #   self._provider = providers["mysql_transaction_provider"](dsn)

    else:
      logger.error("Unknown provider '%s'", provider_name)
      return

    await self._provider.connect()
    self.raise_ready()

  async def shutdown(self):
    self._checks.shutdown(wait=False, cancel_futures=True)
    if self._provider:
      await self._provider.disconnect()
      self._provider = None
  
  async def query(self, query: str, params: tuple | None, context: SecurityContext) -> Any:
    if not isinstance(context, SecurityContext):
      await self._refuse("DatabaseExecutionModule.query")
    if self._provider is None:
      logger.error("No active provider")
      return None
    return await self._provider.query(query, params, context.key_guid)

  async def execute(self, query: str, params: tuple | None, context: SecurityContext) -> int:
    if not isinstance(context, SecurityContext):
      await self._refuse("DatabaseExecutionModule.execute")
    if self._provider is None:
      logger.error("No active provider")
      return -1
    return await self._provider.execute(query, params, context.key_guid)

  async def reflect(self, queries: EngineQueries, context: SecurityContext) -> EngineStructure:
    if not isinstance(context, SecurityContext):
      await self._refuse("DatabaseExecutionModule.reflect")
    if self._provider is None:
      raise RuntimeError("no active provider")
    return await self._provider.reflect(queries, context.key_guid)

  def structure(self, rows: GraphRows) -> GraphStructure:
    return Graph(rows).structure()

  def node(self, rows: GraphRows, name: str) -> GraphNode | None:
    return Graph(rows).node(name)

  async def check(self, rows: GraphRows, package: str, files: list[PackageFile], declared: list[PackageRow]) -> PackageReport:
    return await asyncio.get_running_loop().run_in_executor(self._checks, self._check, rows, package, files, declared)

  def _check(self, rows: GraphRows, package: str, files: list[PackageFile], declared: list[PackageRow]) -> PackageReport:
    root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    return PackageCheck(Graph(rows), read_sources(root), self._namespace, package, files, declared).report()

  async def _refuse(self, subject: str) -> None:
    # Deny path: the denial row first, then the raise. A missing writer or a
    # failed write is logged; the refusal raises regardless.
    try:
      if self.on_refuse is None:
        raise RuntimeError("no denial writer: the Manager has not started")
      await self.on_refuse(subject)
    except Exception as e:
      logger.error("Denial write failed (ACCESS NO_CONTEXT): %s", type(e).__name__)
    raise AccessDenied("ACCESS", "NO_CONTEXT", subject)


  def get_primary_provider(self) -> BaseDatabaseTransactionProvider | None:
    if self._provider is None:
      logger.error("No active provider")
      return None
    return self._provider