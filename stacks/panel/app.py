#!/usr/bin/env python3
"""Panel de servidores de juegos (solo biblioteca estándar).

Lista los contenedores con la etiqueta gameserver=true, los enciende y apaga a
través de un docker-socket-proxy y lanza comandos rápidos por RCON.

Etiquetas que lee del contenedor (se escriben en el compose.yaml del servidor):
  gameserver=true               obligatoria: sin ella el panel no lo ve ni lo toca
  panel.title                   nombre visible
  panel.type                    minecraft (por defecto)
  panel.rcon.host / .port       dónde está el RCON (por defecto, el nombre del contenedor y 25575)
  panel.cmd.<id>                "Etiqueta|comando"; el panel solo ejecuta estos comandos, por id
"""
import http.client
import json
import os
import re
import socket
import struct
import threading
import time
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

DOCKER_HOST = os.environ.get("DOCKER_HOST", "tcp://docker-proxy-games:2375")            # solo lectura
ACTION_HOST = os.environ.get("DOCKER_ACTION_HOST", "tcp://docker-proxy-actions:2375")   # solo start/stop
PORT = int(os.environ.get("PORT", "8080"))
ALLOWED_HOSTS = {h.strip().lower() for h in os.environ.get("ALLOWED_HOSTS", "").split(",") if h.strip()}
STOP_TIMEOUT = int(os.environ.get("STOP_TIMEOUT", "120"))
STATIC_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "static")

NAME_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.-]{0,62}$")
HOST_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.-]{0,100}$")
ANSI_RE = re.compile(r"\x1b\[[0-9;]*[A-Za-z]")
PLAYERS_RE = re.compile(r"(\d+)\s+of a max of\s+(\d+)\s+players online:?\s*(.*)", re.S)

LOCK = threading.Lock()
BUSY = {}          # nombre -> {"action": str, "since": float}
LAST_ERROR = {}    # nombre -> {"message": str, "at": float}
HISTORY = {}       # nombre -> lista de (unix, cpu %, memoria usada) de la última hora
HISTORY_EVERY = int(os.environ.get("HISTORY_EVERY", "15"))
HISTORY_KEEP = 3600 // max(HISTORY_EVERY, 1)
PASSWORDS = {}     # id de contenedor -> (caduca, contraseña)


class DockerError(Exception):
    def __init__(self, status, message):
        super().__init__(message)
        self.status = status
        self.message = message


class RconError(Exception):
    pass


# --------------------------------------------------------------------- Docker
def _docker_target(base):
    url = urllib.parse.urlparse(base.replace("tcp://", "http://", 1))
    return url.hostname, url.port or 2375


def docker(method, path, timeout=15, raw=False):
    # lecturas por el proxy de solo lectura; las escrituras (POST) por el proxy de acciones
    host, port = _docker_target(ACTION_HOST if method == "POST" else DOCKER_HOST)
    conn = http.client.HTTPConnection(host, port, timeout=timeout)
    try:
        conn.request(method, path)
        resp = conn.getresponse()
        body = resp.read()
        if resp.status >= 400:
            raise DockerError(resp.status, body.decode("utf-8", "replace")[:300].strip())
        if raw:
            return body
        return json.loads(body) if body else None
    finally:
        conn.close()


def list_servers():
    flt = urllib.parse.quote(json.dumps({"label": ["gameserver=true"]}))
    data = docker("GET", f"/containers/json?all=1&filters={flt}")
    return sorted(data, key=lambda c: c["Names"][0])


def find_server(name):
    if not NAME_RE.match(name):
        return None
    for c in list_servers():
        if c["Names"][0].lstrip("/") == name:
            return c
    return None


def commands_of(labels):
    cmds = []
    for key in sorted(labels):
        if key.startswith("panel.cmd."):
            label, _, command = labels[key].partition("|")
            if command.strip():
                cmds.append({"id": key[len("panel.cmd."):], "label": label.strip(), "command": command.strip()})
    return cmds


def summary(c):
    labels = c.get("Labels") or {}
    name = c["Names"][0].lstrip("/")
    return {
        "name": name,
        "title": labels.get("panel.title") or name,
        "type": labels.get("panel.type", "minecraft"),
        "state": c["State"],
        "status": c["Status"],
        "busy": (BUSY.get(name) or {}).get("action"),
    }


def read_stats(cid):
    s = docker("GET", f"/containers/{cid}/stats?stream=false", timeout=12)
    cpu, pre = s["cpu_stats"], s["precpu_stats"]
    cpu_delta = cpu["cpu_usage"]["total_usage"] - pre["cpu_usage"]["total_usage"]
    sys_delta = cpu.get("system_cpu_usage", 0) - pre.get("system_cpu_usage", 0)
    ncpu = cpu.get("online_cpus") or len(cpu["cpu_usage"].get("percpu_usage") or []) or 1
    pct = (cpu_delta / sys_delta) * 100 if sys_delta > 0 and cpu_delta >= 0 else 0.0
    mem = s.get("memory_stats", {})
    stats = mem.get("stats", {})
    used = mem.get("usage", 0) - stats.get("inactive_file", stats.get("total_inactive_file", 0))
    return {"cpu": round(pct, 1), "mem_used": max(used, 0), "mem_limit": mem.get("limit", 0), "cpus": ncpu}


def demux(raw):
    """Separa el flujo de logs de Docker (cabeceras de 8 bytes) en líneas de texto."""
    if len(raw) >= 8 and raw[0] in (0, 1, 2) and raw[1:4] == b"\x00\x00\x00":
        text, i = b"", 0
        while i + 8 <= len(raw):
            size = struct.unpack(">I", raw[i + 4:i + 8])[0]
            text += raw[i + 8:i + 8 + size]
            i += 8 + size
    else:
        text = raw
    lines = []
    for line in text.decode("utf-8", "replace").splitlines():
        line = ANSI_RE.sub("", line)
        lines.append(line[:2000])
    return lines


def read_logs(cid, tail, since):
    q = "stdout=1&stderr=1&timestamps=1"
    q += f"&since={int(since)}" if since else f"&tail={max(1, min(int(tail), 1000))}"
    return demux(docker("GET", f"/containers/{cid}/logs?{q}", timeout=12, raw=True))


# ----------------------------------------------------------------------- RCON
def _recv_exact(sock, n):
    buf = b""
    while len(buf) < n:
        chunk = sock.recv(n - len(buf))
        if not chunk:
            raise RconError("conexión RCON cerrada")
        buf += chunk
    return buf


def rcon(host, port, password, command, timeout=4):
    try:
        sock = socket.create_connection((host, port), timeout=timeout)
    except OSError as exc:
        raise RconError(f"sin respuesta en {host}:{port} ({exc.__class__.__name__})") from exc
    with sock:
        sock.settimeout(timeout)

        def send(pid, kind, body):
            data = struct.pack("<ii", pid, kind) + body.encode("utf-8") + b"\x00\x00"
            sock.sendall(struct.pack("<i", len(data)) + data)

        def recv():
            (length,) = struct.unpack("<i", _recv_exact(sock, 4))
            data = _recv_exact(sock, length)
            pid, kind = struct.unpack("<ii", data[:8])
            return pid, kind, data[8:-2].decode("utf-8", "replace")

        send(1, 3, password)
        for _ in range(2):
            pid, kind, _body = recv()
            if pid == -1:
                raise RconError("contraseña RCON rechazada")
            if kind == 2:
                break
        send(2, 2, command)
        _pid, _kind, body = recv()
        return body


def rcon_target(c):
    labels = c.get("Labels") or {}
    name = c["Names"][0].lstrip("/")
    host = labels.get("panel.rcon.host", name)
    if not HOST_RE.match(host):
        raise RconError("etiqueta panel.rcon.host no válida")
    try:
        port = int(labels.get("panel.rcon.port", "25575"))
    except ValueError as exc:
        raise RconError("etiqueta panel.rcon.port no válida") from exc
    now = time.time()
    cached = PASSWORDS.get(c["Id"])
    if cached and cached[0] > now:
        return host, port, cached[1]
    info = docker("GET", f"/containers/{c['Id']}/json")
    password = next((e.split("=", 1)[1] for e in info["Config"].get("Env") or [] if e.startswith("RCON_PASSWORD=")), None)
    if not password:
        raise RconError("el contenedor no tiene RCON_PASSWORD")
    PASSWORDS[c["Id"]] = (now + 60, password)
    return host, port, password


def sampler():
    """Guarda cada HISTORY_EVERY s la CPU y la memoria de cada servidor encendido."""
    while True:
        try:
            now = int(time.time())
            for c in list_servers():
                if c["State"] != "running":
                    continue
                st = read_stats(c["Id"])
                name = c["Names"][0].lstrip("/")
                with LOCK:
                    h = HISTORY.setdefault(name, [])
                    h.append((now, st["cpu"], st["mem_used"]))
                    del h[:-HISTORY_KEEP]
        except Exception as exc:  # noqa: BLE001
            print("sampler:", exc, flush=True)
        time.sleep(HISTORY_EVERY)


# -------------------------------------------------------------------- acciones
def run_action(name, cid, action):
    # restart = stop + start: así el proxy de acciones no necesita permitir restart/kill
    steps = {"start": ["start"], "stop": ["stop"], "restart": ["stop", "start"]}[action]
    try:
        for step in steps:
            q = f"?t={STOP_TIMEOUT}" if step == "stop" else ""
            docker("POST", f"/containers/{cid}/{step}{q}", timeout=STOP_TIMEOUT + 30)
        with LOCK:
            LAST_ERROR.pop(name, None)
    except Exception as exc:  # noqa: BLE001 - se muestra en el panel
        with LOCK:
            LAST_ERROR[name] = {"message": f"No se pudo {action}: {getattr(exc, 'message', exc)}", "at": time.time()}
    finally:
        with LOCK:
            BUSY.pop(name, None)


# ------------------------------------------------------------------------ HTTP
class Handler(BaseHTTPRequestHandler):
    server_version = "GamePanel/1.0"

    def log_message(self, fmt, *args):
        print("%s %s" % (self.address_string(), fmt % args), flush=True)

    # --- utilidades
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
        return not ALLOWED_HOSTS or (self.headers.get("Host", "").lower() in ALLOWED_HOSTS)

    def _post_ok(self):
        if self.headers.get("X-Panel-Request") != "1":
            return False
        origin = self.headers.get("Origin")
        return origin is None or origin.split("://", 1)[-1].lower() == self.headers.get("Host", "").lower()

    def _guard(self, handler):
        try:
            handler()
        except DockerError as exc:
            self._json(502, {"error": f"Docker respondió {exc.status}: {exc.message}"})
        except (OSError, http.client.HTTPException):
            self._json(502, {"error": "No se pudo contactar con Docker. Comprueba que docker-proxy-games está en marcha."})
        except RconError as exc:
            self._json(502, {"error": f"RCON: {exc}"})

    # --- GET
    def do_GET(self):
        url = urllib.parse.urlparse(self.path)
        if url.path == "/healthz":
            return self._json(200, {"ok": True})
        if not self._host_ok():
            return self._json(403, {"error": "Host no permitido"})
        if url.path in ("/", "/index.html"):
            with open(os.path.join(STATIC_DIR, "index.html"), "rb") as fh:
                body = fh.read()
            self._headers(200, "text/html; charset=utf-8", len(body))
            self.wfile.write(body)
            return
        if url.path == "/api/servers":
            return self._guard(lambda: self._json(200, {"servers": [summary(c) for c in list_servers()]}))
        m = re.fullmatch(r"/api/servers/([^/]+)(?:/(live|logs|history))?", url.path)
        if m:
            return self._guard(lambda: self._server_get(m.group(1), m.group(2), urllib.parse.parse_qs(url.query)))
        self._json(404, {"error": "No encontrado"})

    def _server_get(self, name, part, query):
        c = find_server(name)
        if not c:
            return self._json(404, {"error": f"No existe el servidor {name} (¿tiene la etiqueta gameserver=true?)"})
        if part == "logs":
            since = query.get("since", [""])[0]
            lines = read_logs(c["Id"], query.get("tail", ["400"])[0], since if since.isdigit() else None)
            return self._json(200, {"lines": lines})
        if part == "live":
            return self._json(200, self._live(c))
        if part == "history":
            with LOCK:
                pts = list(HISTORY.get(name, []))
            return self._json(200, {"every": HISTORY_EVERY, "points": pts})
        info = docker("GET", f"/containers/{c['Id']}/json")
        state = info["State"]
        out = summary(c)
        out.update({
            "running": bool(state.get("Running")),
            "health": (state.get("Health") or {}).get("Status"),
            "started_at": state.get("StartedAt") if state.get("Running") else None,
            "image": info["Config"].get("Image"),
            "memory_limit": info["HostConfig"].get("Memory") or 0,
            "commands": commands_of(c.get("Labels") or {}),
            "last_error": LAST_ERROR.get(name),
        })
        self._json(200, out)

    def _live(self, c):
        if c["State"] != "running":
            return {"running": False}
        out = {"running": True, "stats": read_stats(c["Id"]), "players": None, "players_max": None, "names": [], "rcon_error": None}
        try:
            host, port, password = rcon_target(c)
            m = PLAYERS_RE.search(rcon(host, port, password, "list", timeout=3))
            if m:
                out["players"], out["players_max"] = int(m.group(1)), int(m.group(2))
                out["names"] = [n.strip() for n in m.group(3).split(",") if n.strip()][:50]
        except RconError as exc:
            out["rcon_error"] = str(exc)
        return out

    # --- POST
    def do_POST(self):
        if not self._host_ok():
            return self._json(403, {"error": "Host no permitido"})
        if not self._post_ok():
            return self._json(403, {"error": "Petición no permitida"})
        path = urllib.parse.urlparse(self.path).path
        m = re.fullmatch(r"/api/servers/([^/]+)/(start|stop|restart)", path)
        if m:
            return self._guard(lambda: self._action(m.group(1), m.group(2)))
        m = re.fullmatch(r"/api/servers/([^/]+)/cmd/([A-Za-z0-9_.-]+)", path)
        if m:
            return self._guard(lambda: self._command(m.group(1), m.group(2)))
        self._json(404, {"error": "No encontrado"})

    def _action(self, name, action):
        c = find_server(name)
        if not c:
            return self._json(404, {"error": f"No existe el servidor {name}"})
        running = c["State"] == "running"
        if action == "start" and running:
            return self._json(409, {"error": "El servidor ya está encendido"})
        if action == "stop" and not running:
            return self._json(409, {"error": "El servidor ya está apagado"})
        if action == "restart" and not running:
            return self._json(409, {"error": "Solo se puede reiniciar un servidor encendido"})
        with LOCK:
            if name in BUSY:
                return self._json(409, {"error": "Ya hay una acción en curso"})
            BUSY[name] = {"action": action, "since": time.time()}
            LAST_ERROR.pop(name, None)
        threading.Thread(target=run_action, args=(name, c["Id"], action), daemon=True).start()
        self._json(202, {"accepted": action})

    def _command(self, name, cmd_id):
        c = find_server(name)
        if not c:
            return self._json(404, {"error": f"No existe el servidor {name}"})
        if c["State"] != "running":
            return self._json(409, {"error": "El servidor está apagado"})
        cmd = next((x for x in commands_of(c.get("Labels") or {}) if x["id"] == cmd_id), None)
        if not cmd:
            return self._json(404, {"error": "Comando no definido en las etiquetas del servidor"})
        host, port, password = rcon_target(c)
        output = rcon(host, port, password, cmd["command"])
        self._json(200, {"label": cmd["label"], "output": output or "Hecho"})


def main():
    threading.Thread(target=sampler, daemon=True).start()
    server = ThreadingHTTPServer(("0.0.0.0", PORT), Handler)
    server.daemon_threads = True
    print(f"Panel escuchando en :{PORT} · Docker (lectura) {DOCKER_HOST} · (acciones) {ACTION_HOST} · hosts: {sorted(ALLOWED_HOSTS) or 'cualquiera'}", flush=True)
    server.serve_forever()


if __name__ == "__main__":
    main()
