"""FastAPI routes for CareDesk Technical GEO & SEO public crawler assets."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Query, Request
from fastapi.responses import HTMLResponse, PlainTextResponse, Response

from clinic_platform.geo_seo.service import (
    public_base_url,
    render_crawler_html,
    render_llms_txt,
    render_robots_txt,
    render_sitemap_xml,
)

router = APIRouter(tags=["geo-seo"])

_PRIVACY_HEADERS = {
    "Referrer-Policy": "strict-origin-when-cross-origin",
    "Permissions-Policy": "geolocation=(), camera=(), microphone=()",
}


def _load_public_snapshot(request: Request) -> dict[str, Any] | None:
    catalog = getattr(request.app.state, "provider_catalog", None)
    if catalog is None:
        return None
    source = getattr(catalog, "source", None)
    if callable(source):
        try:
            data = source()
            if isinstance(data, dict):
                return data
        except Exception:
            return None
    return None


@router.get("/robots.txt", include_in_schema=False)
def robots_txt() -> PlainTextResponse:
    body = render_robots_txt(public_base_url())
    return PlainTextResponse(
        body,
        media_type="text/plain; charset=utf-8",
        headers={**_PRIVACY_HEADERS, "X-Robots-Tag": "noindex"},
    )


@router.get("/sitemap.xml", include_in_schema=False)
def sitemap_xml(request: Request) -> Response:
    snapshot = _load_public_snapshot(request)
    body = render_sitemap_xml(public_base_url(), snapshot)
    return Response(
        content=body,
        media_type="application/xml; charset=utf-8",
        headers=_PRIVACY_HEADERS,
    )


@router.get("/llms.txt", include_in_schema=False)
def llms_txt(request: Request) -> PlainTextResponse:
    snapshot = _load_public_snapshot(request)
    body = render_llms_txt(public_base_url(), snapshot)
    return PlainTextResponse(
        body,
        media_type="text/markdown; charset=utf-8",
        headers=_PRIVACY_HEADERS,
    )


@router.get("/geo/render", include_in_schema=False)
def geo_render(
    request: Request,
    path: str = Query(default="/", max_length=256),
    lang: str = Query(default="ar-EG", max_length=16),
) -> HTMLResponse:
    snapshot = _load_public_snapshot(request)
    status_code, html_body = render_crawler_html(public_base_url(), path, locale=lang, snapshot=snapshot)
    headers = dict(_PRIVACY_HEADERS)
    if status_code != 200:
        headers["X-Robots-Tag"] = "noindex, nofollow"
    return HTMLResponse(content=html_body, status_code=status_code, headers=headers)
