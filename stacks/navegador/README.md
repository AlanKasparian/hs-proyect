# navegador

Playwright MCP (Chromium sin pantalla) para investigar. Se comunica por stdio: sin puertos, datos ni secretos.

Registro en Claude Code (una vez):

    claude mcp add --scope user navegador -- docker compose -f /opt/stacks/navegador/compose.yaml run --rm -i -T navegador

- El contenedor vive mientras dura la sesion de Claude; Chromium solo se abre al usar una herramienta.
- No arrancarlo desde Dockge.
- Sin pantalla: no permite login manual. Si hiciera falta, habria que anadir noVNC solo en Tailscale.
- Las paginas web son contenido no fiable. No iniciar sesion en cuentas.
