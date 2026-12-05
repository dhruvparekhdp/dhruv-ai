"""Sprint S3 — All pages and primary controls API/UI contract tests.

Maps every navigation page/panel in ``app/static/index.html`` to its real
backend API routes and verifies:
1. Static shell assets (``/``, ``/manifest.json``, ``/sw.js``,
   ``/static/app.js``, ``/static/styles.css``) serve 200 with security headers.
2. Every primary page's backing API endpoints return valid JSON (200) when
   authenticated and 401 when unauthenticated.
3. Error/empty/unavailable states (404 on unknown IDs, 422 on invalid input)
   return structured JSON ``detail`` responses instead of 500s.
4. No broken ``/api/...`` endpoint references exist in ``app/static/app.js``.
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

import pytest

STATIC_DIR = Path(__file__).resolve().parent.parent / "app" / "static"
INDEX_HTML = STATIC_DIR / "index.html"
APP_JS = STATIC_DIR / "app.js"

# Every navigation page in app/static/index.html mapped to its primary GET
# endpoints. Pages that are static/manual-only (setup, changelog) have an
# empty GET list and are still checked for presence in index.html.
PAGE_ENDPOINTS: dict[str, list[str]] = {
    "overview": [
        "/api/v1/greeting",
    ],
    "assistant": [
        "/api/v1/mood/history?limit=14",
    ],
    "missions": [
        "/api/v1/missions?limit=5",
    ],
    "tasks": [
        "/api/v1/todos/summary",
        "/api/v1/todos/next",
        "/api/v1/todos?active_only=true",
        "/api/v1/tasks",
    ],
    "memory": [
        "/api/v1/memory",
        "/api/v1/memory/search?q=jarvis",
        "/api/v1/datasets",
        "/api/v1/datasets/search?q=jarvis",
    ],
    "approvals": [
        "/api/v1/approvals",
    ],
    "alerts": [
        "/api/v1/alerts",
        "/api/v1/adapters/health",
    ],
    "fleet": [
        "/api/v1/nodes",
        "/api/v1/devices",
    ],
    "agents": [
        "/api/v1/agents",
        "/api/v1/tools",
    ],
    "providers": [
        "/api/v1/settings/providers",
    ],
    "agency": [
        "/api/agency/brands",
    ],
    "insights": [
        "/api/usage",
        "/api/v1/telemetry/stats",
    ],
    "setup": [],
    "changelog": [],
}

ALL_AUTH_GET_ENDPOINTS: list[tuple[str, str]] = [
    (page, endpoint)
    for page, endpoints in PAGE_ENDPOINTS.items()
    for endpoint in endpoints
]


def _extract_nav_pages() -> list[str]:
    html = INDEX_HTML.read_text(encoding="utf-8")
    return re.findall(r'data-page-target="([^"]+)"', html)


def test_every_nav_page_in_index_html_is_mapped() -> None:
    nav_pages = _extract_nav_pages()
    assert nav_pages, "Expected navigation pages in app/static/index.html"
    assert set(nav_pages) == set(PAGE_ENDPOINTS.keys())


@pytest.mark.parametrize(
    "path",
    [
        "/",
        "/manifest.json",
        "/sw.js",
        "/static/app.js",
        "/static/styles.css",
    ],
)
def test_static_shell_serves_200_with_security_headers(client: Any, path: str) -> None:
    response = client.get(path, headers={"X-Jarvis-Passcode": ""})
    assert response.status_code == 200
    assert response.headers.get("x-content-type-options") == "nosniff"
    assert response.text.strip() != ""


@pytest.mark.parametrize(("page", "endpoint"), ALL_AUTH_GET_ENDPOINTS)
def test_page_endpoint_authenticated_returns_200_json(
    client: Any, page: str, endpoint: str
) -> None:
    response = client.get(endpoint)
    assert response.status_code == 200, f"{page} -> {endpoint} returned {response.status_code}"
    data = response.json()
    assert isinstance(data, (dict, list))


def test_agency_brand_scoped_endpoints_return_200_json(client: Any) -> None:
    brands = client.get("/api/agency/brands").json()
    items = brands["brands"] if isinstance(brands, dict) else brands
    assert items, "Expected seeded agency brands"
    brand_id = items[0]["id"]
    for path in (
        f"/api/agency/clients?brand_id={brand_id}",
        f"/api/agency/content/items?brand_id={brand_id}",
    ):
        resp = client.get(path)
        assert resp.status_code == 200, f"{path} returned {resp.status_code}"
        assert isinstance(resp.json(), (dict, list))


@pytest.mark.parametrize(("page", "endpoint"), ALL_AUTH_GET_ENDPOINTS)
def test_page_endpoint_unauthenticated_returns_401(
    client: Any, page: str, endpoint: str
) -> None:
    response = client.get(endpoint, headers={"X-Jarvis-Passcode": ""})
    assert response.status_code == 401, f"{page} -> {endpoint} should reject unauthenticated"
    body = response.json()
    assert "detail" in body


@pytest.mark.parametrize(
    "path",
    [
        "/api/v1/missions/nonexistent-mission-id",
        "/api/v1/project-workspaces/nonexistent-ws-id/inspect",
        "/api/v1/project-workspaces/nonexistent-ws-id/diff",
        "/api/v1/datasets/nonexistent-batch-id/issues",
    ],
)
def test_unknown_ids_return_404_structured_json(client: Any, path: str) -> None:
    response = client.get(path)
    assert response.status_code == 404
    body = response.json()
    assert isinstance(body, dict)
    assert "detail" in body


def test_unknown_session_returns_empty_structured_json(client: Any) -> None:
    response = client.get("/api/v1/session/nonexistent-session-id")
    assert response.status_code == 200
    body = response.json()
    assert isinstance(body, dict)


@pytest.mark.parametrize(
    ("method", "path", "payload"),
    [
        ("POST", "/api/v1/mood", {"session_id": "s1", "score": 99}),
        ("POST", "/api/v1/command", {}),
        ("POST", "/api/v1/missions", {}),
        ("POST", "/api/v1/tasks", {}),
        ("POST", "/api/v1/todos", {}),
        ("POST", "/api/v1/memory", {}),
        ("POST", "/api/agency/brands", {}),
        ("POST", "/api/agency/clients", {}),
        ("POST", "/api/agency/content/items", {}),
    ],
)
def test_invalid_inputs_return_422_structured_json(
    client: Any, method: str, path: str, payload: dict[str, object]
) -> None:
    response = client.request(method, path, json=payload)
    assert response.status_code == 422
    body = response.json()
    assert isinstance(body, dict)
    assert "detail" in body


def _registered_route_patterns(app: Any) -> list[re.Pattern[str]]:
    patterns: list[re.Pattern[str]] = []
    for route in app.routes:
        path = getattr(route, "path", None)
        if not path or not path.startswith("/api/"):
            continue
        # Convert FastAPI path templates like /api/v1/missions/{mission_id}
        # into regexes that match concrete or placeholder segments.
        regex = "^" + re.sub(r"\{[^/]+\}", r"[^/]+", path) + "$"
        patterns.append(re.compile(regex))
    return patterns


def test_no_broken_api_endpoint_references_in_app_js(client: Any) -> None:
    js = APP_JS.read_text(encoding="utf-8")
    # Match quoted or template-literal /api/... paths in app.js.
    raw_refs = re.findall(r"""["'`](/api/[a-zA-Z0-9_/\-${}().?=&+]+)["'`]""", js)
    assert raw_refs, "Expected /api/ references in app/static/app.js"

    patterns = _registered_route_patterns(client.app)
    missing: list[str] = []

    for ref in sorted(set(raw_refs)):
        # Strip query string and replace JS template interpolations ${...} with a dummy segment.
        path_only = ref.split("?", 1)[0]
        # Handle dynamic suffix like `/api/v1/project-workspaces/${...}${path}`
        if path_only.endswith("${path}"):
            path_only = path_only[: -len("${path}")]
            # Verify the workspace base route exists with a sub-path (e.g. /inspect)
            normalized = re.sub(r"\$\{[^}]+\}", "placeholder", path_only) + "/inspect"
        elif path_only.endswith("/${action}"):
            path_only = path_only[: -len("/${action}")]
            normalized = re.sub(r"\$\{[^}]+\}", "placeholder", path_only) + "/complete"
        else:
            normalized = re.sub(r"\$\{[^}]+\}", "placeholder", path_only)
        # Strip any trailing query interpolation attached without ?
        normalized = normalized.rstrip("/")
        if not any(p.match(normalized) for p in patterns):
            missing.append(f"{ref} -> {normalized}")

    assert not missing, f"Broken /api/ references in app/static/app.js: {missing}"
