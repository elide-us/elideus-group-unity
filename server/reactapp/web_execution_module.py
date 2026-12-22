import logging
import uuid
from dataclasses import dataclass

from fastapi import FastAPI
from pydantic import BaseModel

from server.core.rpc_execution_module import RpcToolField, function_urn
from server.core.rpc_operations_module import RpcOperationsModule, RpcRequest, read_json
from server.core.security_operations_module import SecurityOperationsModule
from server.kernel import AccessDenied, BaseModule, SecurityContext, ServiceUnavailable, kernel_context
from server.kernel.database_operations_module import DatabaseOperationsModule, DBRequest
from server.kernel.environment_variables_module import EnvironmentVariablesModule
from server.kernel.kernel_configuration_module import KernelConfigurationModule
from server.kernel.kernel_security_operations_module import KernelSecurityOperationsModule

logger = logging.getLogger(__name__.split('.')[-1])

# ----------------------------------------------------------------------------
# WebProperty, WebNode, WebBinding, WebPage, HomePage (future models): Defined
# here as stubs until the Setup package generates Pydantic models from the
# database.
# ----------------------------------------------------------------------------

class WebProperty(BaseModel):
  name: str
  value: str


# element is a primitive's name: the answer holds no component.
class WebNode(BaseModel):
  element: str
  properties: list[WebProperty]
  children: list["WebNode"]


# A function the page may call. No page has one in this version.
class WebBinding(BaseModel):
  name: str
  urn: str
  fields: list[RpcToolField]


class WebPage(BaseModel):
  slug: str
  template: str
  root: WebNode
  bindings: list[WebBinding]


class HomePage(BaseModel):
  version: str


# A property's value as the rows give it: a text, or the name of the field of
# the data function's answer that fills it on each request.
@dataclass(frozen=True)
class WebValue:
  text: str | None
  field: str | None


# One primitive of a route's expanded tree.
@dataclass(frozen=True)
class WebPlacement:
  element: str
  properties: tuple[tuple[str, WebValue], ...]
  children: tuple["WebPlacement", ...]


# One drawable route. urn is its data function; roles and entitlements are its
# gate (upper-case keys).
@dataclass(frozen=True)
class WebRoute:
  slug: str
  template: str
  urn: str
  roles: tuple[str, ...]
  entitlements: tuple[str, ...]
  root: WebPlacement


# The rows of the page graph while the routes are built: elements by key, each
# element's properties and nodes, each node's values. The rows are in order.
@dataclass(frozen=True)
class WebGraph:
  elements: dict[str, dict]
  properties: dict[str, list[dict]]
  nodes: dict[str, list[dict]]
  values: dict[str, list[dict]]


# ----------------------------------------------------------------------------
# WebExecutionModule
# ----------------------------------------------------------------------------
# Executor (Execution) for the Web component: a slug to the page the browser
# draws. It holds the DRAWABLE routes: the page graph is read once at startup
# under the kernel context, checked, and every component expanded, so what is
# kept is a tree of primitives. The definitions are kept, never a verdict: the
# caller's decoration is resolved for every request.
#
# -- load_route(context, slug), in order -------------------------------------
#   1. the slug is a drawable route    else UNKNOWN_TERM, the subject this
#      function's URN: the slug sent is the caller's text, never recorded and
#      never logged
#   2. the actor's decoration          else DISABLED_ACCOUNT
#   3. the route's gate: a role of its domain AND an entitlement of its
#      subdomain                       else NO_GRANT, the subject the slug as
#      its row spells it
#   4. the data function, dispatched through RPC under the caller's own
#      context: its own gates apply and its dispatch records its own refusal,
#      so here it is raised again and not recorded again
#   5. each bound field's value placed in its property; the page
# The refusals of 1 to 3 are recorded under the caller's context (deny), then
# raised as AccessDenied.
#
# -- Drawable ----------------------------------------------------------------
# A route that breaks a rule is logged by slug and reason and left out, so it
# answers as an unknown slug does. A row that is not of its operation's shape,
# or that is given twice, leaves every route out: the graph is not the one the
# rows declare.
#   - The template is a TEMPLATE with a model. The data function is one RPC
#     has, is WebOperationsModule's, takes the context alone, and answers one
#     record of the template's model.
#   - The template and every component placed under it have one root; a node's
#     parent is of the same owner; no cycle.
#   - A node places a PRIMITIVE or a COMPONENT. A component is placed without
#     children, and never inside itself at any depth.
#   - Every property is a STRING and belongs to the element placed, and has at
#     most one source: a LITERAL; a BINDING, in a template's tree only, to a
#     STRING field of the template's model that is neither nullable nor a
#     collection; a PASS, in a component's tree only, from a property of that
#     component of the same type.
#   - A value is what the node gives, else the element's default. A component's
#     property may end with none; a primitive's may not.
#
# -- Row shapes --------------------------------------------------------------
# What each operation answers, one row per thing. No operation takes a
# parameter. A GUID is text in any case. A column marked | null may be null or
# absent; no other may. A bool is a BIT, an int a number. Columns that are not
# listed here are ignored.
#
#   db:contracts:web:route_read_all:1            one row per web_routes row
#     key_guid                  guid         the route
#     pub_slug                  str          its slug, as the row spells it
#     ref_template_element_guid guid         web_routes.ref_template_element_guid
#     pub_domain                str          the DATA FUNCTION's urn: its
#     pub_subdomain             str            domain, subdomain, name and
#     pub_name                  str            version (urn_functions), as
#     pub_version               int            urn:function_read_all:1 has them
#     pub_module                str          the class name of its module
#     pub_function              str          the name of its module function
#     pub_fields                list[str]    its input model's field names in
#                                            ordinal order, context included: a
#                                            JSON array, not a text
#     ref_element_model_guid    guid | null  ref_type_model_guid of the one
#                                            field named 'element' of its output
#                                            model; null when there is no such
#                                            field or it is a primitive
#
#   db:contracts:web:route_grant_read_all:1      one row per role and one per
#                                                entitlement, never both in one
#     key_guid                  guid         the route
#     ref_role_guid             guid | null  a role of the ROUTE's own domain
#                                            (urn_domains_roles by
#                                            web_routes.ref_domain_guid)
#     ref_entitlement_guid      guid | null  an entitlement of the ROUTE's own
#                                            subdomain (urn_subdomains_entitlements
#                                            by web_routes.ref_subdomain_guid)
#
#   db:contracts:web:element_read_all:1          one row per web_elements row
#     key_guid                  guid         the element
#     pub_name                  str          its name
#     pub_kind                  str          its web_element_kind member name:
#                                            PRIMITIVE, COMPONENT or TEMPLATE
#     ref_model_guid            guid | null  web_elements_models.ref_model_guid;
#                                            null when it has no row there
#
#   db:contracts:web:element_property_read_all:1 one row per
#                                                web_elements_properties row
#     key_guid                  guid         the property
#     ref_element_guid          guid         the element that declares it
#     pub_name                  str          its name
#     pub_type                  str          its primitives_types.pub_name
#     pub_ordinal               int          its place in the element
#     pub_default_value         str | null   its default; '' is a value
#
#   db:contracts:web:node_read_all:1             one row per web_nodes row
#     key_guid                  guid         the node
#     ref_owner_element_guid    guid         the element whose tree it is in
#     ref_element_guid          guid         the element it places
#     ref_parent_node_guid      guid | null  web_nodes_parents.ref_parent_node_guid;
#                                            null for a root (no row there)
#     pub_ordinal               int          its place among its siblings
#
#   db:contracts:web:node_value_read_all:1       one row per web_nodes_literals,
#                                                web_nodes_bindings and
#                                                web_nodes_passes row
#     pub_kind                  str          LITERAL, BINDING or PASS: the
#                                            table the row is from
#     key_guid                  guid         the row's own key
#     ref_node_guid             guid         the node
#     ref_property_guid         guid         the property of the element placed
#     pub_value                 str | null   LITERAL: its text, '' included
#     ref_owner_property_guid   guid | null  PASS: the property of the node's
#                                            owner that is handed on
#     ref_field_model_guid      guid | null  BINDING: the model of the field
#                                            (modules_models_fields.ref_model_guid)
#     pub_field_name            str | null   BINDING: the field's name
#     pub_field_type            str | null   BINDING: its primitives_types.pub_name;
#                                            null when the field is a record
#     pub_field_is_nullable     bool | null  BINDING: as the field's row has it
#     pub_field_is_collection   bool | null  BINDING: as the field's row has it
#     A column of another kind than the row's is null.
#
# -- Contract ----------------------------------------------------------------
#   load_route(context, slug) -> WebPage
#   read_home(context) -> HomePage       the database version, read on each call
#
# -- Dependencies ------------------------------------------------------------
#   DatabaseOperationsModule (the page graph)
#   EnvironmentVariablesModule (NS_HASH and the hostname: the kernel context)
#   KernelConfigurationModule (version)
#   KernelSecurityOperationsModule (deny)
#   SecurityOperationsModule (resolve_decoration, evaluate)
#   RpcOperationsModule (dispatch, registered). RPC resolves its targets at
#   call time and waits on none, so waiting on it here is no cycle.
# ----------------------------------------------------------------------------

LOAD_ROUTE = "urn:public:web:load_route:1"
# The module a route's data function must be of: this component's manager.
MANAGER = "WebOperationsModule"
AUTHORIZATION = "AUTHORIZATION"
UNKNOWN_TERM = "UNKNOWN_TERM"
DISABLED_ACCOUNT = "DISABLED_ACCOUNT"
NO_GRANT = "NO_GRANT"
PROVIDER_UNAVAILABLE = "PROVIDER_UNAVAILABLE"
# What a dispatch may answer that is a refusal of the caller (denial_reason).
DENIALS = ("NO_CONTEXT", "NO_IDENTITY", "REVOKED", "MALFORMED_OP", UNKNOWN_TERM, DISABLED_ACCOUNT, NO_GRANT)
PRIMITIVE = "PRIMITIVE"
COMPONENT = "COMPONENT"
TEMPLATE = "TEMPLATE"
LITERAL = "LITERAL"
BINDING = "BINDING"
PASS = "PASS"
STRING = "STRING"


def _grouped(rows: list[dict], column: str) -> dict[str, list[dict]]:
  out: dict[str, list[dict]] = {}
  for row in rows:
    out.setdefault(row[column], []).append(row)
  return out


class WebExecutionModule(BaseModule):
  def __init__(self, app: FastAPI):
    super().__init__(app)
    self._database: DatabaseOperationsModule | None = None
    self._configuration: KernelConfigurationModule | None = None
    self._kernel_security: KernelSecurityOperationsModule | None = None
    self._security: SecurityOperationsModule | None = None
    self._rpc: RpcOperationsModule | None = None
    self._routes: dict[str, WebRoute] = {}

  async def startup(self):
    self._database = self.get_module(DatabaseOperationsModule)
    await self._database.await_ready()
    env = self.get_module(EnvironmentVariablesModule)
    await env.await_ready()
    # The graph is read only from a database at this kernel's version.
    self._configuration = self.get_module(KernelConfigurationModule)
    await self._configuration.await_ready()
    self._kernel_security = self.get_module(KernelSecurityOperationsModule)
    await self._kernel_security.await_ready()
    self._security = self.get_module(SecurityOperationsModule)
    await self._security.await_ready()
    self._rpc = self.get_module(RpcOperationsModule)
    await self._rpc.await_ready()
    await self._load(kernel_context(uuid.UUID(env.get("NS_HASH")), env.get_hostname()))
    self.raise_ready()

  # -- RPC functions ---------------------------------------------------------

  async def load_route(self, context: SecurityContext, slug: str) -> WebPage:
    route = self._routes.get(slug)
    if route is None:
      await self._refuse(context, UNKNOWN_TERM, LOAD_ROUTE)
    try:
      decoration = await self._security.resolve_decoration(context)
    except Exception:
      await self._refuse(context, DISABLED_ACCOUNT, route.slug)
    if self._security.evaluate(decoration, list(route.roles), list(route.entitlements)) is not True:
      await self._refuse(context, NO_GRANT, route.slug)
    record = await self._read(context, route)
    return WebPage(slug=route.slug, template=route.template, root=self._node(route.root, record), bindings=[])

  async def read_home(self, context: SecurityContext) -> HomePage:
    return HomePage(version=await self._configuration.version(context))

  async def _refuse(self, context: SecurityContext, reason: str, subject: str) -> None:
    # The denial row under the caller's context, then the refusal. deny()
    # logs its own write failure; the refusal stands either way.
    await self._kernel_security.deny(context, AUTHORIZATION, reason, subject)
    raise AccessDenied(AUTHORIZATION, reason, subject)

  async def _read(self, context: SecurityContext, route: WebRoute) -> dict:
    # The data function's record. Its dispatch has recorded its own refusal
    # and checked its answer against its model.
    response = await self._rpc.dispatch(context, RpcRequest(urn=route.urn, params="{}", correlation_key=str(uuid.uuid4()).upper()))
    if not response.ok:
      if response.error in DENIALS:
        raise AccessDenied(AUTHORIZATION, response.error, route.urn)
      if response.error == PROVIDER_UNAVAILABLE:
        raise ServiceUnavailable(response.error, route.urn)
      raise RuntimeError("%s answered %s" % (route.urn, response.error))
    return read_json(response.result)["element"]

  def _node(self, placement: WebPlacement, record: dict) -> WebNode:
    return WebNode(
      element=placement.element,
      properties=[WebProperty(name=name, value=value.text if value.field is None else record[value.field]) for name, value in placement.properties],
      children=[self._node(child, record) for child in placement.children],
    )

  # -- The page graph --------------------------------------------------------

  async def _load(self, context: SecurityContext) -> None:
    self._routes = {}
    try:
      routes = await self._rows(context, "db:contracts:web:route_read_all:1", {
        "key_guid": str, "pub_slug": str, "ref_template_element_guid": str, "pub_domain": str, "pub_subdomain": str, "pub_name": str,
        "pub_version": int, "pub_module": str, "pub_function": str, "pub_fields": list}, {"ref_element_model_guid": str})
      grants = await self._rows(context, "db:contracts:web:route_grant_read_all:1", {"key_guid": str}, {"ref_role_guid": str, "ref_entitlement_guid": str}, False)
      elements = await self._rows(context, "db:contracts:web:element_read_all:1", {"key_guid": str, "pub_name": str, "pub_kind": str}, {"ref_model_guid": str})
      properties = await self._rows(context, "db:contracts:web:element_property_read_all:1", {
        "key_guid": str, "ref_element_guid": str, "pub_name": str, "pub_type": str, "pub_ordinal": int}, {"pub_default_value": str})
      nodes = await self._rows(context, "db:contracts:web:node_read_all:1", {
        "key_guid": str, "ref_owner_element_guid": str, "ref_element_guid": str, "pub_ordinal": int}, {"ref_parent_node_guid": str})
      values = await self._rows(context, "db:contracts:web:node_value_read_all:1", {
        "pub_kind": str, "key_guid": str, "ref_node_guid": str, "ref_property_guid": str}, {
        "pub_value": str, "ref_owner_property_guid": str, "ref_field_model_guid": str, "pub_field_name": str, "pub_field_type": str,
        "pub_field_is_nullable": bool, "pub_field_is_collection": bool})
    except ValueError as e:
      logger.error("Web: %s; no route is drawable", e)
      return
    graph = WebGraph(
      elements={row["key_guid"]: row for row in elements},
      properties=_grouped(sorted(properties, key=lambda row: row["pub_ordinal"]), "ref_element_guid"),
      nodes=_grouped(sorted(nodes, key=lambda row: row["pub_ordinal"]), "ref_owner_element_guid"),
      values=_grouped(values, "ref_node_guid"),
    )
    granted = _grouped(grants, "key_guid")
    for row in routes:
      try:
        self._routes[row["pub_slug"]] = self._route(graph, row, granted.get(row["key_guid"], []))
      except Exception as e:
        logger.error("Web: route %s is not drawable: %s", row["pub_slug"], e)
    if self._routes:
      logger.info("Loaded %d drawable routes", len(self._routes))
    else:
      logger.warning("No drawable routes loaded")

  async def _rows(self, context: SecurityContext, op: str, required: dict[str, type], optional: dict[str, type], keyed: bool = True) -> list[dict]:
    # The rows with exactly the documented columns, keys in upper case. Raises
    # ValueError on a row of another shape, or a key given twice.
    raw = await self._database.query(DBRequest(op, {}, context))
    out, seen = [], set()
    for given in [] if raw is None else raw if isinstance(raw, list) else [raw]:
      if not isinstance(given, dict):
        raise ValueError("%s answered something that is not a row" % op)
      row = {}
      for column, kind in (required | optional).items():
        value = given.get(column)
        if value is None:
          if column in required:
            raise ValueError("%s answered a row without %s" % (op, column))
        elif type(value) is not kind:
          raise ValueError("%s answered a row whose %s is not a %s" % (op, column, kind.__name__))
        elif column == "key_guid" or column.startswith("ref_"):
          value = value.upper()
        row[column] = value
      if keyed and row["key_guid"] in seen:
        raise ValueError("%s answered %s twice" % (op, row["key_guid"]))
      seen.add(row["key_guid"])
      out.append(row)
    return out

  def _route(self, graph: WebGraph, row: dict, grants: list[dict]) -> WebRoute:
    template = graph.elements.get(row["ref_template_element_guid"])
    if template is None or template["pub_kind"] != TEMPLATE:
      raise ValueError("its template is not a %s" % TEMPLATE)
    if template["ref_model_guid"] is None:
      raise ValueError("template %s has no model" % template["pub_name"])
    urn = function_urn(row)
    if not self._rpc.registered(urn):
      raise ValueError("RPC does not have %s" % urn)
    if row["pub_module"] != MANAGER:
      raise ValueError("%s is not a function of %s" % (urn, MANAGER))
    if row["pub_fields"] != ["context"]:
      raise ValueError("%s takes more than the context" % urn)
    if row["ref_element_model_guid"] != template["ref_model_guid"]:
      raise ValueError("%s does not answer the model of template %s" % (urn, template["pub_name"]))
    return WebRoute(
      slug=row["pub_slug"],
      template=template["pub_name"],
      urn=urn,
      roles=tuple(sorted({grant["ref_role_guid"] for grant in grants if grant["ref_role_guid"]})),
      entitlements=tuple(sorted({grant["ref_entitlement_guid"] for grant in grants if grant["ref_entitlement_guid"]})),
      root=self._tree(graph, template, {}, ()),
    )

  def _tree(self, graph: WebGraph, owner: dict, given: dict[str, WebValue], path: tuple[str, ...]) -> WebPlacement:
    # The expanded tree of a template or a component. given holds the
    # component's own values by property key, path the components it is inside.
    nodes = graph.nodes.get(owner["key_guid"], [])
    keys = {node["key_guid"] for node in nodes}
    roots = [node for node in nodes if node["ref_parent_node_guid"] is None]
    if len(roots) != 1:
      raise ValueError("%s has %d roots" % (owner["pub_name"], len(roots)))
    children = _grouped([node for node in nodes if node["ref_parent_node_guid"] is not None], "ref_parent_node_guid")
    if not children.keys() <= keys:
      raise ValueError("a node of %s has a parent that is not of %s" % (owner["pub_name"], owner["pub_name"]))
    reached, queue = 0, [roots[0]]
    while queue:
      reached += 1
      queue.extend(children.get(queue.pop()["key_guid"], []))
    if reached != len(nodes):
      raise ValueError("the nodes of %s have a cycle" % owner["pub_name"])
    return self._place(graph, owner, roots[0], children, given, path)

  def _place(self, graph: WebGraph, owner: dict, node: dict, children: dict[str, list[dict]], given: dict[str, WebValue], path: tuple[str, ...]) -> WebPlacement:
    element = graph.elements.get(node["ref_element_guid"])
    if element is None or element["pub_kind"] not in (PRIMITIVE, COMPONENT):
      raise ValueError("a node of %s places what is neither a %s nor a %s" % (owner["pub_name"], PRIMITIVE, COMPONENT))
    name = element["pub_name"]
    properties = graph.properties.get(element["key_guid"], [])
    values = self._values(graph, owner, node, name, properties, given)
    below = children.get(node["key_guid"], [])
    if element["pub_kind"] == COMPONENT:
      if below:
        raise ValueError("component %s is placed with children in %s" % (name, owner["pub_name"]))
      if element["key_guid"] in path:
        raise ValueError("component %s is inside itself" % name)
      return self._tree(graph, element, values, path + (element["key_guid"],))
    for item in properties:
      if item["key_guid"] not in values:
        raise ValueError("property %s of a %s in %s has no value" % (item["pub_name"], name, owner["pub_name"]))
    return WebPlacement(
      element=name,
      properties=tuple((item["pub_name"], values[item["key_guid"]]) for item in properties),
      children=tuple(self._place(graph, owner, child, children, given, path) for child in below),
    )

  def _values(self, graph: WebGraph, owner: dict, node: dict, name: str, properties: list[dict], given: dict[str, WebValue]) -> dict[str, WebValue]:
    # The value of each property of the element a node places, by property key:
    # what the node gives, else the default. One that ends with none is left out.
    known = {item["key_guid"]: item for item in properties}
    out: dict[str, WebValue] = {}
    for item in properties:
      if item["pub_type"] != STRING:
        raise ValueError("property %s of %s is not a %s" % (item["pub_name"], name, STRING))
      if item["pub_default_value"] is not None:
        out[item["key_guid"]] = WebValue(item["pub_default_value"], None)
    sourced: set[str] = set()
    for row in graph.values.get(node["key_guid"], []):
      key = row["ref_property_guid"]
      if key not in known:
        raise ValueError("a node of %s gives %s a property that is not its own" % (owner["pub_name"], name))
      place = "property %s of a %s in %s" % (known[key]["pub_name"], name, owner["pub_name"])
      if key in sourced:
        raise ValueError("%s has more than one source" % place)
      sourced.add(key)
      value = self._value(graph, owner, row, known[key], place, given)
      if value is not None:
        out[key] = value
    return out

  def _value(self, graph: WebGraph, owner: dict, row: dict, target: dict, place: str, given: dict[str, WebValue]) -> WebValue | None:
    # What one source gives. None is a pass of a property that was given nothing.
    if row["pub_kind"] == LITERAL:
      if row["pub_value"] is None:
        raise ValueError("%s has a literal with no text" % place)
      return WebValue(row["pub_value"], None)
    if row["pub_kind"] == BINDING:
      if owner["pub_kind"] != TEMPLATE:
        raise ValueError("%s is bound outside a template" % place)
      if row["ref_field_model_guid"] != owner["ref_model_guid"] or row["pub_field_name"] is None:
        raise ValueError("%s is bound to a field that is not of the template's model" % place)
      if row["pub_field_type"] != STRING or row["pub_field_is_nullable"] is not False or row["pub_field_is_collection"] is not False:
        raise ValueError("%s is bound to %s, which is not one %s that is always there" % (place, row["pub_field_name"], STRING))
      return WebValue(None, row["pub_field_name"])
    if row["pub_kind"] == PASS:
      if owner["pub_kind"] != COMPONENT:
        raise ValueError("%s is passed outside a component" % place)
      source = next((item for item in graph.properties.get(owner["key_guid"], []) if item["key_guid"] == row["ref_owner_property_guid"]), None)
      if source is None:
        raise ValueError("%s is passed a property that is not of %s" % (place, owner["pub_name"]))
      if source["pub_type"] != target["pub_type"]:
        raise ValueError("%s is passed %s, which is of another type" % (place, source["pub_name"]))
      return given.get(source["key_guid"])
    raise ValueError("%s has a source of unknown kind" % place)

  async def on_seal(self):
    pass

  async def on_unseal(self):
    pass

  async def shutdown(self):
    self._routes = {}
    self._rpc = None
    self._security = None
    self._kernel_security = None
    self._configuration = None
    self._database = None
