"""Motor de descarga de jkanime.net (sin interfaz).

Viene del script jkanime-down.py. Puntos de seguridad que se mantienen:
  - Nada pasa por un shell: requests, yt-dlp como librería y ffmpeg con lista de argumentos.
  - Las URLs que vienen del HTML se validan (solo http/https con host).
  - Los nombres de carpeta se validan contra lo que NTFS no admite.

Particularidades de la web (dic. 2026):
  - Los reproductores son <iframe class="player_conte"> escritos como cadenas dentro de
    JavaScript, no como etiquetas: se buscan con una expresión regular, no con BeautifulSoup.
  - El reproductor "tengu" lleva la URL del .m3u8 en ?u= (JSON en base64).
  - Cada fragmento HLS viene disfrazado de imagen: [cabecera BMP 1x1][MPEG-TS]. Se limpia.

El resultado siempre queda en el perfil de "direct play" de Jellyfin:
H.264 8 bits yuv420p + AAC-LC estéreo, MP4 con faststart, sin pistas de más.
"""
import base64
import json
import re
import shutil
import subprocess
from pathlib import Path
from urllib.parse import parse_qs, urljoin, urlparse

import requests
import yt_dlp
from bs4 import BeautifulSoup

BASE_URL = "https://jkanime.net"
USER_AGENT = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
              "(KHTML, like Gecko) Chrome/120.0 Safari/537.36")
TIMEOUT = 30
SLUG_RE = re.compile(r"^[a-z0-9][a-z0-9-]{0,120}$")
VIDEO_RE = re.compile(r"""https?:(?:\\?/){2}[^\s"'<>]+?\.(?:m3u8|mp4)[^\s"'<>]*""", re.I)
EP_RE = re.compile(r"ep\s*0*(\d+)\.mp4", re.I)
NTFS_PROHIBIDOS = set('<>:"/\\|?*')
TS_PACKET = 188
PERFILES_H264_OK = {"Constrained Baseline", "Baseline", "Main", "High"}

# Resultados de descargar_capitulo()
OK, NO_EXISTE, FALLO = "ok", "no existe", "fallo"


class Cancelado(Exception):
    """El usuario ha cancelado el trabajo en curso."""


def _nada(*_a, **_k):
    pass


# --------------------------------------------------------------------- validación
def carpeta_valida(nombre):
    """Devuelve un mensaje de error, o None si el nombre de carpeta vale para NTFS."""
    if not nombre or nombre in (".", "..") or nombre != nombre.strip(". "):
        return "no puede estar vacía ni empezar o acabar en punto o espacio"
    if set(nombre) & NTFS_PROHIBIDOS or any(ord(c) < 32 for c in nombre):
        return 'no puede contener / \\ : * ? " < > |'
    if len(nombre) > 150:
        return "demasiado larga"
    return None


def url_segura(url):
    try:
        u = urlparse(url)
    except ValueError:
        return None
    return url if u.scheme in ("http", "https") and u.netloc else None


# --------------------------------------------------------------------- rutas y numeración
def nombre_capitulo(carpeta, cap):
    return Path(carpeta) / f"Ep {cap}.mp4"


def capitulos_en(carpeta):
    carpeta = Path(carpeta)
    if not carpeta.is_dir():
        return set()
    return {int(m.group(1)) for f in carpeta.iterdir() if (m := EP_RE.fullmatch(f.name))}


def mover_a_biblioteca(origen, destino, log=_nada):
    """Copia a destino.part, renombra y borra el original: Jellyfin nunca ve un archivo
    a medio copiar (la biblioteca está en otro disco, no basta con rename)."""
    origen, destino = Path(origen), Path(destino)
    if destino.exists():
        raise OSError(f"ya existe {destino}, no lo sobrescribo")
    destino.parent.mkdir(parents=True, exist_ok=True)
    parcial = destino.with_name(destino.name + ".part")
    try:
        shutil.copyfile(origen, parcial)
        parcial.rename(destino)
    finally:
        parcial.unlink(missing_ok=True)
    origen.unlink()
    log(f"movido a {destino}")


# --------------------------------------------------------------------- web
def nueva_sesion():
    s = requests.Session()
    s.headers["User-Agent"] = USER_AGENT
    return s


def get_html(session, url):
    r = session.get(url, timeout=TIMEOUT)
    r.raise_for_status()
    return r.text


def iframes_del_capitulo(html, base):
    urls = []
    for m in re.finditer(r"""<iframe\b[^>]*?\bsrc=(["'])(.+?)\1""", html, re.I):
        src = m.group(2)
        if "'+" in src or "+'" in src:  # plantilla de JavaScript sin rellenar
            continue
        if "player_conte" not in m.group(0) and "/jkplayer/" not in src:
            continue
        url = url_segura(urljoin(base, src))
        if url and url not in urls:
            urls.append(url)
    return urls


def enlace_desde_parametro(iframe_url):
    for valor in parse_qs(urlparse(iframe_url).query).get("u", []):
        try:
            datos = json.loads(base64.b64decode(valor + "=" * (-len(valor) % 4)))
        except (ValueError, TypeError):
            continue
        if isinstance(datos, dict) and isinstance(datos.get("url"), str):
            url = url_segura(datos["url"])
            if url:
                return url
    return None


def enlace_video(html, base):
    soup = BeautifulSoup(html, "html.parser")
    for param in soup.find_all("param", {"name": "flashvars"}):
        m = re.search(r"(?:^|&)file=([^&]+)", param.get("value", ""))
        if m and (url := url_segura(urljoin(base, m.group(1)))):
            return url
    for tag in soup.find_all(["video", "source"], src=True):
        if url := url_segura(urljoin(base, tag["src"])):
            return url
    m = VIDEO_RE.search(html)
    return url_segura(m.group(0).replace("\\/", "/")) if m else None


# --------------------------------------------------------------------- vídeo
def limpiar_ts(origen, destino):
    """Quita la cabecera BMP falsa de cada fragmento y deja solo paquetes MPEG-TS."""
    quitadas = 0
    with open(origen, "rb") as fin, open(destino, "wb") as fout:
        while inicio := fin.read(2):
            if inicio == b"BM":
                tam = int.from_bytes(fin.read(4), "little")
                if not 14 <= tam <= 4096:
                    raise ValueError(f"cabecera BMP rara (tamaño {tam}) en byte {fin.tell() - 6}")
                fin.seek(tam - 6, 1)
                quitadas += 1
            elif inicio[0] == 0x47:
                fout.write(inicio + fin.read(TS_PACKET - 2))
            else:
                raise ValueError(f"byte inesperado {inicio[0]:#04x} en posición {fin.tell() - 2}")
    return quitadas


def _run(cmd):
    """Ejecuta sin shell; si falla, el error incluye lo que dijo el programa."""
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0:
        raise ValueError(f"{cmd[0]} falló: {(r.stderr or r.stdout).strip()[-800:]}")
    return r.stdout


def ffprobe(ruta):
    return json.loads(_run(["ffprobe", "-v", "error", "-show_streams", "-show_format",
                            "-of", "json", str(ruta)]))


def _pista(info, tipo):
    return next((st for st in info.get("streams", []) if st.get("codec_type") == tipo), None)


def convertir_mp4(origen, mp4, log=_nada):
    """Perfil Jellyfin. Si ya es compatible solo cambia el contenedor; si no, recodifica.
    Devuelve True si ha recodificado algo."""
    info = ffprobe(origen)
    v, a = _pista(info, "video"), _pista(info, "audio")
    if not v:
        raise ValueError("el archivo no tiene pista de vídeo")
    copiar_v = (v.get("codec_name") == "h264" and v.get("pix_fmt") in ("yuv420p", "yuvj420p")
                and v.get("profile") in PERFILES_H264_OK)
    copiar_a = (bool(a) and a.get("codec_name") == "aac" and a.get("profile") == "LC"
                and (a.get("channels") or 0) <= 2)
    log(f"origen: vídeo {v.get('codec_name')} {v.get('profile')} {v.get('pix_fmt')}"
        + (f", audio {a.get('codec_name')} {a.get('channels')}ch" if a else ", sin audio"))
    log(f"vídeo: {'copiar' if copiar_v else 'RECODIFICAR a H.264'}"
        + (f", audio: {'copiar' if copiar_a else 'RECODIFICAR a AAC'}" if a else ""))

    cmd = ["ffmpeg", "-nostdin", "-v", "error", "-y", "-fflags", "+genpts", "-i", str(origen),
           "-map", "0:v:0", "-map", "0:a:0?", "-map_metadata", "-1", "-map_chapters", "-1"]
    cmd += (["-c:v", "copy"] if copiar_v else
            ["-c:v", "libx264", "-preset", "medium", "-crf", "20",
             "-profile:v", "high", "-level:v", "4.1", "-pix_fmt", "yuv420p"])
    if a:
        cmd += ["-c:a", "copy"] if copiar_a else ["-c:a", "aac", "-b:a", "192k", "-ac", "2"]
    cmd += ["-avoid_negative_ts", "make_zero", "-movflags", "+faststart", "-f", "mp4", str(mp4)]
    _run(cmd)
    comprobar_mp4(mp4, log)
    return not (copiar_v and (copiar_a or not a))


def comprobar_mp4(mp4, log=_nada):
    info = ffprobe(mp4)
    v, a = _pista(info, "video"), _pista(info, "audio")
    duracion = float(info.get("format", {}).get("duration") or 0)
    problemas = []
    if not v or v.get("codec_name") != "h264" or v.get("pix_fmt") not in ("yuv420p", "yuvj420p"):
        problemas.append("el vídeo no es H.264 8 bits")
    if a and a.get("codec_name") != "aac":
        problemas.append("el audio no es AAC")
    if len(info.get("streams", [])) > 2:
        problemas.append("tiene pistas de más")
    if duracion < 60:
        problemas.append(f"dura solo {duracion:.0f} s")
    if problemas:
        raise ValueError("resultado no válido: " + "; ".join(problemas))
    log(f"OK para Jellyfin: {v['width']}x{v['height']} {v.get('profile')}, "
        f"{int(duracion // 60)} min {int(duracion % 60)} s")
    return duracion


def preparar(origen, destino, log=_nada):
    """Limpia (si trae cabeceras BMP) y convierte a destino. Devuelve si recodificó."""
    destino = Path(destino)
    ts = destino.with_name(destino.name + ".ts")
    parcial = destino.with_name(destino.name + ".part")
    try:
        with open(origen, "rb") as f:
            tiene_bmp = f.read(2) == b"BM"
        if tiene_bmp:
            log(f"quitadas {limpiar_ts(origen, ts)} cabeceras falsas")
        recodificado = convertir_mp4(ts if tiene_bmp else origen, parcial, log)
        parcial.rename(destino)
        return recodificado
    finally:
        ts.unlink(missing_ok=True)
        parcial.unlink(missing_ok=True)


class _LogYtdlp:
    """Pasa los mensajes de yt-dlp al log del trabajo (sin la barra de progreso)."""
    def __init__(self, log):
        self.log = log

    def debug(self, msg):
        if not msg.startswith("[debug]") and not msg.startswith("[download]"):
            self.log(msg)

    def info(self, msg):
        self.debug(msg)

    def warning(self, msg):
        # jkanime no marca el final de la lista (#EXT-X-ENDLIST) y yt-dlp la cree "en directo";
        # la descarga es completa igualmente: no ensuciar el log con eso en cada capítulo
        if "Live HLS streams are not supported" not in msg:
            self.log(f"AVISO: {msg}")

    def error(self, msg):
        self.log(f"ERROR: {msg}")


def _descargar_hls(url, crudo, referer, log, progreso, cancelado):
    def hook(d):
        if cancelado():
            raise Cancelado()
        if d.get("status") == "downloading":
            frag, total = d.get("fragment_index"), d.get("fragment_count")
            if frag and total:
                progreso(frag / total)
    opciones = {
        "outtmpl": str(crudo),
        "fixup": "never",
        "http_headers": {"User-Agent": USER_AGENT, "Referer": referer},
        "logger": _LogYtdlp(log),
        "noprogress": True,
        "progress_hooks": [hook],
        "retries": 5,
        "fragment_retries": 3,
        "skip_unavailable_fragments": False,
        "cachedir": False,
    }
    with yt_dlp.YoutubeDL(opciones) as ydl:
        if ydl.download([url]) != 0:
            raise ValueError("yt-dlp no pudo descargar el vídeo")


def _descargar_directo(session, url, crudo, referer, progreso, cancelado):
    with session.get(url, stream=True, timeout=TIMEOUT, headers={"Referer": referer}) as r:
        r.raise_for_status()
        tipo = r.headers.get("Content-Type", "")
        if not (tipo.startswith("video/") or tipo == "application/octet-stream"):
            raise ValueError(f"el servidor no devuelve un vídeo (Content-Type: {tipo!r})")
        total = int(r.headers.get("Content-Length", 0))
        bajado = 0
        with open(crudo, "wb") as f:
            for trozo in r.iter_content(chunk_size=1024 * 1024):
                if cancelado():
                    raise Cancelado()
                f.write(trozo)
                bajado += len(trozo)
                if total:
                    progreso(bajado / total)


def descargar_capitulo(session, slug, cap, destino, log=_nada, progreso=_nada, cancelado=lambda: False):
    """Descarga un capítulo y lo deja en destino (formato Jellyfin).
    Devuelve (resultado, recodificado). Lanza Cancelado si el usuario cancela."""
    destino = Path(destino)
    pagina = f"{BASE_URL}/{slug}/{cap}/"
    log(f"Capítulo {cap}: {pagina}")
    try:
        reproductores = iframes_del_capitulo(get_html(session, pagina), pagina)
    except requests.HTTPError as e:
        if e.response is not None and e.response.status_code == 404:
            log("no existe (404)")
            return NO_EXISTE, False
        log(f"ERROR al abrir la página: {e}")
        return FALLO, False
    except requests.RequestException as e:
        log(f"ERROR al abrir la página: {e}")
        return FALLO, False
    if not reproductores:
        log("sin reproductores: aún no publicado, o la web ha cambiado")
        return NO_EXISTE, False

    crudo = destino.with_name(destino.name + ".raw")
    for n, iframe in enumerate(reproductores, 1):
        if cancelado():
            raise Cancelado()
        log(f"reproductor {n}: {iframe}")
        try:
            video = enlace_desde_parametro(iframe) or enlace_video(get_html(session, iframe), iframe)
            if not video:
                log("  sin enlace de vídeo")
                continue
            log(f"  vídeo: {video}")
            if ".m3u8" in urlparse(video).path:
                _descargar_hls(video, crudo, iframe, log, progreso, cancelado)
            else:
                _descargar_directo(session, video, crudo, iframe, progreso, cancelado)
            log("descarga completa, preparando para Jellyfin")
            return OK, preparar(crudo, destino, log)
        except Cancelado:
            raise
        except yt_dlp.utils.DownloadError as e:
            if isinstance(getattr(e, "exc_info", (None, None))[1], Cancelado):
                raise Cancelado() from None
            log(f"  ERROR: {e}")
        except (requests.RequestException, ValueError, OSError) as e:
            log(f"  ERROR: {e}")
        finally:
            crudo.unlink(missing_ok=True)
            for resto in destino.parent.glob(crudo.name + "*"):  # restos de yt-dlp (.part, .ytdl)
                resto.unlink(missing_ok=True)
    return FALLO, False
