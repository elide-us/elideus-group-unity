import json
import logging
import re
import uuid

from fastapi import FastAPI
from pydantic import BaseModel

from server.helpers import deterministic_guid
from server.kernel import BaseModule, InputRefused, SecurityContext
from server.kernel.database_operations_module import DatabaseOperationsModule, DBRequest
from server.kernel.environment_variables_module import EnvironmentVariablesModule
from server.kernel.kernel_configuration_module import KernelConfigurationModule
from server.kernel.kernel_enum_module import KernelEnumModule

logger = logging.getLogger(__name__.split('.')[-1])

# ----------------------------------------------------------------------------
# The record's answers (future models): Defined here as stubs until the Setup
# package generates Pydantic models from the database.
# ----------------------------------------------------------------------------
# A field is its column without the prefix, in the column's order. A kind, a
# state, a verdict or a source is the word for it, as the tools take it.
# ----------------------------------------------------------------------------

# An entry in a list. Only search fills body, when asked to, and match_count.
class MemoryStub(BaseModel):
  key_guid: str
  kind: str
  state: str
  verdict: str | None
  project: str
  title: str
  body: str | None
  excerpt: str | None
  length: int
  tags: str | None
  confidence: float
  authority: float
  reference_count: int
  accrual: int
  deadend_count: int
  match_count: int | None
  modified_on: str


class MemoryPage(BaseModel):
  total: int
  entries: list[MemoryStub]


# A link as the entry sees it: direction is out or in, entry_* the other end.
class MemoryLink(BaseModel):
  key_guid: str
  entry_guid: str
  kind: str
  direction: str
  weight: float
  entry_kind: str
  entry_state: str
  project: str
  title: str


class MemoryEdge(BaseModel):
  key_guid: str
  from_entry_guid: str
  to_entry_guid: str
  kind: str
  weight: float


class MemoryEntry(BaseModel):
  key_guid: str
  thread_guid: str | None
  kind: str
  state: str
  verdict: str | None
  confidence_source: str
  project: str
  title: str
  body: str
  tags: str | None
  source: str | None
  confidence: float
  reference_count: int
  accrual: int
  created_on: str
  modified_on: str
  deadend_count: int
  deadends: list[MemoryStub]
  links: list[MemoryLink]
  nodes: list[MemoryStub]
  edges: list[MemoryEdge]
  is_truncated: bool


class MemoryThread(BaseModel):
  key_guid: str
  project: str
  title: str
  summary: str | None
  is_active: bool
  created_on: str
  modified_on: str
  total: int
  entries: list[MemoryStub]


# other_* is the second entry of a proposal that is about two.
class MemoryProposal(BaseModel):
  key_guid: str
  entry_guid: str
  other_entry_guid: str | None
  kind: str
  trigger: str
  entry_kind: str
  title: str
  other_title: str | None
  rationale: str | None
  created_on: str


# The counts are a run's; the proposals are the ones still pending.
class MemoryMaintenance(BaseModel):
  op: str
  drifted: int | None
  repaired: int | None
  oversized: int | None
  flagged: int | None
  queued: int | None
  proposals: list[MemoryProposal]


# ----------------------------------------------------------------------------
# MemoryExecutionModule
# ----------------------------------------------------------------------------
# The architectural design record, moved here from the V2.5 service. Its
# counters, weights and links work as they did there, on purpose: TheOracleMCP
# entry CF9CBAEF-24EB-4CFF-975F-400ACD61614E.
#
# Every entry and thread belongs to one organization. A call works in the
# organization of its context and nowhere else: every operation is handed
# that organization and the caller's account, and answers only where the
# caller is an active member. A key of another organization is no entry.
#
# -- Dependencies ------------------------------------------------------------
#   DatabaseOperationsModule
#   EnvironmentVariablesModule (NS_HASH: the keys by formula)
#   KernelConfigurationModule (the limits and the base confidences)
#   KernelEnumModule (the words an input may be)
# ----------------------------------------------------------------------------

DEFAULT_PROJECT = "general"
ORDERS = ("relevance", "authority", "recent")
DIRECTIONS = ("both", "out", "in")
STRUCTURAL = ("contains", "next")
MAX_DEPTH = 3
MAINTENANCE_OPS = ("list", "apply", "reject", "run")
DEADEND_RULE = "a deadend needs a verdict, fundamental or conditional; no other kind takes one"
# The widths of the columns a caller fills.
PROJECT_LENGTH = 128
THREAD_TITLE_LENGTH = 256
TAGS_LENGTH = 512
SOURCE_LENGTH = 128
RATIONALE_LENGTH = 2000
# A client may let the end of its own tool call run into the body, tags
# included. Only such a tail is cut, never the same text inside a body.
CALL_TAIL = re.compile(
  r'\s*</(?:antml:)?(?:body|parameter|invoke)>'
  r'\s*(?:<(?:antml:)?parameter\s+name="tags"\s*>(?P<tags>[^<\n]*))?'
  r'\s*["\',]*\s*(?:</(?:antml:)?(?:parameter|invoke)>\s*)*$',
  re.DOTALL,
)


class MemoryExecutionModule(BaseModule):
  def __init__(self, app: FastAPI):
    super().__init__(app)
    self._database: DatabaseOperationsModule | None = None
    self._package: str | None = None
    self._words: dict[str, dict[str, str]] = {}
    self._confidences: dict[str, float] = {}
    self._title_limit = 0
    self._body_limit = 0
    self._page_limit = 0
    self._walk_limit = 0

  async def startup(self):
    self._database = self.get_module(DatabaseOperationsModule)
    await self._database.await_ready()
    env = self.get_module(EnvironmentVariablesModule)
    await env.await_ready()
    namespace = uuid.UUID(env.get("NS_HASH"))
    self._package = deterministic_guid(namespace, "service_packages_manifest", "memory")
    configuration = self.get_module(KernelConfigurationModule)
    await configuration.await_ready()
    self._title_limit = int(configuration.get("memory_title_max_characters"))
    self._body_limit = int(configuration.get("memory_body_max_characters"))
    self._page_limit = int(configuration.get("memory_page_max_entries"))
    self._walk_limit = int(configuration.get("memory_walk_max_entries"))
    self._confidences = json.loads(configuration.get("memory_confidence_weights"))
    enums = self.get_module(KernelEnumModule)
    await enums.await_ready()
    for name in ("entry_kind", "entry_state", "verdict", "confidence_source", "reference_kind", "maintenance_kind", "maintenance_state", "maintenance_trigger"):
      members = enums.get("memory_%s" % name)
      if members is None:
        raise RuntimeError("enum memory_%s has no members" % name)
      self._words[name] = {member.lower(): deterministic_guid(namespace, "primitives_enums", "memory_%s.%s" % (name, member)) for member in members.__members__}
    self.raise_ready()

  # -- Entries ---------------------------------------------------------------

  async def search(self, context: SecurityContext, query: str | None = None, kind: str | None = None, state: str | None = None, tags: str | None = None, order: str | None = None, include_body: bool = False, limit: int = 20, offset: int = 0) -> MemoryPage:
    order = (order or "").strip().lower()
    return MemoryPage(**await self._one("db:agent:memory:entry_search:1", {
      "ref_kind_enum_guid": self._optional("entry_kind", kind, "kind"),
      "ref_state_enum_guid": self._optional("entry_state", state, "state") or self._words["entry_state"]["active"],
      "pub_query": query,
      "pub_tags": tags or None,
      "pub_order": order if order in ORDERS else ORDERS[0],
      "pub_include_body": include_body,
      "pub_offset": max(0, offset),
      "pub_limit": self._page(limit),
      **self._deadends(),
    }, context))

  async def get(self, context: SecurityContext, key_guid: str, depth: int = 1, direction: str | None = None, kinds: str | None = None) -> MemoryEntry:
    key = self._guid(key_guid, "key_guid")
    direction = (direction or DIRECTIONS[0]).strip().lower()
    if direction not in DIRECTIONS:
      raise InputRefused("direction is one of %s" % ", ".join(DIRECTIONS))
    followed = self._followed(kinds)
    entry = await self._one("db:agent:memory:entry_read:1", {"key_guid": key, **self._deadends()}, context)
    if entry["key_guid"] is None:
      raise InputRefused("key_guid names no entry; search finds one by title or tag")
    links = await self._rows("db:agent:memory:reference_read_all:1", {"key_guid": key, "pub_direction": direction}, context)
    # One hop is the least: an entry is read with its neighbourhood.
    nodes, edges, is_truncated = await self._walk(context, key, max(1, min(MAX_DEPTH, depth)), direction, followed)
    return MemoryEntry(**entry, links=links, nodes=nodes, edges=edges, is_truncated=is_truncated)

  async def store(self, context: SecurityContext, kind: str, title: str, body: str, project: str | None = None, tags: str | None = None, source: str | None = None, thread_guid: str | None = None, confidence: float | None = None, confidence_source: str | None = None, verdict: str | None = None) -> str:
    kind_guid = self._member("entry_kind", kind, "kind")
    kind = kind.strip().lower()
    verdict_guid = self._verdict(verdict)
    if (kind == "deadend") != (verdict_guid is not None):
      raise InputRefused(DEADEND_RULE)
    body, tags = self._without_call_tail(body, tags)
    self._fits(project, PROJECT_LENGTH, "project")
    self._fits(title, self._title_limit, "title")
    self._fits(body, self._body_limit, "body")
    self._fits(tags, TAGS_LENGTH, "tags")
    self._fits(source, SOURCE_LENGTH, "source")
    origin = (confidence_source or "").strip().lower()
    if origin not in self._words["confidence_source"]:
      origin = "agent"
    if confidence is None:
      confidence = 1.0 if origin == "human" else self._confidences.get(kind, self._confidences["default"])
    entry = await self._one("db:agent:memory:entry_create:1", {
      "ref_package_guid": self._package,
      "ref_user_guid": context.ref_actor_guid,
      "ref_kind_enum_guid": kind_guid,
      "ref_state_enum_guid": self._words["entry_state"]["active"],
      "ref_verdict_enum_guid": verdict_guid or self._words["verdict"]["none"],
      "ref_confidence_source_enum_guid": self._words["confidence_source"][origin],
      "ref_thread_guid": None if thread_guid is None else self._guid(thread_guid, "thread_guid"),
      "pub_project": (project or "").strip() or DEFAULT_PROJECT,
      "pub_title": title,
      "pub_body": body,
      "pub_tags": tags,
      "pub_source": source,
      "pub_confidence": max(0.0, min(1.0, confidence)),
    }, context)
    if entry["key_guid"] is None:
      raise InputRefused("thread_guid names no thread")
    return entry["key_guid"]

  async def update(self, context: SecurityContext, key_guid: str, kind: str | None = None, title: str | None = None, body: str | None = None, tags: str | None = None, verdict: str | None = None, is_active: bool | None = None) -> str:
    if body is not None:
      body, tags = self._without_call_tail(body, tags)
    self._fits(title, self._title_limit, "title")
    self._fits(body, self._body_limit, "body")
    self._fits(tags, TAGS_LENGTH, "tags")
    entry = await self._one("db:agent:memory:entry_update:1", {
      "key_guid": self._guid(key_guid, "key_guid"),
      "ref_kind_enum_guid": self._optional("entry_kind", kind, "kind"),
      "ref_state_enum_guid": None if is_active is None else self._words["entry_state"]["active" if is_active else "retired"],
      "ref_verdict_enum_guid": self._verdict(verdict),
      "pub_title": title,
      "pub_body": body,
      "pub_tags": tags,
      "ref_deadend_enum_guid": self._words["entry_kind"]["deadend"],
      "ref_none_enum_guid": self._words["verdict"]["none"],
    }, context)
    if entry["key_guid"] is None:
      raise InputRefused("key_guid names no entry; search finds one by title or tag")
    if not entry["is_updated"]:
      raise InputRefused(DEADEND_RULE)
    return entry["key_guid"]

  # -- Links -----------------------------------------------------------------

  async def link(self, context: SecurityContext, from_guid: str, to_guid: str, kind: str = "cites", weight: float | None = None, is_active: bool = True) -> MemoryEdge | None:
    edge = await self._one("db:agent:memory:reference_set:1", {
      "ref_package_guid": self._package,
      "ref_from_entry_guid": self._guid(from_guid, "from_guid"),
      "ref_to_entry_guid": self._guid(to_guid, "to_guid"),
      "ref_kind_enum_guid": self._member("reference_kind", kind, "kind"),
      "pub_weight": weight,
      "pub_is_active": is_active,
      **self._structural(),
    }, context)
    if edge["from_entry_guid"] is None:
      raise InputRefused("from_guid names no entry")
    if edge["to_entry_guid"] is None:
      raise InputRefused("to_guid names no entry")
    return None if edge["key_guid"] is None else MemoryEdge(**edge)

  async def _walk(self, context: SecurityContext, root: str, depth: int, direction: str, kinds: str) -> tuple[list[dict], list[dict], bool]:
    # Breadth first, and only through active entries: one that is not is
    # reached, never passed.
    nodes = {node["key_guid"]: node for node in await self._stubs(context, [root])}
    edges: dict[str, dict] = {}
    frontier, is_truncated = [root], False
    for _ in range(depth):
      frontier = [key for key in frontier if nodes[key]["state"] == "active"]
      if not frontier or is_truncated:
        break
      found: dict[str, None] = {}
      for edge in await self._rows("db:agent:memory:reference_walk:1", {"pub_keys": ",".join(frontier), "pub_kinds": kinds}, context):
        start, end = edge["from_entry_guid"], edge["to_entry_guid"]
        for near, far, way in ((start, end, "out"), (end, start, "in")):
          if near in frontier and direction in (way, DIRECTIONS[0]):
            edges[edge["key_guid"]] = edge
            if far not in nodes:
              found[far] = None
      room = self._walk_limit - len(nodes)
      is_truncated = len(found) > room
      frontier = list(found)[:room]
      if frontier:
        nodes.update({node["key_guid"]: node for node in await self._stubs(context, frontier)})
    return list(nodes.values()), list(edges.values()), is_truncated

  async def _stubs(self, context: SecurityContext, keys: list[str]) -> list[dict]:
    return await self._rows("db:agent:memory:entry_read_all:1", {"pub_keys": ",".join(keys), **self._deadends()}, context)

  # -- Threads ---------------------------------------------------------------

  async def thread(self, context: SecurityContext, thread_guid: str | None = None, project: str | None = None, title: str | None = None, summary: str | None = None, limit: int = 20, offset: int = 0) -> MemoryThread:
    if thread_guid:
      key = self._guid(thread_guid, "thread_guid")
    elif title and title.strip():
      self._fits(project, PROJECT_LENGTH, "project")
      self._fits(title, THREAD_TITLE_LENGTH, "title")
      created = await self._one("db:agent:memory:thread_create:1", {
        "ref_package_guid": self._package,
        "ref_user_guid": context.ref_actor_guid,
        "pub_project": (project or "").strip() or DEFAULT_PROJECT,
        "pub_title": title,
        "pub_summary": summary,
      }, context)
      key = created["key_guid"]
    else:
      raise InputRefused("thread_guid reads a thread and title creates one; neither was given")
    thread = await self._one("db:agent:memory:thread_read:1", {"key_guid": key, "pub_offset": max(0, offset), "pub_limit": self._page(limit), **self._deadends()}, context)
    if thread["key_guid"] is None:
      raise InputRefused("thread_guid names no thread")
    return MemoryThread(**thread)

  # -- Maintenance (future schedule) -----------------------------------------
  # Runs when called. V2.5 also ran it on a timer, which waits here for the
  # scheduler of the Workflow component, not built yet.

  async def maintenance(self, context: SecurityContext, op: str = "list", proposal_guid: str | None = None, rationale: str | None = None, limit: int = 20, apply: bool = True) -> MemoryMaintenance:
    op = (op or MAINTENANCE_OPS[0]).strip().lower()
    if op not in MAINTENANCE_OPS:
      raise InputRefused("op is one of %s" % ", ".join(MAINTENANCE_OPS))
    counts = dict.fromkeys(("drifted", "repaired", "oversized", "flagged", "queued"))
    states = self._words["maintenance_state"]
    if op == "run":
      counts = await self._run(context, apply)
    elif op != "list":
      if proposal_guid is None:
        raise InputRefused("op %s needs proposal_guid" % op)
      self._fits(rationale, RATIONALE_LENGTH, "rationale")
      decision = await self._one("db:agent:memory:maintenance_decide:1", {
        "key_guid": self._guid(proposal_guid, "proposal_guid"),
        "ref_state_enum_guid": states["applied" if op == "apply" else "rejected"],
        "ref_pending_enum_guid": states["pending"],
        "pub_rationale": rationale,
      }, context)
      if not decision["is_decided"]:
        raise InputRefused("proposal_guid names no pending proposal")
    proposals = await self._rows("db:agent:memory:maintenance_read_pending:1", {"ref_pending_enum_guid": states["pending"], "pub_limit": self._page(limit)}, context)
    return MemoryMaintenance(op=op, **counts, proposals=proposals)

  async def _run(self, context: SecurityContext, apply: bool) -> dict:
    counts = await self._one("db:agent:memory:maintenance_run:1", {
      "ref_package_guid": self._package,
      "ref_summary_enum_guid": self._words["entry_kind"]["session_summary"],
      "ref_active_enum_guid": self._words["entry_state"]["active"],
      "ref_legacy_enum_guid": self._words["entry_state"]["legacy"],
      **self._structural(),
      "ref_abstract_enum_guid": self._words["maintenance_kind"]["abstract"],
      "ref_decompose_enum_guid": self._words["maintenance_kind"]["decompose"],
      "ref_pending_enum_guid": self._words["maintenance_state"]["pending"],
      "ref_trigger_enum_guid": self._words["maintenance_trigger"]["validate"],
      "pub_body_limit": self._body_limit,
      "pub_is_applied": apply,
    }, context)
    if counts["repaired"] or counts["flagged"] or counts["queued"]:
      logger.info("Maintenance: %d counts repaired, %d entries flagged, %d proposals queued", counts["repaired"], counts["flagged"], counts["queued"])
    return counts

  # -- Inputs ----------------------------------------------------------------

  def _member(self, enum: str, word: str, field: str) -> str:
    key = self._words[enum].get(word.strip().lower())
    if key is None:
      raise InputRefused("%s is one of %s" % (field, ", ".join(self._words[enum])))
    return key

  def _optional(self, enum: str, word: str | None, field: str) -> str | None:
    return self._member(enum, word, field) if word and word.strip() else None

  def _verdict(self, word: str | None) -> str | None:
    key = self._optional("verdict", word, "verdict")
    if key == self._words["verdict"]["none"]:
      raise InputRefused(DEADEND_RULE)
    return key

  def _followed(self, kinds: str | None) -> str:
    words = [word for word in re.split(r"[,\s]+", kinds or "") if word] or [word for word in self._words["reference_kind"] if word not in STRUCTURAL]
    return ",".join(self._member("reference_kind", word, "kinds") for word in words)

  def _deadends(self) -> dict[str, str]:
    return {"ref_attempted_enum_guid": self._words["reference_kind"]["attempted_for"], "ref_active_enum_guid": self._words["entry_state"]["active"]}

  def _structural(self) -> dict[str, str]:
    return {"ref_%s_enum_guid" % word: self._words["reference_kind"][word] for word in STRUCTURAL}

  def _guid(self, value: str, field: str) -> str:
    try:
      return str(uuid.UUID(value)).upper()
    except ValueError:
      raise InputRefused("%s is not a full GUID" % field) from None

  def _fits(self, value: str | None, limit: int, field: str) -> None:
    # A column's width counts UTF-16 units, not code points.
    if value is not None and len(value.encode("utf-16-le", "surrogatepass")) // 2 > limit:
      raise InputRefused("%s is over %d characters" % (field, limit))

  def _page(self, limit: int) -> int:
    return max(1, min(self._page_limit, limit))

  def _without_call_tail(self, body: str, tags: str | None) -> tuple[str, str | None]:
    tail = CALL_TAIL.search(body)
    kept = body[:tail.start()].rstrip() if tail else ""
    if not kept:
      return body, tags
    found = (tail.group("tags") or "").strip().strip("\"',").strip()
    return kept, tags if tags and tags.strip() else found or tags

  # -- Answers ---------------------------------------------------------------

  async def _one(self, op: str, params: dict, context: SecurityContext) -> dict:
    # These operations always answer with one object: no answer is a failure.
    row = await self._database.query(DBRequest(op, {**params, **self._scope(context)}, context))
    if not isinstance(row, dict):
      raise RuntimeError("%s did not answer" % op)
    return self._plain(row)

  async def _rows(self, op: str, params: dict, context: SecurityContext) -> list[dict]:
    return [self._plain(row) for row in await self._database.query(DBRequest(op, {**params, **self._scope(context)}, context)) or []]

  def _scope(self, context: SecurityContext) -> dict[str, str]:
    # The last two fields of every operation's input model.
    return {"ref_organization_guid": context.ref_organization_guid, "ref_actor_guid": context.ref_actor_guid}

  def _plain(self, row: dict) -> dict:
    # A caller is told what a column holds, not who may read it.
    return {name.removeprefix("pub_").removeprefix("ref_"): [self._plain(item) for item in value] if isinstance(value, list) else value for name, value in row.items()}

  async def on_seal(self):
    pass

  async def on_unseal(self):
    pass

  async def shutdown(self):
    self._confidences = {}
    self._words = {}
    self._package = None
    self._database = None
