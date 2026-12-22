import base64
import inspect
import json
import logging
import uuid
from dataclasses import dataclass

from fastapi import FastAPI
from pydantic import BaseModel

from server.kernel import AccessDenied, BaseModule, InputRefused, SecurityContext, ServiceUnavailable, kernel_context
from server.kernel.database_operations_module import DatabaseOperationsModule, DBRequest
from server.kernel.environment_variables_module import EnvironmentVariablesModule
from server.kernel.kernel_security_operations_module import KernelSecurityOperationsModule
from .security_operations_module import SecurityOperationsModule

logger = logging.getLogger(__name__.split('.')[-1])

# ----------------------------------------------------------------------------
# RpcRequest, RpcResponse, RpcToolField, RpcTool (future models): Defined here
# as stubs until the Setup package generates Pydantic models from the database.
# ----------------------------------------------------------------------------

class RpcRequest(BaseModel):
  urn: str
  params: str
  correlation_key: str


class RpcResponse(BaseModel):
  ok: bool
  model: str
  result: str | None = None
  error: str | None = None
  # What is wrong with the parameters, past both gates: the field and the
  # fault, never a value. With MALFORMED_OP it is this module's, with
  # INVALID_INPUT the function's own.
  detail: str | None = None


# One input field: type is a JSON Schema type, default a JSON literal. A
# record's own fields are nested; none on an object means it is untyped.
class RpcToolField(BaseModel):
  name: str
  type: str
  is_nullable: bool
  is_collection: bool
  default: str | None
  fields: list["RpcToolField"]


class RpcTool(BaseModel):
  name: str
  urn: str
  description: str
  fields: list[RpcToolField]


# One field of a model, resolved once from its row of model_field_read_all:1:
# what dispatch checks, what a tool field tells, what a binding is typed from.
# type is the primitive's pub_json_type ('object' for a record), typescript its
# pub_typescript_type, model the key of the record it nests ('' for a primitive).
@dataclass(frozen=True)
class RpcSlot:
  name: str
  type: str
  typescript: str | None
  model: str
  is_nullable: bool
  is_collection: bool
  default: str | None


# One dispatchable function, as db:contracts:urn:function_read_all:1 and
# read_grants:1 describe it. slots are the input model's fields other than
# context, in order, and fields the same as tool fields; output is the key of
# the output model, whose one field is element or elements (none on 'void').
# roles and entitlements are the two gates (upper-case keys). channels are the
# ones it is offered on, each with what its clients are told
# (channel_read_all:1), none by default.
@dataclass(frozen=True)
class RpcFunction:
  key_guid: str
  urn: str
  module: str
  function: str
  role: str
  output_model: str
  output: str
  slots: tuple[RpcSlot, ...]
  fields: tuple[RpcToolField, ...]
  roles: tuple[str, ...]
  entitlements: tuple[str, ...]
  channels: dict[str, str]


# ----------------------------------------------------------------------------
# RpcExecutionModule
# ----------------------------------------------------------------------------
# Executor (Execution) for the Rpc component: one urn request through the
# security gates to one module function. It holds the RPC registry: every
# function of the urn namespace bound to a module function, with its two
# gates, loaded once at startup under the kernel context. The registry is the
# contract, not a verdict: the decoration is resolved for every request and
# never cached.
#
# -- dispatch(session, request), in order -----------------------------------
# The request runs under the caller's security context as it is handed in
# (the session): it is carried, never copied and never written. Deny path
# first. Every refusal writes its denial row through
# KernelSecurityOperationsModule.deny (layer AUTHORIZATION, the reason, the
# URN as subject) under that context, then answers
# RpcResponse(ok False, model 'void', error <reason>). Nothing raises out.
#   0. the session is a SecurityContext        else NO_CONTEXT (under the kernel context)
#      (a request that is not an RpcRequest is MALFORMED_OP from here on)
#   1. parse the URN, exactly urn:<domain>:<subdomain>:<function>:<version>
#                                              else MALFORMED_OP
#   2. find the function in the registry       else UNKNOWN_TERM
#   3. resolve the decoration of the actor     else DISABLED_ACCOUNT
#   4. evaluate it against the function's roles AND entitlements
#                                              else NO_GRANT
#   5. the target module's role is MANAGER or PRIMITIVE and it resolves, by
#      name through app.state.module_manager.get_by_name, to a public callable
#                                              else UNKNOWN_TERM
#   6. params is strict JSON (no member name twice, every number finite): an
#      object whose keys are exactly the input fields other than context, each
#      of its field's type, a record's fields the same way; a BOOL takes true,
#      false, 0 or 1 and no integer takes a boolean
#                                              else MALFORMED_OP, with detail
#   7. fn(context, **params), awaited when it returns an awaitable
#   8. the return is what the output model declares: nothing on 'void';
#      otherwise {"element": x} or {"elements": [...]}, checked field by field
#      as the parameters are, null only where the field is nullable
#                                              else INVALID_OUTPUT
# An exception inside a check is that check's refusal. An AccessDenied raised
# by the function itself was recorded by the layer that raised it; its reason
# is answered as is. A ServiceUnavailable raised by the function (something
# outside the application did not answer) is no refusal: its reason is
# answered and nothing is recorded. An InputRefused is the function's word on
# its input: INVALID_INPUT with its detail, and nothing is recorded. Any other
# failure of the function answers FAILED. A return that is not what the
# function declares answers INVALID_OUTPUT: the function has run and what it
# wrote stays written, so it is not FAILED (a workflow retries FAILED) and not
# a denial.
#
# The target is resolved at call time, never awaited at startup: Rpc does not
# wait on the modules it dispatches to (Gateway, Workflow wait on Rpc).
#
# -- Contract ----------------------------------------------------------------
#   dispatch(session, request) -> RpcResponse
#   registered(urn) -> bool          [sync, cache-only] the URN is dispatchable
#   tools(context) -> list[RpcTool]  the functions offered on the caller's
#                                    channel whose two gates the caller passes
#   read_json(text)                  [module] strict JSON, for dispatch and for
#                                    the gateway where a body is first read
#   render_bindings(roots, function_rows, field_rows, model_rows) -> str
#                                    [module] the TypeScript of the named urn
#                                    functions and the records they reach, from
#                                    the same rows the registry loads
#
# -- Dependencies ------------------------------------------------------------
#   DatabaseOperationsModule (the registry reads)
#   EnvironmentVariablesModule (NS_HASH and the hostname: the kernel context)
#   KernelSecurityOperationsModule (deny)
#   SecurityOperationsModule (resolve_decoration, evaluate)
# ----------------------------------------------------------------------------

NAMESPACE = "urn"
CONTEXT_FIELD = "context"
LAYER = "AUTHORIZATION"
VOID = "void"
FAILED = "FAILED"
INVALID_INPUT = "INVALID_INPUT"
INVALID_OUTPUT = "INVALID_OUTPUT"
# The module roles a URN may dispatch to: the public surfaces of a component.
DISPATCHABLE_ROLES = ("MANAGER", "PRIMITIVE")
# A primitive type's pub_json_type to what json.loads makes of it, and a
# default's stored text to its value.
JSON_TYPES = {"string": str, "integer": int, "number": (int, float), "boolean": bool, "object": dict, "array": list}
JSON_DEFAULTS = {"string": str, "integer": int, "number": float, "boolean": lambda text: text == "True"}


def read_json(text: str | bytes):
  """JSON read strictly: a member name given twice, or a number that is not
  finite, is not JSON here. Raises ValueError."""
  def members(pairs):
    out = dict(pairs)
    if len(out) != len(pairs):
      raise ValueError("a member name is repeated")
    return out
  def number(text):
    value = float(text)
    if value != value or value in (float("inf"), float("-inf")):
      raise ValueError("a number is not finite")
    return value
  return json.loads(text, object_pairs_hook=members, parse_float=number, parse_constant=number)


def function_urn(row: dict) -> str:
  return "%s:%s:%s:%s:%s" % (NAMESPACE, row.get("pub_domain"), row.get("pub_subdomain"), row.get("pub_name"), row.get("pub_version"))


def model_slots(field_rows: list[dict]) -> dict[str, tuple[RpcSlot, ...]]:
  """Every model's fields in order, by the model's key. A model with a field
  that cannot be read is left out, so whatever needs it is refused."""
  rows: dict[str, list[dict]] = {}
  for row in field_rows:
    rows.setdefault(str(row.get("ref_model_guid") or "").upper(), []).append(row)
  out: dict[str, tuple[RpcSlot, ...]] = {}
  for model, fields in rows.items():
    try:
      slots = []
      for row in sorted(fields, key=lambda r: r["pub_ordinal"]):
        nested = str(row.get("ref_type_model_guid") or "").upper()
        kind = "object" if nested else row["pub_json_type"]
        name = row["pub_name"]
        if not isinstance(name, str) or not name.isascii() or not name.isidentifier() or kind not in JSON_TYPES:
          raise ValueError(name)
        if not isinstance(row["pub_is_nullable"], bool) or not isinstance(row["pub_is_collection"], bool):
          raise ValueError(name)
        default = row.get("pub_default_value")
        if default is not None:
          default = json.dumps(JSON_DEFAULTS[kind](default))
        slots.append(RpcSlot(name=name, type=kind, typescript=row.get("pub_typescript_type"), model=nested,
                             is_nullable=row["pub_is_nullable"], is_collection=row["pub_is_collection"], default=default))
      out[model] = tuple(slots)
    except Exception as e:
      logger.error("RPC registry: model %s has a field that cannot be read (%s); nothing that uses it is dispatchable", model, e)
  return out


def output_slot(row: dict, slots: dict[str, tuple[RpcSlot, ...]]) -> RpcSlot | None:
  """The one field a function answers in, None on 'void'. Raises when the
  output model is not one of the three shapes or reaches a model that cannot
  be read. A record may contain itself: records are checked by key."""
  model = str(row.get("ref_output_model_guid") or "").upper()
  wrapper = slots.get(model, ())
  if row.get("pub_output_model") == VOID:
    if wrapper:
      raise ValueError("the void model has fields")
    return None
  if len(wrapper) != 1 or (wrapper[0].name, wrapper[0].is_collection) not in (("element", False), ("elements", True)):
    raise ValueError("the output model is not one field named element or elements")
  seen, queue = set(), [wrapper[0].model]
  while queue:
    key = queue.pop()
    if key and key not in seen:
      seen.add(key)
      queue.extend(slot.model for slot in slots[key])
  return wrapper[0]


def render_bindings(roots: list[str], function_rows: list[dict], field_rows: list[dict], model_rows: list[dict]) -> str:
  """The TypeScript of the named urn functions and of the records they reach,
  from the rows the registry loads. The same rows give the same text. Raises
  ValueError, naming what stops it: no root, a root that is no function or
  cannot be read, a type the canonical map does not spell as a type name, a
  name that is not an identifier, two things that would bear one name."""
  slots = model_slots(field_rows)
  names = {str(row.get("key_guid") or "").upper(): row.get("pub_name") for row in model_rows}
  functions = {function_urn(row): row for row in function_rows}
  if not roots:
    raise ValueError("no urn was named")
  taken: dict[str, str] = {"call": "the transport's import"}

  def claim(name, owner: str) -> str:
    if not isinstance(name, str) or not name.isascii() or not name.isidentifier():
      raise ValueError("%s: %r is not an identifier" % (owner, name))
    if name in taken:
      raise ValueError("%s and %s would both be named %s" % (taken[name], owner, name))
    taken[name] = owner
    return name

  records: dict[str, str] = {}
  order: list[str] = []

  def typed(slot: RpcSlot, owner: str) -> str:
    if slot.model:
      if slot.model not in records:
        model = names.get(slot.model)
        if not isinstance(model, str) or slot.model not in slots:
          raise ValueError("%s.%s nests a model that cannot be read" % (owner, slot.name))
        records[slot.model] = claim("".join(part.capitalize() for part in model.split("_")), "model %s" % model)
        order.append(slot.model)
      text = records[slot.model]
    else:
      text = slot.typescript
      name = text
      while isinstance(name, str) and name.endswith("[]"):
        name = name[:-2]
      if not isinstance(name, str) or not name.isascii() or not name.isidentifier():
        raise ValueError("%s.%s: the type map gives %r, which is not a type name" % (owner, slot.name, text))
    return "%s%s%s" % (text, "[]" if slot.is_collection else "", " | null" if slot.is_nullable else "")

  calls = []
  for urn in sorted(set(roots)):
    row = functions.get(urn)
    if row is None:
      raise ValueError("%s is not a urn function" % urn)
    inputs = slots.get(str(row.get("ref_input_model_guid") or "").upper(), ())[1:]
    try:
      output = output_slot(row, slots)
    except Exception as e:
      raise ValueError("%s: %s" % (urn, e))
    name = claim(urn.removeprefix(NAMESPACE + ":").replace(":", "_"), urn)
    answers = "void" if output is None else typed(output, urn)
    members = ["%s%s: %s" % (slot.name, "?" if slot.is_nullable or slot.default is not None else "", typed(slot, urn)) for slot in inputs]
    passed = ["%s: params.%s%s" % (slot.name, slot.name, " ?? %s" % (slot.default or "null") if slot.is_nullable or slot.default is not None else "") for slot in inputs]
    calls.append("export async function %s(%s): Promise<%s> {\n  %sawait call(%s, {%s})%s;\n}\n" % (
      name, "params: { %s }" % "; ".join(members) if members else "", answers,
      "" if output is None else "return (", json.dumps(urn), " %s " % ", ".join(passed) if passed else "",
      "" if output is None else ") as %s" % answers))
  interfaces = []
  for model in order:  # grows while it is walked: a record's own records follow it
    fields = ["  %s: %s;\n" % (slot.name, typed(slot, "model %s" % names[model])) for slot in slots[model]]
    interfaces.append("export interface %s {\n%s}\n" % (records[model], "".join(fields)))
  head = "// Generated by make bindings %s from the RPC registry; edit the rows, not this file.\n\nimport { call } from './transport';\n" % " ".join(sorted(set(roots)))
  return "\n".join([head] + interfaces + calls)


class OutputFault(ValueError):
  """A return that is not what the function's output model declares: the place and the fault, never a value."""


class RpcExecutionModule(BaseModule):
  def __init__(self, app: FastAPI):
    super().__init__(app)
    self._database: DatabaseOperationsModule | None = None
    self._kernel_security: KernelSecurityOperationsModule | None = None
    self._security: SecurityOperationsModule | None = None
    self._kernel: SecurityContext | None = None
    self._functions: dict[str, RpcFunction] = {}
    self._slots: dict[str, tuple[RpcSlot, ...]] = {}

  async def startup(self):
    self._database = self.get_module(DatabaseOperationsModule)
    await self._database.await_ready()
    env = self.get_module(EnvironmentVariablesModule)
    await env.await_ready()
    self._kernel_security = self.get_module(KernelSecurityOperationsModule)
    await self._kernel_security.await_ready()
    self._security = self.get_module(SecurityOperationsModule)
    await self._security.await_ready()
    self._kernel = kernel_context(uuid.UUID(env.get("NS_HASH")), env.get_hostname())
    await self._load(self._kernel)
    self.raise_ready()

  async def _load(self, context: SecurityContext) -> None:
    # A row that does not describe a dispatchable function is left out (and
    # so refused as UNKNOWN_TERM): the registry is a whitelist.
    grants: dict[str, tuple[set[str], set[str]]] = {}
    for row in await self._rows("db:contracts:urn:grant_read_all:1", context):
      key = str(row.get("key_guid") or "").upper()
      if not key:
        continue
      roles, entitlements = grants.setdefault(key, (set(), set()))
      if row.get("ref_role_guid"):
        roles.add(str(row["ref_role_guid"]).upper())
      if row.get("ref_entitlement_guid"):
        entitlements.add(str(row["ref_entitlement_guid"]).upper())
    offers: dict[str, dict[str, str]] = {}
    for row in await self._rows("db:contracts:urn:channel_read_all:1", context):
      if row.get("key_guid") and row.get("ref_channel_enum_guid") and row.get("pub_description"):
        offers.setdefault(str(row["key_guid"]).upper(), {})[str(row["ref_channel_enum_guid"]).upper()] = row["pub_description"]
    models = model_slots(await self._rows("db:contracts:modules:model_field_read_all:1", context))
    functions: dict[str, RpcFunction] = {}
    duplicates: set[str] = set()
    for row in await self._rows("db:contracts:urn:function_read_all:1", context):
      entry = self._entry(row, grants, offers, models)
      if entry is None:
        continue
      if entry.urn in functions:
        duplicates.add(entry.urn)
        continue
      functions[entry.urn] = entry
    for urn in duplicates:
      logger.error("RPC registry: %s is listed more than once; it is not dispatchable", urn)
      functions.pop(urn, None)
    self._functions = functions
    self._slots = models
    if self._functions:
      logger.info("Loaded %d RPC functions", len(self._functions))
    else:
      logger.warning("No RPC functions loaded (empty registry or operation not found)")

  def _entry(self, row: dict, grants: dict[str, tuple[set[str], set[str]]], offers: dict[str, dict[str, str]], models: dict[str, tuple[RpcSlot, ...]]) -> RpcFunction | None:
    names = ("pub_domain", "pub_subdomain", "pub_name", "pub_module", "pub_function", "key_guid")
    if not all(isinstance(row.get(n), str) and row.get(n) for n in names) or not isinstance(row.get("pub_version"), int):
      logger.error("RPC registry: a function row is incomplete; it is not dispatchable")
      return None
    urn = function_urn(row)
    if row["pub_function"].startswith("_"):
      logger.error("RPC registry: %s names a private function; it is not dispatchable", urn)
      return None
    fields = row.get("pub_fields")
    # pub_fields arrives parsed: a list of field names that includes context.
    if not isinstance(fields, list) or not all(isinstance(f, str) and f for f in fields):
      logger.error("RPC registry: %s has no field list; it is not dispatchable", urn)
      return None
    if not fields or fields[0] != CONTEXT_FIELD or fields.count(CONTEXT_FIELD) != 1 or len(set(fields)) != len(fields):
      logger.error("RPC registry: %s does not take context first; it is not dispatchable", urn)
      return None
    slots = models.get(str(row.get("ref_input_model_guid") or "").upper(), ())[1:]
    if [slot.name for slot in slots] != fields[1:]:
      logger.error("RPC registry: %s: the typed fields are not its field list; it is not dispatchable", urn)
      return None
    try:
      typed = self._fields(slots, models, ())
    except Exception as e:
      logger.error("RPC registry: %s has an input that cannot be read (%s); it is not dispatchable", urn, type(e).__name__)
      return None
    try:
      output_slot(row, models)
    except Exception as e:
      logger.error("RPC registry: %s has an output that cannot be read (%s); it is not dispatchable", urn, e)
      return None
    key = row["key_guid"].upper()
    roles, entitlements = grants.get(key, (set(), set()))
    return RpcFunction(
      key_guid=key,
      urn=urn,
      module=row["pub_module"],
      function=row["pub_function"],
      role=str(row.get("pub_role") or ""),
      output_model=row["pub_output_model"],
      output=str(row.get("ref_output_model_guid") or "").upper(),
      slots=slots,
      fields=tuple(typed),
      roles=tuple(sorted(roles)),
      entitlements=tuple(sorted(entitlements)),
      channels=offers.get(key, {}),
    )

  def _fields(self, slots: tuple[RpcSlot, ...], models: dict[str, tuple[RpcSlot, ...]], path: tuple[str, ...]) -> list[RpcToolField]:
    # The input fields as a client is told them, records nested. A record whose
    # fields cannot be read is never passed unchecked, and an input may not
    # contain itself.
    out = []
    for slot in slots:
      if slot.model in path:
        raise ValueError("a model contains itself")
      fields = self._fields(models[slot.model], models, path + (slot.model,)) if slot.model else []
      if slot.model and not fields:
        raise ValueError("a nested model has no fields")
      out.append(RpcToolField(name=slot.name, type=slot.type, is_nullable=slot.is_nullable, is_collection=slot.is_collection, default=slot.default, fields=fields))
    return out

  def registered(self, urn: str) -> bool:
    return isinstance(urn, str) and urn in self._functions

  async def tools(self, context: SecurityContext) -> list[RpcTool]:
    decoration = await self._security.resolve_decoration(context)
    channel = context.ref_channel_enum_guid.upper()
    return [
      RpcTool(name=entry.urn.removeprefix(NAMESPACE + ":").replace(":", "_"), urn=entry.urn, description=entry.channels[channel], fields=list(entry.fields))
      for _, entry in sorted(self._functions.items())
      if channel in entry.channels
      and self._security.evaluate(decoration, list(entry.roles), list(entry.entitlements)) is True
    ]

  async def dispatch(self, session: SecurityContext, request: RpcRequest) -> RpcResponse:
    subject = request.urn if isinstance(request, RpcRequest) and isinstance(request.urn, str) else ""
    correlation = request.correlation_key if isinstance(request, RpcRequest) else ""

    # 0. The caller's security context. The request runs under it as it is:
    # carried, never copied, never written.
    if not isinstance(session, SecurityContext):
      return await self._refuse(self._kernel, "NO_CONTEXT", subject, correlation)
    context = session
    if not isinstance(request, RpcRequest):
      return await self._refuse(context, "MALFORMED_OP", subject, correlation)

    # 1. The URN parses.
    if not self._parses(request.urn):
      return await self._refuse(context, "MALFORMED_OP", subject, correlation)

    # 2. The function is registered.
    entry = self._functions.get(request.urn)
    if entry is None:
      return await self._refuse(context, "UNKNOWN_TERM", subject, correlation)

    # 3. The decoration of the actor, for this request.
    try:
      decoration = await self._security.resolve_decoration(context)
    except Exception:
      return await self._refuse(context, "DISABLED_ACCOUNT", subject, correlation)

    # 4. Both gates.
    try:
      granted = self._security.evaluate(decoration, list(entry.roles), list(entry.entitlements))
    except Exception:
      granted = False
    if granted is not True:
      return await self._refuse(context, "NO_GRANT", subject, correlation)

    # 5. The target: a public callable of a loaded MANAGER or PRIMITIVE.
    fn = self._target(entry)
    if fn is None:
      return await self._refuse(context, "UNKNOWN_TERM", subject, correlation)

    # 6. The parameters: exactly the input fields other than context.
    params, fault = self._params(request.params, entry)
    if params is None:
      # A name nobody declared is the caller's own text: answered, never logged.
      return await self._refuse(context, "MALFORMED_OP", subject, correlation, fault, "unknown field" if fault.startswith("unknown field") else fault)

    # 7. The call, under the caller's context.
    try:
      result = fn(context, **params)
      if inspect.isawaitable(result):
        result = await result
    except AccessDenied as e:
      # Recorded by the layer that raised it; answered as is.
      logger.warning("RPC %r refused inside the function (%s): %s %s", subject, correlation, e.layer, e.reason)
      return RpcResponse(ok=False, model=VOID, result=None, error=e.reason)
    except ServiceUnavailable as e:
      # Not a refusal: nothing is recorded.
      logger.warning("RPC %r unavailable (%s): %s %s", subject, correlation, e.reason, e.subject)
      return RpcResponse(ok=False, model=VOID, result=None, error=e.reason)
    except InputRefused as e:
      logger.warning("RPC %r refused its input (%s): %s", subject, correlation, e.detail)
      return RpcResponse(ok=False, model=VOID, result=None, error=INVALID_INPUT, detail=e.detail)
    except Exception as e:
      logger.error("RPC %r failed (%s): %s", subject, correlation, type(e).__name__)
      return RpcResponse(ok=False, model=VOID, result=None, error=FAILED)

    # 8. The result, as the output model declares it. The function has run.
    try:
      return self._response(entry, result)
    except OutputFault as e:
      logger.error("RPC %r returned what its output model does not declare (%s): %s", subject, correlation, e)
    except Exception as e:
      logger.error("RPC %r returned a result that does not serialize (%s): %s", subject, correlation, type(e).__name__)
    return RpcResponse(ok=False, model=VOID, result=None, error=INVALID_OUTPUT)

  async def _refuse(self, context: SecurityContext | None, reason: str, subject: str, correlation: str, detail: str | None = None, noted: str | None = None) -> RpcResponse:
    # The denial row first, then the answer. deny() logs its own write
    # failure; nothing here raises.
    try:
      if context is None:
        raise RuntimeError("no context to record the denial under")
      await self._kernel_security.deny(context, LAYER, reason, subject)
    except Exception as e:
      logger.error("RPC denial write failed (%s %s): %s", LAYER, reason, type(e).__name__)
    noted = noted or detail
    logger.warning("RPC refused %r (%s): %s%s", subject[:256], correlation, reason, " (%s)" % noted if noted else "")
    return RpcResponse(ok=False, model=VOID, result=None, error=reason, detail=detail)

  def _parses(self, urn: str) -> bool:
    if not isinstance(urn, str):
      return False
    segments = urn.split(":")
    if len(segments) != 5 or segments[0] != NAMESPACE:
      return False
    if not all(segments[1:4]):
      return False
    version = segments[4]
    return version.isascii() and version.isdigit()

  def _target(self, entry: RpcFunction):
    try:
      if entry.role not in DISPATCHABLE_ROLES or entry.function.startswith("_"):
        return None
      instance = self.app.state.module_manager.get_by_name(entry.module)
      if instance is None:
        return None
      fn = getattr(instance, entry.function, None)
      return fn if callable(fn) else None
    except Exception:
      return None

  def _params(self, text: str, entry: RpcFunction) -> tuple[dict | None, str | None]:
    # The parameters, or what is wrong with them.
    try:
      params = read_json(text) if isinstance(text, str) else None
    except Exception:
      return None, "the parameters are not JSON"
    fault = self._fault(entry.slots, params, "")
    return (None, fault) if fault else (params, None)

  def _fault(self, slots: tuple[RpcSlot, ...], given, path: str) -> str | None:
    # What is wrong with an object against a model's fields, or None. Inputs
    # and outputs alike. A name the caller sent is cut short; a value is never
    # repeated. A BOOL given as 0 or 1 is made false or true where it stands.
    if not isinstance(given, dict):
      return "%s is not an object" % (path.rstrip(".") or "the parameters")
    known = {slot.name for slot in slots}
    for name in given:
      if name not in known:
        return "unknown field %s%r" % (path, name[:64])
    for slot in slots:
      name = path + slot.name
      if slot.name not in given:
        return "%s is missing" % name
      value = given[slot.name]
      if value is None:
        if not slot.is_nullable:
          return "%s is null" % name
        continue
      if slot.is_collection and not isinstance(value, list):
        return "%s is not a list" % name
      for i, element in enumerate(value if slot.is_collection else [value]):
        place = "%s[%d]" % (name, i) if slot.is_collection else name
        if slot.type == "boolean" and type(element) is int and element in (0, 1):
          element = bool(element)
          if slot.is_collection:
            value[i] = element
          else:
            given[slot.name] = element
        if not isinstance(element, JSON_TYPES[slot.type]) or (isinstance(element, bool) and slot.type != "boolean"):
          return "%s is not of type %s" % (place, slot.type)
        fault = self._fault(self._slots[slot.model], element, place + ".") if slot.model else None
        if fault:
          return fault
    return None

  def _response(self, entry: RpcFunction, result) -> RpcResponse:
    if entry.output_model == VOID:
      if result is not None:
        raise OutputFault("a void function returned a value")
      return RpcResponse(ok=True, model=VOID, result=None, error=None)
    if isinstance(result, list):
      document = {"elements": [self._plain(element) for element in result]}
    else:
      document = {"element": self._plain(result)}
    fault = self._fault(self._slots[entry.output], document, "")
    if fault:
      raise OutputFault(fault)
    return RpcResponse(ok=True, model=entry.output_model, result=json.dumps(document, allow_nan=False), error=None)

  def _plain(self, value):
    # The reflection's primitives and records; anything else is not a result.
    if isinstance(value, BaseModel):
      return value.model_dump(mode="json")
    if value is None or isinstance(value, (str, bool, int, float)):
      return value
    if isinstance(value, uuid.UUID):
      return str(value).upper()
    if isinstance(value, bytes):
      return base64.b64encode(value).decode("ascii")
    raise TypeError("a %s is not a result type" % type(value).__name__)

  async def _rows(self, op: str, context: SecurityContext) -> list[dict]:
    raw = await self._database.query(DBRequest(op, {}, context))
    rows = [] if raw is None else raw if isinstance(raw, list) else [raw]
    return [row for row in rows if isinstance(row, dict)]

  async def on_seal(self):
    pass

  async def on_unseal(self):
    pass

  async def shutdown(self):
    self._functions = {}
    self._slots = {}
    self._security = None
    self._kernel_security = None
    self._database = None
    self._kernel = None
