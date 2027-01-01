# Homepage

Aspecto elegido por Alan el 2027-01-01 (propuesta A).

**Idea.** Una tabla de estado: filas densas, el estado siempre al final de la fila y la fila caída
entera en rojo. Una columna en el móvil y dos (Servicios e Infraestructura) en
pantallas medianas. Desde 1280 px son tres: Servicios ocupa dos e Infraestructura una, con letra e
iconos más grandes desde 1024 px. El contenido no pasa de 1840 px de ancho.

**Paleta.** La del panel de servidores y anime: fondo `#1e2229`, superficie `#262b34`, texto
`#ebe6d6`, texto secundario `#9ba4b1`, bien `#46c98b`, error `#ff7b6e`, foco `#7b9cff`.

**Letra.** IBM Plex Sans Condensed 400 y 600: estrecha, para que quepan nombre, descripción y estado.

**Origen y licencias** (textos en `icons/licencias/`):

- `jellyfin`, `immich`, `vaultwarden` (variante `-light`), `dockge`, `adguard-home`, `grafana`:
  [homarr-labs/dashboard-icons](https://github.com/homarr-labs/dashboard-icons), Apache-2.0. Los
  logotipos siguen siendo marcas de sus dueños.
- `descargas`, `servidores`: [Lucide](https://github.com/lucide-icons/lucide), ISC, con el color
  cambiado.
- IBM Plex Sans Condensed: [IBM/plex](https://github.com/IBM/plex), SIL OFL 1.1.

**Puede romperse al actualizar Homepage.** `custom.css` usa nombres internos (`.service-card`,
`.service-tags`, `.site-monitor-status`, `#information-widgets`, `#layout-groups`...). Lo más frágil:
los textos "Bien" y "Caído" se eligen según las clases de color `emerald` y `rose` que pone Homepage.
Después de actualizar, mira que un servicio caído siga saliendo en rojo.
