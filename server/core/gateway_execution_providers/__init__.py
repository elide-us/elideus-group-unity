import logging
from abc import abstractmethod

from fastapi import Request
from pydantic import BaseModel

from server.kernel import BaseProvider, BaseWorker
from server.helpers import pascal_to_snake

logger = logging.getLogger(__name__.split('.')[-1])

# ----------------------------------------------------------------------------
# IoRequest, IoResponse, DiscordGuild, RouteRow (future models): Defined here
# as stubs until the Setup package generates Pydantic models from the database.
# ----------------------------------------------------------------------------

class IoRequest(BaseModel):
  channel: str
  operation: str
  model: str
  params: str
  correlation_key: str
  credential: str | None = None

  def __repr_args__(self):
    # The credential never reaches a log line through the record's repr or str.
    return [(name, value) for name, value in super().__repr_args__() if name != "credential"]


class IoResponse(BaseModel):
  ok: bool
  model: str
  result: str | None = None
  error: str | None = None
  detail: str | None = None


# Read before anyone is identified, so it stops at the limit and holds no more
# than that. None is a body over it.
async def read_body(http_request: Request, limit: int) -> bytes | None:
  body = bytearray()
  async for chunk in http_request.stream():
    body += chunk
    if len(body) > limit:
      return None
  return bytes(body)


class DiscordGuild(BaseModel):
  guild_id: int
  name: str
  owner_id: int | None = None
  member_count: int | None = None
  region: str | None = None


class RouteRow(BaseModel):
  pub_ordinal: int
  pub_name: str
  pub_path: str
  pub_kind: str
  pub_module: str
  pub_function: str | None = None
  pub_methods: list[str]
  pub_urn: str | None = None
  pub_fields: list[str] | None = None
  pub_request: str | None = None
  pub_response: str | None = None
  pub_mode: str


# ----------------------------------------------------------------------------
# BaseGatewayProvider
# ----------------------------------------------------------------------------
# Provider contract for one IoGateway CHANNEL: one <channel>_gateway_provider
# per external thing. A provider is constructed with the values it needs,
# never with modules; the executor reads them from configuration and the
# environment and hands them over.
#
#   connect() -> None       open the channel (the executor calls it at seal)
#   disconnect() -> None    close it (at the end of drain)
#   handle(IoRequest) -> IoResponse
#                           perform one operation on the channel. The default
#                           raises: a channel that does not implement it is a
#                           stub, and a dispatch to a stub fails loud.
# ----------------------------------------------------------------------------

class BaseGatewayProvider(BaseProvider):
  @abstractmethod
  async def connect(self):
    pass

  @abstractmethod
  async def disconnect(self):
    pass

  async def handle(self, io_request: IoRequest) -> IoResponse:
    channel = pascal_to_snake(type(self).__name__).removesuffix("_gateway_provider")
    raise NotImplementedError("gateway channel '%s' does not handle operations (stub provider)" % channel)


# ----------------------------------------------------------------------------
# BaseGatewayWorker
# ----------------------------------------------------------------------------
# A channel's outbound queue drainer, owned by the gateway executor. It waits
# for the manager to seal; then it has the executor deliver queued messages
# until the queue is empty, and sleeps on its cadence only when it is.
# ----------------------------------------------------------------------------

class BaseGatewayWorker(BaseWorker):
  @abstractmethod
  async def start(self) -> None:
    pass

  @abstractmethod
  async def stop(self) -> None:
    pass
