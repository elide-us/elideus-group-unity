import glob, logging, os

from fastapi import FastAPI
from fastapi.responses import FileResponse, HTMLResponse, Response
from contextlib import asynccontextmanager

from server.kernel import DatabaseVersionMismatch
from server.lifecycle_manager import LifecycleManager
from server.setup.setup_module import SetupModule

logger = logging.getLogger(__name__.split('.')[-1])

# The whole site while the database is at another version than the build. It
# says nothing else: the versions are in the log only.
SETUP_REQUIRED = """<!DOCTYPE html>
<html lang="en">
<head><meta charset="utf-8"><title>Setup required</title></head>
<body><p>Setup required. Please run setup.</p></body>
</html>
"""
# The image keeps only the built page, where the build puts a hash in the name.
FAVICONS = ("react_src/src/assets/favicon.ico", "react_app/assets/favicon*.ico")


def _answer_setup_required(app: FastAPI) -> None:
  async def read_favicon() -> Response:
    found = [path for pattern in FAVICONS for path in sorted(glob.glob(pattern))]
    return FileResponse(found[0]) if found else Response(status_code=404)

  app.router.routes.clear()
  app.add_api_route("/favicon.ico", read_favicon, methods=["GET", "HEAD"], name="favicon")
  # A mounted response answers every path and every method.
  app.mount("/", HTMLResponse(SETUP_REQUIRED, status_code=503, headers={"Cache-Control": "no-store"}), name="setup_required")


@asynccontextmanager
async def lifespan(app: FastAPI):
  # Setup mode: no module is loaded and nothing seals, the setup pages run instead.
  if os.getenv("SETUP_ENABLED") == "1":
    setup = SetupModule(app)
    await setup.open()
    yield
    await setup.close()
    return

  lifecycle = LifecycleManager(app)
  try:
    try:
      await lifecycle.startup()
    except DatabaseVersionMismatch as stop:
      # The process stays up and says that setup is needed.
      logger.error("Startup refused, setup required: %s", stop)
      await lifecycle.shutdown()
      _answer_setup_required(app)
    except (RuntimeError, SystemExit) as stop:
      # RuntimeError: the kernel refused to start (e.g. a database version
      # that cannot be read). SystemExit: it finished a startup task and asks to stop.
      # One line, no traceback: Starlette would otherwise print the stack.
      if isinstance(stop, RuntimeError):
        logger.error("Startup refused: %s", stop)
      await lifecycle.shutdown()
      os._exit(stop.code if isinstance(stop, SystemExit) else 1)

    # mcp_module = app.state.mcp_io_service
    # if mcp_module and mcp_module.session_manager:
    #   async with mcp_module.session_manager.run():
    #     yield
    # else:
    #   yield
    yield
  finally:
    await lifecycle.shutdown()
  