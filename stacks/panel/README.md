# Panel de servidores de juegos

Muestra los contenedores con la etiqueta `gameserver: "true"`; enciende/apaga/reinicia,
lanza comandos rápidos por RCON y enseña el registro. Solo accesible por Tailscale (100.113.74.28:3005).

## Etiquetas en el compose de cada servidor (servicio `mc`)
    labels:
      gameserver: "true"
      panel.title: "Craftoria 2"
      panel.rcon.host: "craftoria2-ts"      # nombre del contenedor sidecar
      panel.cmd.01-dia: "Día|time set day"
      panel.cmd.02-noche: "Noche|time set night"
      panel.cmd.03-despejar: "Despejar|weather clear"
      panel.cmd.04-lluvia: "Lluvia|weather rain"
      panel.cmd.05-guardar: "Guardar mundo|save-all"
Y en el servicio `tailscale`:
    networks: [default, gamenet]
y al final del fichero:
    networks:
      gamenet:
        external: true

## Despliegue
Stack de Dockge (`stacks/panel`). La primera vez: `docker network create gamenet`.
Tras cambiar el código: en Dockge, *Update*, o `cd /opt/stacks/panel && docker compose up -d --build`.

## Aspecto
Mismo estilo que Homepage (paleta y motivos en `stacks/homepage/README.md`). La letra, IBM Plex Sans Condensed
(OFL), va incrustada en `static/index.html`: por eso la CSP lleva `font-src data:`. No se descarga nada de internet.
