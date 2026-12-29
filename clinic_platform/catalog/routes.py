"""Versioned, anonymous and read-only CAT endpoints."""

from __future__ import annotations

from collections.abc import Callable
import logging
import re

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse
from pydantic import ValidationError

from clinic_platform.catalog.search import Catalog, Query, SearchError
from clinic_platform.identity.routes import _locale
from support.api_common import error_response


router = APIRouter(prefix="/api/v1/directory")

_REF = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*")
_LANGUAGE = {
    "validation_error": (422, "Check the search options and try again.", "راجع اختيارات البحث وحاول تاني."),
    "not_found": (404, "This page is unavailable.", "الصفحة دي مش متاحة."),
    "stale_cursor": (409, "The results changed. Refresh the search.", "نتائج البحث اتغيرت. حدّث البحث."),
    "availability_unavailable": (503, "Date filtering is unavailable. Search without a date.", "فلترة البحث بالتاريخ مش متاحة. ابحث من غير تاريخ."),
    "unavailable": (503, "Search is unavailable. Try again shortly.", "البحث مش متاح دلوقتي. حاول تاني بعد شوية."),
}


def _reference(value: str) -> str:
    if len(value) > 80 or _REF.fullmatch(value) is None:
        raise SearchError("not_found")
    return value


def _query(params: dict[str, str]) -> Query:
    params = {field: value for field, value in params.items() if value != ""}
    try:
        return Query.model_validate(params)
    except ValidationError:
        raise SearchError("validation_error") from None


def _respond(request: Request, run: Callable[[Catalog, str], dict]) -> JSONResponse:
    locale = _locale(request.headers.get("accept-language", ""))
    service = getattr(request.app.state, "provider_catalog", None)
    try:
        if service is None:
            raise SearchError("unavailable")
        response = JSONResponse(run(service, locale))
    except SearchError as exc:
        status, en, ar = _LANGUAGE.get(str(exc), _LANGUAGE["unavailable"])
        response = error_response(request, status, str(exc), ar if locale == "ar-EG" else en)
    response.headers.update({"Cache-Control": "no-store", "Vary": "Accept-Language", "Content-Language": locale})
    return response


@router.get("/doctors")
def doctors(request: Request):
    def run(service: Catalog, locale: str) -> dict:
        args = dict(request.query_params)
        compare = args.pop("compare", "")
        if compare:
            refs = list(dict.fromkeys(compare.split(",")))
            if not 1 <= len(refs) <= 3 or args:
                raise SearchError("validation_error")
            return service.comparison([_reference(ref) for ref in refs])
        return service.list_doctors(_query(args), locale)

    return _respond(request, run)


@router.get("/clinics")
def clinics(request: Request):
    return _respond(request, lambda service, locale: service.list_clinics(_query(dict(request.query_params)), locale))


@router.get("/doctors/{ref}")
def doctor(request: Request, ref: str):
    return _respond(request, lambda service, _locale: service.detail("doctors", _reference(ref)))


@router.get("/clinics/{ref}")
def clinic(request: Request, ref: str):
    return _respond(request, lambda service, _locale: service.detail("clinics", _reference(ref)))


@router.get("/specializations")
def specializations(request: Request):
    return _respond(request, lambda service, _locale: {"items": service.facets("specializations")})


@router.get("/areas")
def areas(request: Request):
    return _respond(request, lambda service, _locale: {"items": service.facets("areas")})


@router.get("/governorates")
def governorates(request: Request):
    return _respond(request, lambda service, _locale: {"items": service.facets("governorates")})


class CatalogAccessFilter(logging.Filter):
    def filter(self, record: logging.LogRecord) -> bool:
        args = record.args
        if isinstance(args, tuple) and len(args) == 5 and isinstance(args[2], str):
            path = args[2].partition("?")[0]
            if path.startswith("/api/v1/directory/"):
                # Neither raw search terms nor guessed detail references belong in access logs.
                record.args = (*args[:2], "/api/v1/directory/{resource}", *args[3:])
        return True


def redact_catalog_access_logs() -> None:
    logger = logging.getLogger("uvicorn.access")
    if not any(isinstance(item, CatalogAccessFilter) for item in logger.filters):
        logger.addFilter(CatalogAccessFilter())
