import logging

from fastapi import FastAPI
from starlette.responses import JSONResponse

from app.routes.wallets import router

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s %(message)s",
)

app = FastAPI(title="Wallet Service")
app.include_router(router)


@app.exception_handler(RuntimeError)
async def runtime_error_handler(request, exc):
    return JSONResponse(status_code=500, content={"detail": str(exc)})
