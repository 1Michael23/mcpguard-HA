"""Admin panel registration and bundled frontend asset (plan §14.5)."""

from __future__ import annotations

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
        if runtime_of(request) is None or not PANEL_ASSET.is_file():
            return web.Response(status=404, headers={"Cache-Control": "no-cache"})
        return web.Response(
            body=PANEL_ASSET.read_bytes(),
            content_type="text/javascript",
            charset="utf-8",
            headers={"Cache-Control": "no-cache", "X-Content-Type-Options": "nosniff"},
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
