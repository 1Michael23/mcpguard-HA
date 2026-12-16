"""Admin panel registration and bundled frontend asset (plan §14.5)."""

from __future__ import annotations

import hashlib
from pathlib import Path

from aiohttp import web

from homeassistant.components import frontend, panel_custom
from homeassistant.components.http import HomeAssistantView
from homeassistant.core import HomeAssistant, callback

from ..const import DOMAIN
from ..http.oauth import runtime_of

PANEL_URL = "mcpguard"
PANEL_TITLE = "MCP Guard"
PANEL_ICON = "mcpguard:logo"
PANEL_ELEMENT = "mcpguard-panel"
PANEL_JS_PATH = f"/api/{DOMAIN}/panel/{PANEL_ELEMENT}.js"
# Registers the "mcpguard:" icon set on every page (sidebar and entity icons), not just the panel.
ICONS_JS_PATH = f"/api/{DOMAIN}/panel/icons.js"
ASSETS = {PANEL_JS_PATH: f"{PANEL_ELEMENT}.js", ICONS_JS_PATH: "icons.js"}


def _etag_matches(header: str | None, etag: str) -> bool:
    return any(part.strip() in (etag, "*") for part in header.split(",")) if header else False


class PanelAssetView(HomeAssistantView):
    """Serve the prebuilt panel module and icon set without requiring an HA auth header.

    The browser's dynamic import does not attach an Authorization header. The
    files are static, contain no data or secrets, and are only served while the
    integration is loaded.
    """

    url = PANEL_JS_PATH
    extra_urls = [ICONS_JS_PATH]  # noqa: RUF012 - read-only routing constant, never mutated
    name = f"api:{DOMAIN}:panel_asset"
    requires_auth = False

    async def get(self, request: web.Request) -> web.Response:
        rt = runtime_of(request)
        name = ASSETS.get(request.path)
        headers = {"Cache-Control": "no-cache"}
        if rt is None or name is None:
            return web.Response(status=404, headers=headers)
        try:
            body = await rt.hass.async_add_executor_job(Path(__file__).with_name(name).read_bytes)
        except OSError:
            return web.Response(status=404, headers=headers)
        etag = f'"{hashlib.sha256(body).hexdigest()[:16]}"'
        headers |= {"ETag": etag, "X-Content-Type-Options": "nosniff"}
        if _etag_matches(request.headers.get("If-None-Match"), etag):
            return web.Response(status=304, headers=headers)
        return web.Response(body=body, content_type="text/javascript", charset="utf-8", headers=headers)


async def async_register_panel(hass: HomeAssistant) -> None:
    # Reloads re-run setup, so remove any stale registration before adding it.
    frontend.async_remove_panel(hass, PANEL_URL, warn_if_unknown=False)
    frontend.add_extra_js_url(hass, ICONS_JS_PATH)  # a set: reloads do not add it twice
    await panel_custom.async_register_panel(
        hass,
        frontend_url_path=PANEL_URL,
        webcomponent_name=PANEL_ELEMENT,
        sidebar_title=PANEL_TITLE,
        sidebar_icon=PANEL_ICON,
        module_url=PANEL_JS_PATH,
        require_admin=True,
    )


@callback
def async_remove_panel(hass: HomeAssistant) -> None:
    frontend.async_remove_panel(hass, PANEL_URL, warn_if_unknown=False)
    frontend.remove_extra_js_url(hass, ICONS_JS_PATH)
