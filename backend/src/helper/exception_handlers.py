from typing import Any

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException

from src.model.api_response import ApiResponse


def error_response(status_code: int, message: str, data: Any = None) -> JSONResponse:
    body = ApiResponse[Any](message=message, status_code=status_code, data=data)
    content = body.model_dump(mode="json", by_alias=True)

    return JSONResponse(content=content, status_code=status_code)


async def handle_http_error(request: Request, error: HTTPException) -> JSONResponse:
    response = error_response(error.status_code, error.detail)
    response.headers.update(error.headers or {})

    return response


async def handle_validation_error(request: Request, error: RequestValidationError) -> JSONResponse:
    problems = [{"field": item["loc"], "problem": item["msg"]} for item in error.errors()]
    return error_response(422, "Some fields are not valid.", problems)


def register_exception_handlers(app: FastAPI) -> None:
    app.exception_handler(HTTPException)(handle_http_error)
    app.exception_handler(RequestValidationError)(handle_validation_error)
