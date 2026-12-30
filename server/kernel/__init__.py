from abc import ABC, abstractmethod
from fastapi import FastAPI
from pydantic import BaseModel, ConfigDict
from typing import Dict, TypeVar, Type
import asyncio, logging, os, uuid

from server.helpers import deterministic_guid, instance_key

logger = logging.getLogger(__name__.split('.')[-1])

# Database schema version this kernel is built for. Setup mode compares it
# with the database_version configuration row; the installer and migration
# scripts are generated from it.
DATABASE_VERSION = "0.3.9"

# The code a host ends its process with when its registry row says
# RELOADING, for the host runtime to restart it on: neither 0 (setup mode's
# clean stop) nor 1 (a refused start). 75 is EX_TEMPFAIL.
RELOAD_EXIT_CODE = 75

T = TypeVar("T", bound="BaseModule")


# ----------------------------------------------------------------------------
# BaseWorker
# ----------------------------------------------------------------------------
# Minimal abstract interface for long-running worker classes. A Worker is
# instantiated and owned by a module; it is not autodiscovered. The Worker
# role-name occupies the Provider slot in the Manager/Executor/Provider
# taxonomy (see docs/kernel_architecture.md §3) for subsystems that perform
# dispatched work rather than mediating an external resource.
#
#   start()   Begin the worker's work loop as a background task.
#   stop()    Signal the loop to stop and await its completion.
# ----------------------------------------------------------------------------

class BaseWorker(ABC):
  @abstractmethod
  async def start(self) -> None:
    pass

  @abstractmethod
  async def stop(self) -> None:
    pass



class BaseProvider(ABC):
  @abstractmethod
  async def connect(self):
    pass

  @abstractmethod
  async def disconnect(self):
    pass

# ----------------------------------------------------------------------------
# BaseModule
# ----------------------------------------------------------------------------
# Abstract base for all modules. The module loader is the gather
# (ModuleManager.discover): it walks the whole server/ folder and imports every
# file whose name ends in _module.py; the suffix is the only rule, the class is
# named from the file stem, one instance of each is registered. No folder list,
# no package filter, no order. The listing (etg.modules) does not
# choose what loads: after start_all the LifecycleManager's listing gate
# refuses the boot when a loaded module has no row, or a loadable row in a
# sealed package was not loaded.
#
# -- Lifecycle contract ------------------------------------------------------
#
#   __init__(app)   Synchronous. Initialize empty caches, null references.
#                   No async work. No dependency resolution. Called by
#                   ModuleManager.discover() for every module gathered.
#
#   startup()       Async. Resolve dependencies via get_module() + await_ready().
#                   Load data, open resources, raise_ready(). Called by
#                   ModuleManager.start_all(): every module at once via
#                   asyncio.gather; ordering emerges from await_ready()
#                   waits, not dispatch order.
#
#   on_seal()       Async. Post-init work. All modules are live and ready.
#                   Called by LifecycleManager._seal() after the listing
#                   gate. Runs concurrently across all modules. After all
#                   on_seal() calls complete, the lifecycle's _sealed_event
#                   is raised. Use this for reconciliation, finalization,
#                   or any work that requires the full module graph to be
#                   initialized.
#
#   on_unseal()     Async. Pre-shutdown signal. Stop accepting new work,
#                   flush in-flight operations, release external holds.
#                   Called by LifecycleManager._drain_all().
#                   Runs concurrently across all modules.
#
#   shutdown()      Async. Teardown. Clear caches, close resources, null
#                   references. Called by ModuleManager.stop_all().
#
# -- Dependency resolution ---------------------------------------------------
#
#   get_module(T)   Returns the registered instance of module type T.
#                   Call during startup() to get references to other modules.
#                   It also notes the pair (this class name, T's class name)
#                   with the lifecycle (app.state.lifecycle_manager
#                   .note_dependency) and nothing more: same argument, same
#                   return, no refusal, no ordering. The note is an
#                   observation for the boot gate, which the lifecycle runs
#                   after start_all against modules_dependencies.
#                   It cannot refuse at call time: the rows are unreadable
#                   until the Database modules are up.
#
#   await_ready()   Awaits until the target module has called raise_ready().
#                   Use after get_module() to ensure the dependency is
#                   initialized before using it.
#
#   raise_ready()   Signals that this module is initialized and safe for
#                   dependents to call into. Call at the end of startup()
#                   after all resources are live.
#
# -- Dependency graph --------------------------------------------------------
# Every module starts concurrently. Ordering is implicit: a module that
# calls `await dep.await_ready()` in its startup() will park until the
# dependency signals. This forms a dynamic DAG at runtime. The only
# constraint is no circular dependencies — two modules that each await
# the other's await_ready() will deadlock.
#
# Modules get their own references. The ModuleManager does not
# orchestrate composition, pass references, or know which module
# depends on which. It only calls the contract methods.
#
# -- Ready and sealed state --------------------------------------------------
# Two distinct states, two words:
#
#   Module-ready    This module has finished startup() and its contract
#                   is safe to call. Set by raise_ready(); observed by
#                   dependents via `await dep.await_ready()`. Backed by
#                   this module's own _ready_event.
#
#   Lifecycle-sealed  All modules have completed on_seal() and the full
#                   application graph is initialized. Set by the
#                   LifecycleManager at the end of _seal(); observed via
#                   `app.state.lifecycle_manager.is_sealed` (sync read) or
#                   `await app.state.lifecycle_manager.await_sealed()`
#                   (async wait). Backed by the lifecycle's _sealed_event.
#
# Both events are in-memory only. A full shutdown/startup cycle clears
# and re-raises them through the normal phase boundaries.
#
# ----------------------------------------------------------------------------

class BaseModule(ABC):
  def __init__(self, app: FastAPI):
    self.app = app
    self._ready_event = asyncio.Event()

  @abstractmethod
  async def startup(self):
    pass

  async def on_seal(self):
    await self._seal_manifest()

  async def _hook_fetch_seed_package(self):
    pass

  async def _hook_check_version(self) -> bool:
    return True

  async def _hook_install_seed_package(self):
    pass

  async def _seal_manifest(self):
    await self._hook_fetch_seed_package()
    if await self._hook_check_version():
      return
    try:
      await self._hook_install_seed_package()
    except Exception as e:
      logger.error("%s: _hook_install_seed_package failed: %s", self.__class__.__name__, e)
      return
    logger.info("%s: Sealed", self.__class__.__name__)

  @abstractmethod
  async def on_unseal(self):
    pass

  @abstractmethod
  async def shutdown(self):
    pass

  def raise_ready(self):
    self._ready_event.set()

  async def await_ready(self):
    await self._ready_event.wait()

  def get_module(self, module_type: Type[T]) -> T:
    self.app.state.lifecycle_manager.note_dependency(type(self).__name__, module_type.__name__)
    return self.app.state.module_manager.get(module_type)


# ----------------------------------------------------------------------------
# ModuleListing (future model): Defined here as a stub until the Setup package
# generates Pydantic models from the database.
# ----------------------------------------------------------------------------

class ModuleListing(BaseModel):
  key_guid: str
  ref_role_enum_guid: str | None = None
  ref_component_guid: str | None = None
  ref_package_guid: str | None = None
  pub_name: str
  pub_is_abstract: bool


# ----------------------------------------------------------------------------
# ModuleDependencyRow (future model): Defined here as a stub until the Setup
# package generates Pydantic models from the database.
# ----------------------------------------------------------------------------

class ModuleDependencyRow(BaseModel):
  pub_module: str
  pub_dependency: str
  pub_kind: str


# ----------------------------------------------------------------------------
# PackageManifestRow (future model): Defined here as a stub until the Setup
# package generates Pydantic models from the database.
# ----------------------------------------------------------------------------

class PackageManifestRow(BaseModel):
  key_guid: str
  pub_name: str
  pub_version: str
  pub_is_sealed: bool


# ----------------------------------------------------------------------------
# SecurityContext (future model): Defined here as a stub until the Setup
# package generates Pydantic models from the database.
# ----------------------------------------------------------------------------

class SecurityContext(BaseModel):
  model_config = ConfigDict(frozen=True)

  key_guid: str
  ref_actor_guid: str
  ref_principal_guid: str
  ref_parent_context_guid: str | None
  ref_channel_enum_guid: str
  ref_host_guid: str
  ref_instance_guid: str
  pub_sealed: bool
  ref_organization_guid: str


# ----------------------------------------------------------------------------
# AccessDenied: a refusal by a security layer, raised AFTER its denial row was
# written (or its write failed and was logged).
# ----------------------------------------------------------------------------
#   layer    a security_layer member name (IDENTITY, AUTHORIZATION, ACCESS)
#   reason   a denial_reason member name (NO_CONTEXT, NO_GRANT, ...)
#   subject  what was refused: the URN, or the operation
# Carries no account GUID.
# ----------------------------------------------------------------------------

class AccessDenied(Exception):
  def __init__(self, layer: str, reason: str, subject: str):
    super().__init__("%s %s %s" % (layer, reason, subject))
    self.layer = layer
    self.reason = reason
    self.subject = subject


# ----------------------------------------------------------------------------
# ServiceUnavailable: something outside the application that a call depends
# on did not answer (an identity provider). It is not a refusal of the
# caller: nothing is recorded, no denial row is written. RPC answers its
# reason and the route answers 503.
# ----------------------------------------------------------------------------
#   reason   what is unavailable (PROVIDER_UNAVAILABLE)
#   subject  which one: the provider's name
# ----------------------------------------------------------------------------

class ServiceUnavailable(Exception):
  def __init__(self, reason: str, subject: str):
    super().__init__("%s %s" % (reason, subject))
    self.reason = reason
    self.subject = subject


# ----------------------------------------------------------------------------
# InputRefused: a function cannot work with the input it was given, and the
# caller can put that right (a name of the wrong form, a text too long). It is
# no refusal of the caller: nothing is recorded. RPC answers INVALID_INPUT with
# the detail.
# ----------------------------------------------------------------------------
#   detail   the field and what is wrong with it, for the caller to read: a
#            limit may be named, the value given never is
# ----------------------------------------------------------------------------

class InputRefused(Exception):
  def __init__(self, detail: str):
    super().__init__(detail)
    self.detail = detail


# ----------------------------------------------------------------------------
# DatabaseVersionMismatch: the database is at another schema version, older or
# newer, than the one this kernel is built for. The lifespan answers it with
# the setup-required page; its message is for the log only.
# ----------------------------------------------------------------------------

class DatabaseVersionMismatch(RuntimeError):
  pass


# ----------------------------------------------------------------------------
# kernel_context: the context the kernel itself works under (bootstrap reads,
# the host registry, the heartbeat and the stale sweep, the listing gate).
# ----------------------------------------------------------------------------
# Derived by formula over NS_HASH and the hostname EnvironmentVariablesModule
# reads; any module derives it, nothing passes it. Key per process:
# system_security_contexts:kernel.<hostname>.<pid>. Actor and principal are
# the service account (system_accounts_users:service); no parent; channel KERNEL; host
# and instance are both this process's registered service_hosts row
# (instance_key). Not sealed. Its organization is the service account's own
# (system_organizations:service). KernelSecurityExecutionModule writes its row
# once the host row exists.
# ----------------------------------------------------------------------------

def kernel_context(namespace: uuid.UUID, hostname: str) -> SecurityContext:
  service = deterministic_guid(namespace, 'system_accounts_users', 'service')
  instance = instance_key(namespace, hostname)
  return SecurityContext(
    key_guid=deterministic_guid(namespace, 'system_security_contexts', 'kernel.%s.%d' % (hostname, os.getpid())),
    ref_actor_guid=service,
    ref_principal_guid=service,
    ref_parent_context_guid=None,
    ref_channel_enum_guid=deterministic_guid(namespace, 'primitives_enums', 'security_channel.KERNEL'),
    ref_host_guid=instance,
    ref_instance_guid=instance,
    pub_sealed=False,
    ref_organization_guid=deterministic_guid(namespace, 'system_organizations', 'service'),
  )
