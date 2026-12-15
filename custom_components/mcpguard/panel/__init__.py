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
PANEL_ICON = "mdi:shield-key"
PANEL_ELEMENT = "mcpguard-panel"
PANEL_JS_PATH = f"/api/{DOMAIN}/panel/{PANEL_ELEMENT}.js"
PANEL_ASSET = Path(__file__).with_name(f"{PANEL_ELEMENT}.js")


def _read_asset() -> bytes:
    return PANEL_ASSET.read_bytes()


def _etag_matches(header: str | None, etag: str) -> bool:
    if not header:
        return False
    return any(part.strip() in (etag, "*") for part in header.split(","))


class PanelAssetView(HomeAssistantView):
    """Serve the prebuilt panel module without requiring an HA auth header.

    The browser's dynamic import does not attach an Authorization header. The
    bundle is static, contains no data or secrets, and is only registered while
    the integration is loaded.
    """

    url = PANEL_JS_PATH
    name = f"api:{DOMAIN}:panel_asset"
    requires_auth = False

    async def get(self, request: web.Request) -> web.Response:
        rt = runtime_of(request)
        if rt is None:
            return web.Response(status=404, headers={"Cache-Control": "no-cache"})
        try:
            body = await rt.hass.async_add_executor_job(_read_asset)
        except OSError:
            return web.Response(status=404, headers={"Cache-Control": "no-cache"})
        etag = f'"{hashlib.sha256(body).hexdigest()[:16]}"'
        headers = {"Cache-Control": "no-cache", "ETag": etag, "X-Content-Type-Options": "nosniff"}
        if _etag_matches(request.headers.get("If-None-Match"), etag):
            return web.Response(status=304, headers=headers)
        return web.Response(
            body=body,
            content_type="text/javascript",
            charset="utf-8",
            headers=headers,
        )


async def async_register_panel(hass: HomeAssistant) -> None:
    # Reloads re-run setup, so remove any stale registration before adding it.
    frontend.async_remove_panel(hass, PANEL_URL, warn_if_unknown=False)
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
