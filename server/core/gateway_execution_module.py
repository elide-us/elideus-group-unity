import asyncio
import logging
import uuid

from fastapi import FastAPI
from fastapi.routing import APIRoute, Mount
from pydantic import ValidationError

from server.kernel import BaseModule, SecurityContext, kernel_context
from server.kernel.database_operations_module import DatabaseOperationsModule, DBRequest
from server.kernel.environment_variables_module import EnvironmentVariablesModule
from server.kernel.kernel_configuration_module import KernelConfigurationModule
from server.kernel.kernel_security_operations_module import KernelSecurityOperationsModule
from server.helpers import deterministic_guid, discover_classes, snake_to_pascal
from .gateway_execution_providers import BaseGatewayProvider, BaseGatewayWorker, IoRequest, IoResponse, RouteRow
from .auth_operations_module import AuthOperationsModule
from .rpc_operations_module import RpcOperationsModule
from .workflow_operations_module import WorkflowOperationsModule
from .discord_operations_module import DiscordOperationsModule
from .discord_execution_module import GuildSyncResult

logger = logging.getLogger(__name__.split('.')[-1])

# ----------------------------------------------------------------------------
# GatewayExecutionModule
# ----------------------------------------------------------------------------
# Executor (Execution) for the IoGateway subsystem: the normalization layer
# every crossing of the application boundary passes through, in or out. Owns
# the gateway providers (one <channel>_gateway_provider per external thing),
# keyed by channel (the provider's stem: 'discord' for
# discord_gateway_provider) and their workers. The guild
# registry (system_discord_guilds) is the Discord component's: the sync hands
# the client's guild list to DiscordOperationsModule (Aaron 2026-11-03).
# Security is not a provider and is not here.
#
# Five channels are built: Discord (outbound, and the guild registry), RPC,
# OAuth, MCP and Client (inbound). Every other provider is a stub; a dispatch to a
# stub raises from the base handle(), a send to one raises here: never a
# silent no-op.
#
# The RPC channel: on seal the gateway mints ONE anonymous session context
# (KernelSecurityOperationsModule.mint: no parent, actor and principal the
# anonymous account system_accounts_users:anonymous by formula, channel RPC, sealed).
# It lives in memory: every anonymous request runs under it and nothing is
# written for it unless a refusal is recorded under it.
# The RPC provider is constructed with RpcOperationsModule.dispatch, a getter
# for that session (None before seal and from unseal on), the credential
# resolver and the gateway's denial writer. A request with a bearer runs
# under a context built in memory for the account Auth resolves it to (no
# parent, actor and principal the account, channel RPC, sealed); a bearer
# Auth refuses is refused here (IDENTITY, Auth's reason) and never treated
# as anonymous. Everything else runs under the session. The gateway decides
# nothing else: every other gate is RPC's.
#
# The OAuth channel only proxies: each of its addresses becomes one RPC
# dispatch, to the urn function its row names, under a second context the
# gateway mints at seal beside the session: the same anonymous account,
# channel OAUTH, sealed, in memory. It is constructed as the RPC channel is,
# with a getter for that context and no credential resolver: an OAuth address
# speaks for no account, and its channel is that context's, never anything a
# request says. The MCP channel is constructed as the RPC channel is, with a
# resolver that accepts an MCP access token alone and builds the context on
# channel MCP. The Client channel hands the browser application to every
# address nothing else declares: it dispatches nothing, and is constructed
# with the first segments of the other declared addresses, under which it
# answers 404. They are taken from the address rows, never listed here.
#
# The server's addresses are the gateway's: each is a row of etg.http_routes
# naming the module that owns it and the function that answers, and the row
# is the only place its path, methods and name are written. At startup the
# executor reads them (db:contracts:http:route_read_all:1, in ordinal order)
# and binds every LIVE row whose module is one of its providers to that provider's
# method on the app; then the app's whole route list must equal the LIVE rows, in
# order, by path, name, methods, module and function. A SETUP row describes the
# setup utility, which binds its own, and is skipped here. A MOUNT row is a file
# tree main.py puts on the app (the client's assets): never bound here, compared
# by path and name. A LIVE row that is neither kind, a ROUTE with no method, a
# MOUNT with a method or a function, a path and method declared twice, a function
# that is missing or private, a proxied address whose urn function RPC does
# not have, or any difference stops the boot. An address is
# bound from startup and opens at seal like any channel: it refuses until the
# session exists.
#
# The guild registry is kept by a WORKFLOW, never by a direct call: the
# discord_guild_sync definition's one step is urn:system:discord:sync_guilds:1
# (GatewayOperationsModule.sync_guilds, dispatched through RPC under the run
# context). The gateway declares an instance under the kernel context on
# seal, after Discord has connected, and again whenever the client joins or
# leaves a guild (the provider's on_guild_join / on_guild_remove callbacks);
# the workflow worker claims and runs it.
#
#   startup()    construct the providers with their configuration and the
#                bot token (the RPC provider with the dispatch callable, the
#                session getter and the denial writer; the OAuth provider
#                with the OAuth context's getter; the Client provider with
#                the reserved first segments), set the Discord guild
#                callbacks, bind the addresses, and start the workers (the
#                Discord one waits for the seal); no Discord connection
#   on_seal()    mint the anonymous RPC session and the OAuth context;
#                connect Discord (a provider that cannot connect raises and
#                stops the seal), then declare discord_guild_sync under the
#                kernel context. The seal completes only after every
#                on_seal(), so the worker's first pass finds Discord connected.
#   on_unseal()  drop the RPC session and the OAuth context (every inbound
#                request is refused from here on), mark the gateway draining
#                (send() refuses from here on), stop the workers, drain what
#                is queued best-effort through the same pass the worker runs,
#                disconnect
#   shutdown()   teardown
#
# -- Contract ----------------------------------------------------------------
#   dispatch(IoRequest) -> IoResponse    route to the request's channel provider
#   send(channel, text) -> None          [sync] enqueue an outbound text on the
#                                        channel's queue (its system channel);
#                                        raises RuntimeError once draining
#   deliver_next() -> bool               one worker pass: send one queued text
#                                        through the provider; False when the
#                                        queue is empty
#   sync_guilds(context) -> GuildSyncResult
#                                        hand the guilds the client is in to
#                                        the Discord component under the
#                                        caller's context (the workflow run's)
#
# -- Dependencies ------------------------------------------------------------
#   DatabaseOperationsModule (the address rows)
#   EnvironmentVariablesModule (DISCORD_SECRET = the bot token; never logged,
#   never a row. NS_HASH and the hostname = the kernel context and the
#   anonymous account key. OAUTH_ISSUER = the address MCP clients connect to)
#   KernelConfigurationModule (the discord_* configuration rows and
#   gateway_body_max_bytes, the most any inbound request may carry)
#   KernelSecurityOperationsModule (mints the session, the OAuth context and
#   the bearer contexts, writes the gateway's denials)
#   AuthOperationsModule (resolve_bearer, resolve_access_token: the account a
#   bearer or an MCP access token speaks for)
#   RpcOperationsModule (the RPC provider's dispatch)
#   WorkflowOperationsModule (declares discord_guild_sync)
#   DiscordOperationsModule (the guild registry)
#   gateway_execution_providers/*_gateway_provider, *_worker
# ----------------------------------------------------------------------------

CHANNEL_SUFFIX = "_gateway_provider"
DISCORD = "discord"
RPC = "rpc"
OAUTH = "oauth"
MCP = "mcp"
CLIENT = "client"
# The session the RPC channel dispatches under: the anonymous account, by formula.
ANONYMOUS = "anonymous"
SESSION_CHANNEL = "RPC"
MCP_SESSION_CHANNEL = "MCP"
OAUTH_SESSION_CHANNEL = "OAUTH"
WORKER = "discord_gateway_worker"
MCP_WORKER = "mcp_gateway_worker"
SECRET = "DISCORD_SECRET"
# The Discord channel's tunables live in system configuration, not in code. The
# send interval is also the worker's cadence on an empty queue: sends are
# never closer together than it, so polling at it adds no slower path.
SYSTEM_CHANNEL_KEY = "discord_system_channel_id"
BOT_NAME_KEY = "discord_bot_name"
COMMAND_PREFIX_KEY = "discord_command_prefix"
SEND_INTERVAL_KEY = "discord_send_interval_seconds"
RATE_LIMIT_DELAY_KEY = "discord_rate_limit_delay_seconds"
MAX_LENGTH_KEY = "discord_message_max_length"
BODY_LIMIT_KEY = "gateway_body_max_bytes"
# The workflow definition that keeps the Discord guild registry in line with the client.
GUILD_SYNC = "discord_guild_sync"
# The route_kind member the gateway binds, the one main.py puts on the app, and the one route_mode member.
ROUTE_KIND = "ROUTE"
MOUNT_KIND = "MOUNT"
ROUTE_MODE = "LIVE"


class GatewayExecutionModule(BaseModule):
  def __init__(self, app: FastAPI):
    super().__init__(app)
    self._database: DatabaseOperationsModule | None = None
    self._workflow: WorkflowOperationsModule | None = None
    self._providers: dict[str, BaseGatewayProvider] = {}
    self._worker: BaseGatewayWorker | None = None
    self._mcp_worker: BaseGatewayWorker | None = None
    self._addresses: dict[str, RouteRow] = {}
    self._queue: asyncio.Queue | None = None
    self._discord: DiscordOperationsModule | None = None
    self._rpc: RpcOperationsModule | None = None
    self._auth: AuthOperationsModule | None = None
    self._kernel_security: KernelSecurityOperationsModule | None = None
    self._namespace: uuid.UUID | None = None
    self._kernel: SecurityContext | None = None
    self._session: SecurityContext | None = None
    self._oauth_session: SecurityContext | None = None
    self._system_channel_id: int = 0
    self._connected = False
    self._draining = False

  async def startup(self):
    self._database = self.get_module(DatabaseOperationsModule)
    await self._database.await_ready()
    env = self.get_module(EnvironmentVariablesModule)
    await env.await_ready()
    configuration = self.get_module(KernelConfigurationModule)
    await configuration.await_ready()
    self._workflow = self.get_module(WorkflowOperationsModule)
    await self._workflow.await_ready()
    self._discord = self.get_module(DiscordOperationsModule)
    await self._discord.await_ready()
    self._kernel_security = self.get_module(KernelSecurityOperationsModule)
    await self._kernel_security.await_ready()
    self._rpc = self.get_module(RpcOperationsModule)
    await self._rpc.await_ready()
    self._auth = self.get_module(AuthOperationsModule)
    await self._auth.await_ready()
    self._namespace = uuid.UUID(env.get("NS_HASH"))
    self._kernel = kernel_context(self._namespace, env.get_hostname())
    token = env.get(SECRET)
    if not token:
      raise RuntimeError("%s is not set: the Discord gateway has no bot token" % SECRET)
    self._system_channel_id = int(configuration.get(SYSTEM_CHANNEL_KEY))
    body_limit = int(configuration.get(BODY_LIMIT_KEY))
    providers = discover_classes(f"{__package__}.gateway_execution_providers", "_provider")
    workers = discover_classes(f"{__package__}.gateway_execution_providers", "_worker")
    addresses = await self._read_addresses()
    for stem, provider in providers.items():
      if not stem.endswith(CHANNEL_SUFFIX):
        raise ImportError("gateway provider '%s' is not named <channel>%s" % (stem, CHANNEL_SUFFIX))
      channel = stem.removesuffix(CHANNEL_SUFFIX)
      if channel == DISCORD:
        self._providers[channel] = provider(
          token,
          self._system_channel_id,
          configuration.get(BOT_NAME_KEY),
          configuration.get(COMMAND_PREFIX_KEY),
          int(configuration.get(SEND_INTERVAL_KEY)),
          int(configuration.get(RATE_LIMIT_DELAY_KEY)),
          int(configuration.get(MAX_LENGTH_KEY)),
        )
        self._providers[channel].on_guild_join = self._declare_guild_sync
        self._providers[channel].on_guild_remove = self._declare_guild_sync
      elif channel == RPC:
        self._providers[channel] = provider(self._rpc.dispatch, self._session_context, self._resolve_credential, self._refuse, body_limit)
      elif channel == OAUTH:
        self._providers[channel] = provider(self._rpc.dispatch, self._oauth_session_context, self._refuse, body_limit, self._address)
      elif channel == MCP:
        self._providers[channel] = provider(
          self._rpc.dispatch,
          self._session_context,
          self._resolve_access_token,
          self._refuse,
          body_limit,
          env.get("OAUTH_ISSUER"),
          self._address,
        )
      elif channel == CLIENT:
        segments = {row.pub_path.lstrip("/").split("/")[0] for row in addresses if row.pub_module != provider.__name__}
        # '/' has no first segment: it reserves nothing.
        self._providers[channel] = provider(segments - {""})
      else:
        self._providers[channel] = provider()
    self._queue = asyncio.Queue()
    logger.info("Gateway channels: %s", ", ".join(sorted(self._providers)))
    self._bind_addresses(addresses)
    self._worker = workers[WORKER](self, int(configuration.get(SEND_INTERVAL_KEY)))
    await self._worker.start()
    self._mcp_worker = workers[MCP_WORKER](self._providers[MCP].sessions)
    await self._mcp_worker.start()
    self.raise_ready()

  async def _read_addresses(self) -> list[RouteRow]:
    raw = await self._database.query(DBRequest("db:contracts:http:route_read_all:1", {}, self._kernel))
    try:
      rows = [RouteRow.model_validate(row) for row in ([] if raw is None else raw if isinstance(raw, list) else [raw])]
    except ValidationError as e:
      raise RuntimeError("db:contracts:http:route_read_all:1 returned a row that is not a RouteRow: %s" % e.errors(include_url=False))
    rows = [row for row in rows if row.pub_mode == ROUTE_MODE]
    if not rows:
      raise RuntimeError("db:contracts:http:route_read_all:1 returned no %s rows: the server's addresses cannot be bound" % ROUTE_MODE)
    return rows

  def _bind_addresses(self, rows: list[RouteRow]) -> None:
    owners = {type(provider).__name__: provider for provider in self._providers.values()}
    claimed: set[tuple[str, str]] = set()
    bound = 0
    for row in rows:
      if row.pub_kind == MOUNT_KIND:
        if row.pub_methods or row.pub_function:
          raise RuntimeError("address %s is a %s and declares a method or a function" % (row.pub_name, MOUNT_KIND))
        # Not bound here: it must already be on the app, compared below.
        continue
      if row.pub_kind != ROUTE_KIND:
        raise RuntimeError("address %s is a %s: the gateway binds %s only" % (row.pub_name, row.pub_kind, ROUTE_KIND))
      if not row.pub_methods:
        # A function route with no method would answer every method.
        raise RuntimeError("address %s declares no method" % row.pub_name)
      for method in row.pub_methods:
        if (row.pub_path, method) in claimed:
          raise RuntimeError("address %s declares %s %s, which another address already declares" % (row.pub_name, method, row.pub_path))
        claimed.add((row.pub_path, method))
      provider = owners.get(row.pub_module)
      if provider is None:
        # Not a channel's address: it must already be on the app, compared below.
        continue
      function = row.pub_function
      if not function:
        raise RuntimeError("address %s has no function of %s: its function link is missing or names another module's function" % (row.pub_name, row.pub_module))
      handler = getattr(provider, function, None) if not function.startswith("_") else None
      if not callable(handler):
        raise RuntimeError("address %s names %s.%s, which is not a public function of that provider" % (row.pub_name, row.pub_module, function))
      if (row.pub_urn is not None or provider is self._providers.get(OAUTH)) and not self._rpc.registered(row.pub_urn):
        raise RuntimeError("address %s proxies to %s, which RPC does not have" % (row.pub_name, row.pub_urn))
      self.app.add_api_route(row.pub_path, handler, methods=list(row.pub_methods), name=row.pub_name)
      bound += 1
    routes = list(self.app.routes)
    if len(routes) != len(rows):
      raise RuntimeError("the server answers %d addresses and %d are declared" % (len(routes), len(rows)))
    for route, row in zip(routes, rows):
      if row.pub_kind == MOUNT_KIND:
        answered = (type(route).__name__, getattr(route, "path", None), getattr(route, "name", None))
        if answered != (Mount.__name__, row.pub_path, row.pub_name):
          raise RuntimeError("address %d (%s) is declared as a %s at %s and the server answers %s" % (row.pub_ordinal, row.pub_name, MOUNT_KIND, row.pub_path, answered))
        continue
      if not isinstance(route, APIRoute):
        raise RuntimeError("address %d (%s): the server has a %s at that place, not a function route" % (row.pub_ordinal, row.pub_name, type(route).__name__))
      endpoint = route.endpoint
      owner = getattr(endpoint, "__self__", None)
      module = type(owner).__name__ if owner is not None else snake_to_pascal(str(getattr(endpoint, "__module__", "")).rsplit(".", 1)[-1])
      answered = (route.path, route.name, sorted(route.methods or ()), module, getattr(endpoint, "__name__", None))
      declared = (row.pub_path, row.pub_name, sorted(row.pub_methods), row.pub_module, row.pub_function)
      if answered != declared:
        raise RuntimeError("address %d (%s) is declared as %s and the server answers %s" % (row.pub_ordinal, row.pub_name, declared, answered))
    self._addresses = {row.pub_name: row for row in rows}
    logger.info("addresses - %d declared, %d bound to their providers, every one answered as declared", len(rows), bound)

  async def dispatch(self, io_request: IoRequest) -> IoResponse:
    return await self._channel(io_request.channel).handle(io_request)

  def send(self, channel: str, text: str) -> None:
    # From the start of on_unseal (and after shutdown) the queue has no
    # drainer: refuse instead of enqueueing a message nothing will send.
    if self._draining or self._queue is None:
      raise RuntimeError("gateway is draining")
    self._channel(channel)
    if channel != DISCORD:
      raise NotImplementedError("gateway channel '%s' has no outbound queue" % channel)
    self._queue.put_nowait((self._system_channel_id, text))

  async def deliver_next(self) -> bool:
    # One queued (channel_id, text) through the Discord provider, which paces
    # the sends. A send that raises loses that one message, loudly.
    if self._queue.empty():
      return False
    channel_id, text = self._queue.get_nowait()
    await self._providers[DISCORD].send(channel_id, text)
    return True

  async def sync_guilds(self, context: SecurityContext) -> GuildSyncResult:
    # The discord_guild_sync step: the Discord component's registry follows what the client reports.
    return await self._discord.sync_guilds(context, self._providers[DISCORD].guilds())

  async def _declare_guild_sync(self) -> None:
    await self._workflow.declare(self._kernel, GUILD_SYNC)

  def _session_context(self) -> SecurityContext | None:
    return self._session

  def _oauth_session_context(self) -> SecurityContext | None:
    return self._oauth_session

  async def _resolve_credential(self, credential: str) -> SecurityContext:
    # The account a bearer speaks for, in a context built in memory for this
    # request: nothing is written. Auth raises CredentialRefused for a bearer
    # that does not prove a live session.
    account = await self._auth.resolve_bearer(credential)
    return self._kernel_security.mint(None, account.ref_user_guid, account.ref_user_guid, SESSION_CHANNEL, True, account.ref_organization_guid)

  async def _resolve_access_token(self, credential: str) -> SecurityContext:
    account = await self._auth.resolve_access_token(credential)
    return self._kernel_security.mint(None, account.ref_user_guid, account.ref_user_guid, MCP_SESSION_CHANNEL, True, account.ref_organization_guid)

  def _address(self, name: str) -> RouteRow:
    return self._addresses[name]

  async def _refuse(self, layer: str, reason: str, subject: str, context: SecurityContext | None = None) -> None:
    # The gateway's denial row: under the caller's context when the provider
    # has one, else the session, else the kernel context when no session
    # exists. deny() logs its own write failure; nothing raises.
    context = context or self._session or self._kernel
    try:
      if context is None:
        raise RuntimeError("no context to record the denial under")
      await self._kernel_security.deny(context, layer, reason, subject)
    except Exception as e:
      logger.error("Gateway denial write failed (%s %s): %s", layer, reason, type(e).__name__)

  def _channel(self, channel: str) -> BaseGatewayProvider:
    provider = self._providers.get(channel)
    if provider is None:
      raise KeyError("no gateway channel '%s'" % channel)
    return provider

  async def on_seal(self):
    # The one anonymous session the RPC channel dispatches under: carried in
    # memory, nothing written. A mint that fails raises and stops the seal:
    # no session is supplied instead.
    anonymous = deterministic_guid(self._namespace, "system_accounts_users", ANONYMOUS)
    self._session = self._kernel_security.mint(None, anonymous, anonymous, SESSION_CHANNEL, True, self._kernel.ref_organization_guid)
    logger.info("RPC session context minted")
    # The OAuth channel's own: the same account, on the channel only the gateway names.
    self._oauth_session = self._kernel_security.mint(None, anonymous, anonymous, OAUTH_SESSION_CHANNEL, True, self._kernel.ref_organization_guid)
    logger.info("OAuth session context minted")
    # A provider that cannot connect raises here and stops the seal.
    await self._providers[DISCORD].connect()
    self._connected = True
    # The first in-app declaration: the guild registry follows the client.
    await self._declare_guild_sync()

  async def on_unseal(self):
    self._session = None
    self._oauth_session = None
    self._draining = True
    if self._worker is not None:
      await self._worker.stop()
    if self._mcp_worker is not None:
      await self._mcp_worker.stop()
    discord = self._providers.get(DISCORD)
    if discord is None:
      return
    if self._connected:
      drained = 0
      try:
        while await self.deliver_next():
          drained += 1
      except Exception as e:
        logger.error("Discord drain stopped with %d queued message(s) unsent: %s", self._queue.qsize() + 1, e)
      if drained:
        logger.info("Drained %d queued Discord message(s)", drained)
    self._connected = False
    await discord.disconnect()

  async def shutdown(self):
    self._worker = None
    self._mcp_worker = None
    self._addresses = {}
    self._queue = None
    self._providers.clear()
    self._session = None
    self._oauth_session = None
    self._kernel = None
    self._namespace = None
    self._rpc = None
    self._auth = None
    self._kernel_security = None
    self._discord = None
    self._workflow = None
    self._database = None
