from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from app.skilled_people.routes import router
from app.skilled_people.service import ContactError


def install(app: FastAPI):
    @app.exception_handler(ContactError)
    async def contact_error(request: Request, error: ContactError):
        return JSONResponse({"detail": error.message}, status_code=error.status)

    app.include_router(router)
