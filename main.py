import logging

from server.core.core_logging_module import install_logging

install_logging()

from fastapi import FastAPI, Request
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from server.lifespan import lifespan

app = FastAPI(lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)
# The built page loads its scripts from here. The catch-all that hands every other address to the client is not built.
app.mount("/react_app/assets", StaticFiles(directory="react_app/assets"), name="react_app_assets")
# app.include_router(web_router.router)


@app.get("/")
async def get_root():
  return FileResponse("react_app/index.html")


@app.exception_handler(Exception)
async def log_exceptions(request: Request, exc: Exception):
  logging.exception("FastAPI: Unhandled Exception")
  return JSONResponse(status_code=500, content={"message": "Internal Server Error"})
