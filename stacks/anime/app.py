#!/usr/bin/env python3
"""Gestor de descargas de anime (jkanime.net -> biblioteca de Jellyfin).

- Programador: cada N horas encola una comprobación de cada serie activa.
- Trabajador: procesa la cola de uno en uno (descargar, convertir a formato Jellyfin,
  mover a la biblioteca, avisar a Jellyfin).
- Interfaz web (static/index.html) y API JSON. Solo biblioteca estándar en el servidor web.

Estado en SQLite (DATA/anime.db). Descargas a medias en DATA/staging/<serie>/.
"""
import json
import os
import re
import sqlite3
import threading
import time
import traceback
import urllib.parse
from datetime import datetime, timedelta
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import requests

import descarga as dl

PORT = int(os.environ.get("PORT", "8080"))
BIND = os.environ.get("BIND", "0.0.0.0")
ALLOWED_HOSTS = {h.strip().lower() for h in os.environ.get("ALLOWED_HOSTS", "").split(",") if h.strip()}
BIBLIOTECA = Path(os.environ.get("BIBLIOTECA", "/media/anime"))
DATA = Path(os.environ.get("DATA", "/data"))
STAGING = DATA / "staging"
JELLYFIN_URL = os.environ.get("JELLYFIN_URL", "").rstrip("/")
JELLYFIN_API_KEY = os.environ.get("JELLYFIN_API_KEY", "")
STATIC_DIR = Path(__file__).resolve().parent / "static"

LOG_MAX = 300_000          # bytes de log guardados por trabajo
MAX_CAPS_MANUAL = 100      # capítulos que se pueden encolar de una vez

AJUSTES_DEF = {"intervalo_horas": "4", "max_por_serie": "20", "pausado": "0", "proxima": ""}

DB_LOCK = threading.Lock()
DESPERTAR = threading.Event()          # avisa al trabajador de que hay algo en la cola
CANCELAR = threading.Event()           # cancela el trabajo en curso
ACTUAL = {}                            # trabajo en curso: id, progreso, cap


# ============================================================================ base de datos
def ahora():
    return datetime.now().replace(microsecond=0)


def iso(dt):
    return dt.isoformat(sep=" ") if dt else None


db = None


def abrir_db():
    global db
    DATA.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(DATA / "anime.db", check_same_thread=False, isolation_level=None)
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA journal_mode=WAL")
    db.execute("PRAGMA foreign_keys=ON")
    db.executescript("""
    CREATE TABLE IF NOT EXISTS series(
        id INTEGER PRIMARY KEY,
        slug TEXT NOT NULL UNIQUE,
        carpeta TEXT NOT NULL,
        temporada INTEGER,
        desde INTEGER NOT NULL DEFAULT 1,
        activa INTEGER NOT NULL DEFAULT 1,
        creada TEXT NOT NULL,
        ultima_comprobacion TEXT,
        ultimo_resultado TEXT
    );
    CREATE TABLE IF NOT EXISTS episodios(
        id INTEGER PRIMARY KEY,
        serie_id INTEGER REFERENCES series(id) ON DELETE SET NULL,
        serie TEXT NOT NULL,
        cap INTEGER NOT NULL,
        ruta TEXT NOT NULL,
        bytes INTEGER,
        recodificado INTEGER NOT NULL DEFAULT 0,
        fecha TEXT NOT NULL,
        borrado TEXT
    );
    CREATE TABLE IF NOT EXISTS trabajos(
        id INTEGER PRIMARY KEY,
        tipo TEXT NOT NULL,                 -- comprobar | capitulo
        serie_id INTEGER REFERENCES series(id) ON DELETE SET NULL,
        serie TEXT NOT NULL,
        cap INTEGER,
        origen TEXT NOT NULL,               -- programado | manual
        estado TEXT NOT NULL,               -- pendiente | en curso | ok | al día | error | cancelado
        creado TEXT NOT NULL,
        inicio TEXT,
        fin TEXT,
        mensaje TEXT,
        log TEXT NOT NULL DEFAULT ''
    );
    CREATE INDEX IF NOT EXISTS trabajos_estado ON trabajos(estado);
    CREATE TABLE IF NOT EXISTS ajustes(clave TEXT PRIMARY KEY, valor TEXT NOT NULL);
    """)
    for k, v in AJUSTES_DEF.items():
        db.execute("INSERT OR IGNORE INTO ajustes VALUES (?, ?)", (k, v))
    # Lo que estaba en curso cuando se paró el contenedor
    db.execute("UPDATE trabajos SET estado='error', fin=?, mensaje='interrumpido: el contenedor se reinició' "
               "WHERE estado='en curso'", (iso(ahora()),))


def q(sql, args=()):
    with DB_LOCK:
        return [dict(r) for r in db.execute(sql, args).fetchall()]


def q1(sql, args=()):
    filas = q(sql, args)
    return filas[0] if filas else None


def x(sql, args=()):
    with DB_LOCK:
        return db.execute(sql, args).lastrowid


def ajuste(clave):
    return q1("SELECT valor FROM ajustes WHERE clave=?", (clave,))["valor"]


def poner_ajuste(clave, valor):
    x("UPDATE ajustes SET valor=? WHERE clave=?", (str(valor), clave))


# ============================================================================ series y rutas
def destino_de(serie):
    final = BIBLIOTECA / serie["carpeta"]
    if serie["temporada"] is not None:
        final = final / f"Temporada {serie['temporada']}"
    return final


def staging_de(serie):
    return STAGING / serie["slug"]


def biblioteca_ok():
    """La biblioteca debe existir y no estar vacía: si el disco no está montado, el punto
    de montaje aparece vacío y no queremos escribir en el disco del sistema."""
    try:
        return BIBLIOTECA.is_dir() and any(BIBLIOTECA.iterdir())
    except OSError:
        return False


def siguiente_capitulo(serie):
    hechos = dl.capitulos_en(destino_de(serie)) | dl.capitulos_en(staging_de(serie))
    # Los borrados desde la interfaz también cuentan: si no, se volverían a descargar
    hechos |= {r["cap"] for r in q("SELECT cap FROM episodios WHERE serie_id=?", (serie["id"],))}
    return max(hechos) + 1 if hechos else serie["desde"]


def slug_de(texto):
    """Acepta el nombre ('beyblade-x') o la URL pegada del navegador."""
    texto = (texto or "").strip()
    if texto.startswith(("http://", "https://")):
        partes = [p for p in urllib.parse.urlparse(texto).path.split("/") if p]
        texto = partes[0] if partes else ""
    return texto.lower()


# ============================================================================ cola
def encolar(tipo, serie, origen, cap=None):
    return x("INSERT INTO trabajos(tipo, serie_id, serie, cap, origen, estado, creado) "
             "VALUES (?,?,?,?,?, 'pendiente', ?)",
             (tipo, serie["id"], serie["slug"], cap, origen, iso(ahora())))


def comprobacion_pendiente(serie_id):
    return q1("SELECT id FROM trabajos WHERE serie_id=? AND tipo='comprobar' "
              "AND estado IN ('pendiente','en curso')", (serie_id,)) is not None


def encolar_comprobaciones(origen):
    n = 0
    for s in q("SELECT * FROM series WHERE activa=1 ORDER BY id"):
        if not comprobacion_pendiente(s["id"]):
            encolar("comprobar", s, origen)
            n += 1
    if n:
        DESPERTAR.set()
    return n


def programador():
    while True:
        try:
            if ajuste("pausado") != "1":
                horas = max(1, int(ajuste("intervalo_horas")))
                proxima = ajuste("proxima")
                if not proxima:
                    poner_ajuste("proxima", iso(ahora() + timedelta(minutes=1)))
                elif ahora() >= datetime.fromisoformat(proxima):
                    n = encolar_comprobaciones("programado")
                    print(f"programador: {n} comprobaciones encoladas", flush=True)
                    poner_ajuste("proxima", iso(ahora() + timedelta(hours=horas)))
        except Exception:
            traceback.print_exc()
        time.sleep(20)


class Trabajo:
    """Contexto del trabajo en curso: log en la base de datos y progreso en memoria."""
    def __init__(self, fila):
        self.id = fila["id"]
        self.lineas = []
        self.tam = 0
        self.ultimo_guardado = 0

    def log(self, msg):
        linea = f"{datetime.now():%H:%M:%S} {msg}"
        print(f"[{self.id}] {linea}", flush=True)
        if self.tam < LOG_MAX:
            self.lineas.append(linea)
            self.tam += len(linea) + 1
            if self.tam >= LOG_MAX:
                self.lineas.append("… (log recortado)")
        if time.time() - self.ultimo_guardado > 2:
            self.guardar()

    def guardar(self):
        x("UPDATE trabajos SET log=? WHERE id=?", ("\n".join(self.lineas), self.id))
        self.ultimo_guardado = time.time()

    def progreso(self, p):
        ACTUAL["progreso"] = round(p, 3)


def avisar_jellyfin(t):
    if not (JELLYFIN_URL and JELLYFIN_API_KEY):
        return
    try:
        r = requests.post(f"{JELLYFIN_URL}/Library/Refresh",
                          headers={"X-Emby-Token": JELLYFIN_API_KEY}, timeout=10)
        r.raise_for_status()
        t.log("Jellyfin: biblioteca en actualización")
    except requests.RequestException as e:
        t.log(f"AVISO: no se pudo avisar a Jellyfin: {e}")


def bajar_y_mover(t, session, serie, cap):
    """Descarga un capítulo a staging y lo mueve a la biblioteca. Devuelve el resultado."""
    local = staging_de(serie)
    local.mkdir(parents=True, exist_ok=True)
    ACTUAL.update(cap=cap, progreso=0)
    resultado, recodificado = dl.descargar_capitulo(
        session, serie["slug"], cap, dl.nombre_capitulo(local, cap),
        log=t.log, progreso=t.progreso, cancelado=CANCELAR.is_set)
    if resultado == dl.OK:
        final = dl.nombre_capitulo(destino_de(serie), cap)
        dl.mover_a_biblioteca(dl.nombre_capitulo(local, cap), final, t.log)
        x("INSERT INTO episodios(serie_id, serie, cap, ruta, bytes, recodificado, fecha) VALUES (?,?,?,?,?,?,?)",
          (serie["id"], serie["slug"], cap, str(final), final.stat().st_size, int(recodificado), iso(ahora())))
    return resultado


def ejecutar(t, fila):
    """Devuelve (estado, mensaje)."""
    serie = q1("SELECT * FROM series WHERE id=?", (fila["serie_id"],)) if fila["serie_id"] else None
    if not serie:
        return "error", "la serie ya no existe"
    if not biblioteca_ok():
        return "error", f"la biblioteca {BIBLIOTECA} no está disponible (¿disco sin montar?)"
    session = dl.nueva_sesion()
    final = destino_de(serie)
    t.log(f"serie {serie['slug']} -> {final}")

    # Restos de una ejecución anterior que no se llegaron a mover
    for cap in sorted(dl.capitulos_en(staging_de(serie))):
        dl.mover_a_biblioteca(dl.nombre_capitulo(staging_de(serie), cap), dl.nombre_capitulo(final, cap), t.log)

    if fila["tipo"] == "capitulo":
        cap = fila["cap"]
        if dl.nombre_capitulo(final, cap).exists():
            return "error", f"el Ep {cap} ya está en la biblioteca"
        r = bajar_y_mover(t, session, serie, cap)
        if r == dl.OK:
            avisar_jellyfin(t)
            return "ok", f"Ep {cap} añadido"
        return "error", (f"el Ep {cap} no existe en jkanime (aún)" if r == dl.NO_EXISTE
                         else f"no se pudo descargar el Ep {cap}")

    # Comprobación: del siguiente capítulo en adelante hasta que no haya más
    cap = siguiente_capitulo(serie)
    maximo = max(1, int(ajuste("max_por_serie")))
    t.log(f"empiezo en el capítulo {cap} (máximo {maximo})")
    nuevos = []
    estado, mensaje = None, None
    for _ in range(maximo):
        r = bajar_y_mover(t, session, serie, cap)
        if r == dl.NO_EXISTE:
            break
        if r == dl.FALLO:
            estado, mensaje = "error", f"no se pudo descargar el Ep {cap}"
            break
        nuevos.append(cap)
        cap += 1
    else:
        t.log(f"alcanzado el máximo de {maximo}; sigo en la próxima comprobación")
    if nuevos:
        avisar_jellyfin(t)
    añadidos = (f"añadidos Ep {nuevos[0]}" + (f"–{nuevos[-1]}" if len(nuevos) > 1 else "")) if nuevos else ""
    if estado:
        mensaje = f"{añadidos}; {mensaje}" if añadidos else mensaje
    elif nuevos:
        estado, mensaje = "ok", añadidos
    else:
        estado, mensaje = "al día", f"sin capítulos nuevos (el Ep {cap} aún no está)"
    return estado, mensaje


def trabajador():
    while True:
        fila = q1("SELECT * FROM trabajos WHERE estado='pendiente' ORDER BY id LIMIT 1")
        if not fila:
            DESPERTAR.wait(10)
            DESPERTAR.clear()
            continue
        CANCELAR.clear()
        x("UPDATE trabajos SET estado='en curso', inicio=? WHERE id=?", (iso(ahora()), fila["id"]))
        ACTUAL.clear()
        ACTUAL.update(id=fila["id"], progreso=None, cap=fila["cap"])
        t = Trabajo(fila)
        try:
            estado, mensaje = ejecutar(t, fila)
        except dl.Cancelado:
            t.log("cancelado por el usuario")
            estado, mensaje = "cancelado", "cancelado por el usuario"
        except Exception as e:
            t.log("ERROR inesperado:\n" + traceback.format_exc())
            estado, mensaje = "error", f"error inesperado: {e}"
        t.log(f"fin: {estado} · {mensaje}")
        t.guardar()
        x("UPDATE trabajos SET estado=?, mensaje=?, fin=? WHERE id=?", (estado, mensaje, iso(ahora()), fila["id"]))
        if fila["tipo"] == "comprobar" and fila["serie_id"]:
            x("UPDATE series SET ultima_comprobacion=?, ultimo_resultado=? WHERE id=?",
              (iso(ahora()), f"{estado}: {mensaje}", fila["serie_id"]))
        ACTUAL.clear()


# ============================================================================ API
class ErrorApi(Exception):
    def __init__(self, status, mensaje):
        super().__init__(mensaje)
        self.status = status
        self.mensaje = mensaje


def validar_serie(datos, parcial=False):
    """Valida los campos de una serie. Devuelve solo los que vienen."""
    out = {}
    if "slug" in datos or not parcial:
        slug = slug_de(datos.get("slug"))
        if not dl.SLUG_RE.match(slug):
            raise ErrorApi(400, "Nombre de la serie en jkanime no válido: pega la URL de la serie o "
                                "el nombre tal como aparece en ella (minúsculas, números y guiones)")
        out["slug"] = slug
    if "carpeta" in datos or not parcial:
        carpeta = str(datos.get("carpeta") or "").strip()
        if err := dl.carpeta_valida(carpeta):
            raise ErrorApi(400, f"Carpeta no válida: {err}")
        out["carpeta"] = carpeta
    if "temporada" in datos or not parcial:
        t = datos.get("temporada")
        if t in (None, "", 0, "0"):
            out["temporada"] = None
        else:
            try:
                out["temporada"] = int(t)
            except (TypeError, ValueError):
                raise ErrorApi(400, "La temporada debe ser un número") from None
            if not 1 <= out["temporada"] <= 99:
                raise ErrorApi(400, "La temporada debe estar entre 1 y 99")
    if "desde" in datos or not parcial:
        try:
            out["desde"] = int(datos.get("desde") or 1)
        except (TypeError, ValueError):
            raise ErrorApi(400, "El primer capítulo debe ser un número") from None
        if not 1 <= out["desde"] <= 9999:
            raise ErrorApi(400, "El primer capítulo debe estar entre 1 y 9999")
    if "activa" in datos:
        out["activa"] = 1 if datos["activa"] else 0
    return out


def serie_o_404(sid):
    s = q1("SELECT * FROM series WHERE id=?", (sid,))
    if not s:
        raise ErrorApi(404, "No existe esa serie")
    return s


def estado_general():
    series = []
    for s in q("SELECT * FROM series ORDER BY carpeta COLLATE NOCASE, temporada"):
        s["destino"] = str(destino_de(s))
        s["siguiente"] = siguiente_capitulo(s)
        s["descargados"] = q1("SELECT COUNT(*) n FROM episodios WHERE serie_id=? AND borrado IS NULL",
                              (s["id"],))["n"]
        s["en_cola"] = comprobacion_pendiente(s["id"])
        series.append(s)
    cola = q("SELECT id, tipo, serie, cap, origen, estado, creado, inicio, mensaje FROM trabajos "
             "WHERE estado IN ('pendiente','en curso') ORDER BY id")
    return {
        "series": series,
        "cola": cola,
        "actual": dict(ACTUAL),
        "ajustes": {k: ajuste(k) for k in AJUSTES_DEF},
        "biblioteca": str(BIBLIOTECA),
        "biblioteca_ok": biblioteca_ok(),
        "jellyfin": bool(JELLYFIN_URL and JELLYFIN_API_KEY),
        "errores_24h": q1("SELECT COUNT(*) n FROM trabajos WHERE estado='error' AND fin >= ?",
                          (iso(ahora() - timedelta(days=1)),))["n"],
        "hora": iso(ahora()),
    }


def carpetas_biblioteca():
    try:
        return sorted((p.name for p in BIBLIOTECA.iterdir() if p.is_dir()), key=str.lower)
    except OSError:
        return []


def api_get(ruta, query):
    if ruta == "/api/estado":
        return estado_general()
    if ruta == "/api/carpetas":
        return {"carpetas": carpetas_biblioteca()}
    if ruta == "/api/trabajos":
        filtro = query.get("estado", ["todos"])[0]
        limite = min(int(query.get("limit", ["200"])[0] or 200), 1000)
        cond, args = "", []
        if filtro == "error":
            cond = "WHERE estado='error'"
        elif filtro == "terminados":
            cond = "WHERE estado NOT IN ('pendiente','en curso')"
        return {"trabajos": q(f"SELECT id, tipo, serie, cap, origen, estado, creado, inicio, fin, mensaje "
                              f"FROM trabajos {cond} ORDER BY id DESC LIMIT ?", (*args, limite))}
    m = re.fullmatch(r"/api/trabajos/(\d+)", ruta)
    if m:
        t = q1("SELECT * FROM trabajos WHERE id=?", (int(m.group(1)),))
        if not t:
            raise ErrorApi(404, "No existe ese trabajo")
        return t
    if ruta == "/api/episodios":
        limite = min(int(query.get("limit", ["300"])[0] or 300), 2000)
        eps = q("SELECT e.*, s.carpeta, s.temporada FROM episodios e LEFT JOIN series s ON s.id = e.serie_id "
                "ORDER BY e.id DESC LIMIT ?", (limite,))
        for e in eps:  # ruta relativa a la biblioteca, que es lo que se ve desde Windows/Jellyfin
            ruta = Path(e["ruta"])
            e["relativa"] = str(ruta.relative_to(BIBLIOTECA)) if ruta.is_relative_to(BIBLIOTECA) else e["ruta"]
        return {"episodios": eps}
    raise ErrorApi(404, "No encontrado")


def api_post(ruta, datos):
    if ruta == "/api/series":
        s = validar_serie(datos)
        if q1("SELECT id FROM series WHERE slug=?", (s["slug"],)):
            raise ErrorApi(409, f"La serie {s['slug']} ya está en la lista")
        sid = x("INSERT INTO series(slug, carpeta, temporada, desde, creada) VALUES (?,?,?,?,?)",
                (s["slug"], s["carpeta"], s["temporada"], s["desde"], iso(ahora())))
        if datos.get("comprobar_ya"):
            encolar("comprobar", serie_o_404(sid), "manual")
            DESPERTAR.set()
        return {"id": sid}

    m = re.fullmatch(r"/api/series/(\d+)(?:/(borrar|comprobar|capitulos))?", ruta)
    if m:
        s = serie_o_404(int(m.group(1)))
        accion = m.group(2)
        if accion is None:
            cambios = validar_serie(datos, parcial=True)
            if "slug" in cambios and q1("SELECT id FROM series WHERE slug=? AND id<>?", (cambios["slug"], s["id"])):
                raise ErrorApi(409, "Ya hay otra serie con ese nombre")
            if cambios:
                sets = ", ".join(f"{k}=?" for k in cambios)
                x(f"UPDATE series SET {sets} WHERE id=?", (*cambios.values(), s["id"]))
            return {"ok": True}
        if accion == "borrar":
            if ACTUAL.get("id") and q1("SELECT id FROM trabajos WHERE id=? AND serie_id=?", (ACTUAL["id"], s["id"])):
                raise ErrorApi(409, "Esta serie tiene un trabajo en curso: cancélalo antes de quitarla")
            x("UPDATE trabajos SET estado='cancelado', fin=?, mensaje='serie quitada' "
              "WHERE serie_id=? AND estado='pendiente'", (iso(ahora()), s["id"]))
            x("DELETE FROM series WHERE id=?", (s["id"],))
            return {"ok": True}
        if accion == "comprobar":
            if comprobacion_pendiente(s["id"]):
                raise ErrorApi(409, "Ya hay una comprobación de esta serie en la cola")
            encolar("comprobar", s, "manual")
            DESPERTAR.set()
            return {"ok": True}
        if accion == "capitulos":
            try:
                a, b = int(datos.get("desde")), int(datos.get("hasta") or datos.get("desde"))
            except (TypeError, ValueError):
                raise ErrorApi(400, "Indica los capítulos con números") from None
            if a < 1 or b < a or b - a + 1 > MAX_CAPS_MANUAL:
                raise ErrorApi(400, f"Rango no válido (máximo {MAX_CAPS_MANUAL} capítulos de una vez)")
            final = destino_de(s)
            ya = [c for c in range(a, b + 1) if dl.nombre_capitulo(final, c).exists()]
            en_cola = {r["cap"] for r in q("SELECT cap FROM trabajos WHERE serie_id=? AND tipo='capitulo' "
                                           "AND estado IN ('pendiente','en curso')", (s["id"],))}
            nuevos = [c for c in range(a, b + 1) if c not in ya and c not in en_cola]
            for c in nuevos:
                encolar("capitulo", s, "manual", c)
            DESPERTAR.set()
            return {"encolados": nuevos, "ya_estaban": ya, "ya_en_cola": sorted(en_cola & set(range(a, b + 1)))}

    m = re.fullmatch(r"/api/trabajos/(\d+)/(cancelar|reintentar)", ruta)
    if m:
        t = q1("SELECT * FROM trabajos WHERE id=?", (int(m.group(1)),))
        if not t:
            raise ErrorApi(404, "No existe ese trabajo")
        if m.group(2) == "cancelar":
            if t["estado"] == "pendiente":
                x("UPDATE trabajos SET estado='cancelado', fin=?, mensaje='cancelado por el usuario' WHERE id=?",
                  (iso(ahora()), t["id"]))
            elif t["estado"] == "en curso" and ACTUAL.get("id") == t["id"]:
                CANCELAR.set()
            else:
                raise ErrorApi(409, "Ese trabajo ya ha terminado")
            return {"ok": True}
        s = q1("SELECT * FROM series WHERE id=?", (t["serie_id"],)) if t["serie_id"] else None
        if not s:
            raise ErrorApi(409, "La serie de ese trabajo ya no existe")
        if t["tipo"] == "comprobar" and comprobacion_pendiente(s["id"]):
            raise ErrorApi(409, "Ya hay una comprobación de esta serie en la cola")
        nuevo = encolar(t["tipo"], s, "manual", t["cap"])
        DESPERTAR.set()
        return {"id": nuevo}

    if ruta == "/api/trabajos/limpiar":
        x("DELETE FROM trabajos WHERE estado IN ('ok','al día','cancelado')")
        if datos.get("errores"):
            x("DELETE FROM trabajos WHERE estado='error'")
        return {"ok": True}

    if ruta == "/api/comprobar-todo":
        return {"encolados": encolar_comprobaciones("manual")}

    m = re.fullmatch(r"/api/episodios/(\d+)/borrar", ruta)
    if m:
        e = q1("SELECT * FROM episodios WHERE id=?", (int(m.group(1)),))
        if not e:
            raise ErrorApi(404, "No existe ese episodio")
        if e["borrado"]:
            raise ErrorApi(409, "Ese episodio ya estaba borrado")
        ruta_ep = Path(e["ruta"])
        # Solo se borran archivos que creó este programa y que están dentro de la biblioteca
        if ruta_ep.resolve().parent.is_relative_to(BIBLIOTECA.resolve()) and dl.EP_RE.fullmatch(ruta_ep.name):
            ruta_ep.unlink(missing_ok=True)
        else:
            raise ErrorApi(400, "La ruta del episodio no está dentro de la biblioteca")
        x("UPDATE episodios SET borrado=? WHERE id=?", (iso(ahora()), e["id"]))
        return {"ok": True}

    if ruta == "/api/ajustes":
        if "intervalo_horas" in datos:
            try:
                h = int(datos["intervalo_horas"])
            except (TypeError, ValueError):
                raise ErrorApi(400, "El intervalo debe ser un número de horas") from None
            if not 1 <= h <= 168:
                raise ErrorApi(400, "El intervalo debe estar entre 1 y 168 horas")
            poner_ajuste("intervalo_horas", h)
            poner_ajuste("proxima", iso(ahora() + timedelta(hours=h)))
        if "max_por_serie" in datos:
            try:
                n = int(datos["max_por_serie"])
            except (TypeError, ValueError):
                raise ErrorApi(400, "El máximo debe ser un número") from None
            if not 1 <= n <= 200:
                raise ErrorApi(400, "El máximo debe estar entre 1 y 200")
            poner_ajuste("max_por_serie", n)
        if "pausado" in datos:
            poner_ajuste("pausado", "1" if datos["pausado"] else "0")
            if not datos["pausado"]:
                poner_ajuste("proxima", iso(ahora() + timedelta(minutes=1)))
        return {"ok": True}

    raise ErrorApi(404, "No encontrado")


# ============================================================================ HTTP
class Handler(BaseHTTPRequestHandler):
    server_version = "Anime/1.0"

    def log_message(self, fmt, *args):
        if "/api/estado" not in (args[0] if args else ""):
            print("%s %s" % (self.address_string(), fmt % args), flush=True)

    def _headers(self, status, ctype, length):
        self.send_response(status)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(length))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("X-Frame-Options", "DENY")
        self.send_header("Referrer-Policy", "no-referrer")
        # font-src data: la letra va incrustada en el HTML; sigue sin poder pedirse nada a internet
        self.send_header("Content-Security-Policy",
                         "default-src 'none'; script-src 'self' 'unsafe-inline'; style-src 'self' 'unsafe-inline'; "
                         "connect-src 'self'; img-src 'self' data:; font-src data:; base-uri 'none'; form-action 'none'")
        self.end_headers()

    def _json(self, status, payload):
        body = json.dumps(payload, ensure_ascii=False).encode()
        self._headers(status, "application/json; charset=utf-8", len(body))
        self.wfile.write(body)

    def _host_ok(self):
        return not ALLOWED_HOSTS or self.headers.get("Host", "").lower() in ALLOWED_HOSTS

    def _post_ok(self):
        if self.headers.get("X-Panel-Request") != "1":
            return False
        origin = self.headers.get("Origin")
        return origin is None or origin.split("://", 1)[-1].lower() == self.headers.get("Host", "").lower()

    def _api(self, fn):
        try:
            self._json(200, fn())
        except ErrorApi as e:
            self._json(e.status, {"error": e.mensaje})
        except Exception as e:
            traceback.print_exc()
            self._json(500, {"error": f"Error interno: {e}"})

    def do_GET(self):
        url = urllib.parse.urlparse(self.path)
        if url.path == "/healthz":
            return self._json(200, {"ok": True})
        if not self._host_ok():
            return self._json(403, {"error": "Host no permitido"})
        if url.path in ("/", "/index.html"):
            body = (STATIC_DIR / "index.html").read_bytes()
            self._headers(200, "text/html; charset=utf-8", len(body))
            return self.wfile.write(body)
        if url.path.startswith("/api/"):
            return self._api(lambda: api_get(url.path, urllib.parse.parse_qs(url.query)))
        self._json(404, {"error": "No encontrado"})

    def do_POST(self):
        if not self._host_ok():
            return self._json(403, {"error": "Host no permitido"})
        if not self._post_ok():
            return self._json(403, {"error": "Petición no permitida"})
        largo = int(self.headers.get("Content-Length") or 0)
        if largo > 16384:
            return self._json(413, {"error": "Petición demasiado grande"})
        try:
            datos = json.loads(self.rfile.read(largo) or b"{}") if largo else {}
            if not isinstance(datos, dict):
                raise ValueError
        except ValueError:
            return self._json(400, {"error": "JSON no válido"})
        path = urllib.parse.urlparse(self.path).path
        self._api(lambda: api_post(path, datos))


def main():
    abrir_db()
    STAGING.mkdir(parents=True, exist_ok=True)
    threading.Thread(target=programador, daemon=True).start()
    threading.Thread(target=trabajador, daemon=True).start()
    server = ThreadingHTTPServer((BIND, PORT), Handler)
    server.daemon_threads = True
    print(f"Anime escuchando en :{PORT} · biblioteca {BIBLIOTECA} ({'OK' if biblioteca_ok() else 'NO DISPONIBLE'}) "
          f"· Jellyfin {'sí' if JELLYFIN_URL and JELLYFIN_API_KEY else 'no'} · hosts: {sorted(ALLOWED_HOSTS) or 'cualquiera'}",
          flush=True)
    server.serve_forever()


if __name__ == "__main__":
    main()
