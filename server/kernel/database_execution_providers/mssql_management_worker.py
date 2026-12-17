import logging

from server.kernel import SecurityContext
from . import BaseDatabaseManagementWorker

logger = logging.getLogger(__name__.split('.')[-1])


class MssqlManagementWorker(BaseDatabaseManagementWorker):
  async def start(self) -> None:
    pass

  async def stop(self) -> None:
    pass

  async def run(self, context: SecurityContext, script: str) -> int:
    return await self._provider.alter(context, "script", script=script)
