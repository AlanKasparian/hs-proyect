# Anime: descargas de jkanime.net a la biblioteca de Jellyfin

Interfaz web en **http://100.113.74.28:3006** (solo por Tailscale).

Cada N horas (4 por defecto) comprueba las series activas. Si hay capítulos nuevos, los
descarga, los deja en formato compatible con Jellyfin y los mueve a
`/mnt/media/Anime/<Carpeta>[/Temporada N]/Ep N.mp4`.

## Uso

- **Series**: añadir (se puede pegar la URL de jkanime), activar o pausar, editar, quitar
  (quitar no borra los episodios ya descargados), *Comprobar* ahora y *Capítulos…* para
  encolar capítulos concretos (por ejemplo, uno que falte).
- **Actividad**: la cola, el trabajo en curso (con log en directo y *Cancelar*) y el historial.
- **Añadidos**: lo que ha entrado en la biblioteca. *Borrar archivo* lo elimina del disco y
  **no** se vuelve a descargar solo (para eso, *Capítulos…*).
- **Errores**: los trabajos fallidos, con su log y *Reintentar*.
- **Ajustes**: cada cuántas horas comprobar y cuántos capítulos como máximo por serie y vez.

### Cómo se decide el siguiente capítulo

El mayor `Ep N` que haya en la carpeta de destino (acepta `Ep 5`, `EP 05`, `Ep05`), en la
de descargas a medias o en el historial (incluidos los borrados), más uno. Si no hay
ninguno, el "primer capítulo" de la serie. Una comprobación descarga seguidos hasta que
uno no existe (404 o sin reproductores) o hasta el máximo por serie.

## Formato de salida (direct play en Jellyfin)

El mismo que usa la mayoría de la biblioteca: MP4 con `faststart`, H.264 8 bits `yuv420p`
(Main/High) y AAC-LC estéreo, solo con esas dos pistas. Si lo descargado ya es compatible,
solo se cambia el contenedor (instantáneo y sin pérdida). Si no, se recodifica la parte que
haga falta (x264 CRF 20, AAC 192k). El resultado se verifica con `ffprobe` antes de moverlo.

## Particularidades de jkanime (dic. 2026)

- Los reproductores son `<iframe class="player_conte">` escritos como **cadenas dentro de
  JavaScript** (`video[0] = '<iframe ...>'`), así que BeautifulSoup no los ve: se buscan con
  una expresión regular.
- El reproductor *tengu* lleva la URL del `.m3u8` en `?u=`, como JSON en base64. El enlace
  caduca a las pocas horas (`e=` es un timestamp), así que se saca de nuevo en cada descarga.
- **Cada fragmento HLS llega disfrazado de imagen**: una cabecera BMP de 1×1 px (58 bytes)
  y detrás el MPEG-TS. `descarga.limpiar_ts()` recorre el archivo saltando cada cabecera.
- Los capítulos antiguos (p. ej. Dragon Ball Super) pueden dar 404 en muchos fragmentos:
  faltan en el CDN. El trabajo falla sin generar un archivo con huecos.
- El vídeo trae una pista `timed_id3` que se descarta.

## Seguridad

- Nada pasa por un shell: `requests`, yt-dlp como librería y ffmpeg con lista de argumentos.
  El script original de internet construía un `wget` con la URL sacada del HTML
  (inyección de comandos).
- Las URLs del HTML se validan (solo http/https). Los nombres de carpeta, contra NTFS.
- Contenedor sin root (uid 1000, el dueño del disco NTFS), `read_only`, `cap_drop: ALL`,
  `no-new-privileges` y el puerto solo en la IP de Tailscale.
- La API comprueba `Host` (DNS rebinding) y exige `X-Panel-Request: 1` y el mismo `Origin`
  en los POST (CSRF).
- Solo se borran archivos `Ep N.mp4` registrados en el historial y dentro de la biblioteca.
- Si el disco no está montado, el contenedor no arranca (`create_host_path: false`). Si
  la biblioteca aparece vacía, no se descarga nada.

## Episodios que tardan en verse desde Windows (Samba)

Samba 4.23 da *directory leases* de SMB3 (`smb3 directory leases = Auto`): Windows guarda
su copia del contenido de una carpeta y no la vuelve a pedir, ni con F5, hasta que Samba le
avisa de un cambio. Samba solo avisa de lo que se escribe a través de Samba, y este
contenedor escribe directamente en el disco. Por eso los episodios nuevos tardan un rato en
aparecer en el Explorador, hasta que Windows suelta el lease. Jellyfin los ve al momento.

Se ha decidido dejarlo así (dic. 2026). Si molesta: `smb3 directory leases = no` en el
`[global]` de `/opt/stacks/samba/smb.conf` y `docker compose restart samba`.

## Despliegue

Stack de Dockge (`stacks/anime`). Tras cambiar el código: en Dockge, *Update*, o

    cd /opt/stacks/anime && docker compose up -d --build

Opcional, aviso a Jellyfin: copia `stacks/config/anime/.env.example` a `stacks/config/anime/.env`,
rellénalo y crea el enlace `ln -s ../config/anime/.env stacks/anime/.env`.

Datos en `/opt/appdata/anime` (`anime.db` y `staging/`, las descargas a medias), fuera del repo.

Actualizar yt-dlp (si jkanime cambia y deja de descargar):

    docker compose build --pull --no-cache && docker compose up -d

## Aspecto
Mismo estilo que Homepage (paleta y motivos en `stacks/homepage/README.md`). La letra, IBM Plex Sans Condensed
(OFL), va incrustada en `static/index.html`: por eso la CSP lleva `font-src data:`. No se descarga nada de internet.
