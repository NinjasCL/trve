#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
gui.py — Interfaz gráfica web para trve.py

Pensada para personas sin conocimientos técnicos: se abre solo en el navegador
y todo funciona con botones grandes. Revisa, limpia y reinicia el teléfono.

Arranque:
    python3 gui.py                 # abre el navegador automáticamente
    python3 gui.py --no-browser    # no abrir navegador (para pruebas)
    python3 gui.py --port 8765     # puerto concreto (por defecto 8765)
"""

import argparse
import contextlib
import io
import json
import shutil
import sys
import threading
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

# Permitir ejecutar desde cualquier directorio
sys.path.insert(0, str(Path(__file__).resolve().parent))
import trve as core  # noqa: E402

# -----------------------------------------------------------------------------
# Trabajos en segundo plano (un trabajo a la vez, salida capturada)
# -----------------------------------------------------------------------------

class Job:
    """Ejecuta una función del núcleo en un hilo, capturando su salida."""

    _lock = threading.Lock()
    _state = {"running": False, "kind": None, "log": "", "done": True, "error": None}

    @classmethod
    def status(cls) -> dict:
        with cls._lock:
            return dict(cls._state)

    @classmethod
    def start(cls, kind: str, fn, resumen=None) -> bool:
        """Inicia un trabajo. Devuelve False si ya hay uno corriendo."""
        with cls._lock:
            if cls._state["running"]:
                return False
            cls._state.update(running=True, kind=kind, log="", done=False, error=None)

        def wrapper():
            buf = io.StringIO()
            try:
                with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(buf):
                    fn()
                if resumen:
                    print(resumen, file=buf)
            except SystemExit as e:  # core.die() durante el trabajo
                msg = f"⛔ {e.code}" if isinstance(e.code, str) else "⛔ Ocurrió un problema."
                print(msg, file=buf)
                with cls._lock:
                    cls._state["error"] = msg
            except Exception as e:  # noqa: BLE001
                print(f"⛔ Error inesperado: {e}", file=buf)
                with cls._lock:
                    cls._state["error"] = f"⛔ Error inesperado: {e}"
            finally:
                with cls._lock:
                    cls._state["running"] = False
                    cls._state["done"] = True
                    cls._state["log"] = buf.getvalue()

        threading.Thread(target=wrapper, daemon=True).start()
        return True


# -----------------------------------------------------------------------------
# Estado del dispositivo (con caché del modelo para no consultar cada vez)
# -----------------------------------------------------------------------------

_model_cache: dict[str, str] = {}


def status_snapshot() -> dict:
    """Estado de conexión para el panel del frente."""
    devices = core.get_devices()
    if not devices:
        return {"connected": False, "state": "none", "message": "Sin teléfono conectado"}

    unauthorized = [s for s, st in devices if st == "unauthorized"]
    authorized = [s for s, st in devices if st == "device"]

    if unauthorized and not authorized:
        return {"connected": True, "state": "unauthorized",
                "message": "Falta aceptar el permiso en el teléfono"}
    if not authorized:
        return {"connected": False, "state": "offline",
                "message": "El teléfono no responde; reconecta el cable"}

    serial = authorized[0]
    if serial not in _model_cache:
        _model_cache[serial] = core.device_info(serial)
    extra = ""
    if len(authorized) > 1:
        extra = f" (hay {len(authorized)} teléfonos conectados: se usa {serial})"
    return {"connected": True, "state": "device", "serial": serial,
            "model": _model_cache[serial] + extra,
            "message": "Teléfono conectado y listo"}


def pick_serial() -> str | None:
    """Serial del único dispositivo autorizado (None si no hay)."""
    for serial, state in core.get_devices():
        if state == "device":
            return serial
    return None


# -----------------------------------------------------------------------------
# Acciones de los botones (usan el núcleo de android_clean.py)
# -----------------------------------------------------------------------------

def do_audit():
    serial = pick_serial()
    if serial is None:
        print("⛔ Primero conecta el teléfono y acepta el permiso de depuración.")
        return
    core.audit_device(serial, show_apps=False)


def do_apps():
    serial = pick_serial()
    if serial is None:
        print("⛔ Primero conecta el teléfono y acepta el permiso de depuración.")
        return
    core.audit_device(serial, show_apps=True)


def do_clean():
    serial = pick_serial()
    if serial is None:
        print("⛔ Primero conecta el teléfono y acepta el permiso de depuración.")
        return
    failures = core.clean_device(serial, reboot=False)
    if failures:
        print("\n⚠ No se pudieron quitar todas las apps problemáticas.")
        print("   Repite el botón LIMPIAR o pide ayuda a alguien con más experiencia.")
    else:
        print("\n✅ ¡Listo! Tu teléfono quedó limpio. Puedes cerrar esta página.")


def do_reboot():
    serial = pick_serial()
    if serial is None:
        print("⛔ Primero conecta el teléfono y acepta el permiso de depuración.")
        return
    print("🔄 Reiniciando el teléfono. Espera un momento y vuelve a conectarlo si es necesario.")
    core.run_adb(["reboot"], serial)


# -----------------------------------------------------------------------------
# Servidor HTTP
# -----------------------------------------------------------------------------

HTML = """<!DOCTYPE html>
<html lang="es">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>🧹 Limpieza de Teléfono Android</title>
<style>
  :root { --ok:#16a34a; --bad:#dc2626; --warn:#d97706; --bg:#f1f5f9; --card:#ffffff; --ink:#0f172a; }
  * { box-sizing: border-box; margin: 0; }
  body { font-family: -apple-system, "Segoe UI", Roboto, sans-serif; background: var(--bg);
         color: var(--ink); min-height: 100vh; padding: 24px 16px 60px; }
  .wrap { max-width: 720px; margin: 0 auto; }
  h1 { font-size: 26px; margin-bottom: 4px; }
  .sub { color: #64748b; font-size: 16px; margin-bottom: 18px; }
  .pill { display: inline-flex; align-items: center; gap: 8px; font-size: 17px; font-weight: 600;
          padding: 10px 16px; border-radius: 999px; margin-bottom: 16px; }
  .pill.ok   { background:#dcfce7; color:#166534; }
  .pill.bad  { background:#fee2e2; color:#991b1b; }
  .pill.warn { background:#fef3c7; color:#92400e; }
  .card { background: var(--card); border-radius: 16px; padding: 20px; margin-bottom: 16px;
          box-shadow: 0 1px 3px rgba(0,0,0,.08); }
  .guide { display: none; }
  .guide.visible { display: block; }
  .guide h2 { font-size: 19px; margin-bottom: 10px; }
  .guide ol { padding-left: 24px; font-size: 17px; line-height: 1.8; }
  .buttons { display: grid; gap: 12px; }
  button { font-size: 21px; font-weight: 700; padding: 18px 20px; border: none; border-radius: 14px;
           cursor: pointer; width: 100%; transition: transform .05s; }
  button:active { transform: scale(.99); }
  button:disabled { opacity: .45; cursor: not-allowed; }
  .primary { background: var(--ok); color: #fff; }
  .audit   { background: #2563eb; color: #fff; }
  .neutral { background: #e2e8f0; color: var(--ink); }
  .danger  { background: #fee2e2; color: #991b1b; }
  .log { white-space: pre-wrap; font-family: ui-monospace, Menlo, monospace; font-size: 15px;
         line-height: 1.55; max-height: 420px; overflow-y: auto; }
  .log h3 { font-family: inherit; font-size: 18px; margin-bottom: 8px; }
  footer { text-align: center; color: #94a3b8; font-size: 13px; margin-top: 24px; }
</style>
</head>
<body>
<div class="wrap">
  <h1>🧹 Limpieza de Teléfono Android</h1>
  <div class="sub">Revisa y quita las aplicaciones dañinas de tu teléfono. Solo presiona botones.</div>

  <div id="pill" class="pill bad">📱 Buscando teléfono…</div>
  <div id="model" class="sub" style="margin-bottom:16px"></div>

  <div id="guideConnect" class="card guide">
    <h2>📲 Conecta tu teléfono (3 pasos)</h2>
    <ol>
      <li>Conecta el teléfono a este computador <b>con el cable USB</b></li>
      <li>Desbloquea el teléfono: aparecerá la pregunta <b>“¿Permitir depuración USB?”</b></li>
      <li>Marca <b>“Permitir siempre desde este equipo”</b> y toca <b>Permitir</b></li>
    </ol>
  </div>

  <div id="guidePermission" class="card guide">
    <h2>🔐 Falta un paso en el teléfono</h2>
    <ol>
      <li>Mira la pantalla de tu teléfono</li>
      <li>Toca <b>Permitir</b> en la pregunta “¿Permitir depuración USB?”</li>
      <li>Si no aparece la pregunta: desconecta y vuelve a conectar el cable</li>
    </ol>
  </div>

  <div class="card buttons">
    <button id="btnAudit" class="audit" disabled>🔍 REVISAR TELÉFONO</button>
    <button id="btnClean" class="primary" disabled>🧹 LIMPIAR MI TELÉFONO</button>
    <button id="btnApps" class="neutral" disabled>📋 VER MIS APLICACIONES</button>
    <button id="btnReboot" class="danger" disabled>🔄 REINICIAR TELÉFONO</button>
  </div>

  <div class="card">
    <h3 id="logTitle" style="font-size:18px;margin-bottom:8px;">Resultado</h3>
    <div id="log" class="log">Cuando presiones un botón, aquí verás lo que pasa, paso a paso.</div>
  </div>

  <footer>Herramienta de limpieza para Android · usa el catálogo malware.json verificable</footer>
</div>

<script>
let jobRunning = false;

async function post(url) {
  try {
    const r = await fetch(url, { method: 'POST' });
    if (r.status === 409) { alert('Espera: hay una tarea en curso.'); return false; }
    if (!r.ok) { alert('No se pudo iniciar la acción.'); return false; }
    return true;
  } catch { alert('Error de conexión con la herramienta.'); return false; }
}

async function pollStatus() {
  try {
    const s = await (await fetch('/api/status')).json();
    const pill = document.getElementById('pill');
    const model = document.getElementById('model');
    const gC = document.getElementById('guideConnect');
    const gP = document.getElementById('guidePermission');
    gC.classList.remove('visible'); gP.classList.remove('visible');
    if (!s.connected && s.state === 'none') {
      pill.className = 'pill bad'; pill.textContent = '📱 Sin teléfono conectado';
      gC.classList.add('visible'); model.textContent = '';
    } else if (s.state === 'unauthorized') {
      pill.className = 'pill warn'; pill.textContent = '⏳ Esperando permiso del teléfono';
      gP.classList.add('visible'); model.textContent = '';
    } else if (s.state === 'offline') {
      pill.className = 'pill warn'; pill.textContent = '⚠ ' + s.message;
    } else {
      pill.className = 'pill ok'; pill.textContent = '✅ ' + s.message;
      model.textContent = s.model || '';
    }
    const ready = s.state === 'device' && !jobRunning;
    for (const id of ['btnAudit','btnClean','btnApps','btnReboot'])
      document.getElementById(id).disabled = !ready;
  } catch { /* servidor reiniciándose */ }
}

async function pollJob() {
  try {
    const j = await (await fetch('/api/job')).json();
    const log = document.getElementById('log');
    if (j.log) log.textContent = j.log;
    if (j.running) { log.scrollTop = log.scrollHeight; jobRunning = true; }
    else if (jobRunning) { jobRunning = false; pollStatus(); }
  } catch { /* ignorar */ }
}

document.getElementById('btnAudit').onclick = async () => {
  if (await post('/api/audit')) pollJob();
};
document.getElementById('btnClean').onclick = async () => {
  if (!confirm('Se desinstalarán las aplicaciones dañinas de tu teléfono.\\n\\n¿Continuar?')) return;
  if (await post('/api/clean')) pollJob();
};
document.getElementById('btnApps').onclick = async () => {
  if (await post('/api/apps')) pollJob();
};
document.getElementById('btnReboot').onclick = async () => {
  if (!confirm('El teléfono se reiniciará ahora.\\n\\n¿Continuar?')) return;
  if (await post('/api/reboot')) pollJob();
};

pollStatus();
setInterval(pollStatus, 2000);
setInterval(pollJob, 900);
</script>
</body>
</html>"""


class Handler(BaseHTTPRequestHandler):

    def _send(self, code: int, body: str, ctype: str = "text/plain; charset=utf-8"):
        data = body.encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def _send_json(self, code: int, obj: dict):
        self._send(code, json.dumps(obj, ensure_ascii=False), "application/json; charset=utf-8")

    def log_message(self, *args):  # silenciar log del servidor
        pass

    def do_GET(self):
        if self.path == "/" or self.path == "/index.html":
            self._send(200, HTML, "text/html; charset=utf-8")
        elif self.path == "/api/status":
            self._send_json(200, status_snapshot())
        elif self.path == "/api/job":
            self._send_json(200, Job.status())
        else:
            self._send(404, "no encontrado")

    def do_POST(self):
        length = int(self.headers.get("Content-Length") or 0)
        if length:
            self.rfile.read(length)

        actions = {
            "/api/audit": ("audit", do_audit),
            "/api/clean": ("clean", do_clean),
            "/api/apps": ("apps", do_apps),
            "/api/reboot": ("reboot", do_reboot),
        }
        if self.path not in actions:
            self._send(404, "no encontrado")
            return

        kind, fn = actions[self.path]
        # Validar dispositivo antes de encolar (respuesta inmediata y clara)
        if pick_serial() is None:
            self._send_json(409, {"error": "Sin teléfono conectado o sin permiso concedido."})
            return

        if Job.start(kind, fn):
            self._send_json(200, {"started": True, "kind": kind})
        else:
            self._send_json(409, {"error": "Ya hay una tarea en curso."})


# -----------------------------------------------------------------------------
# Arranque
# -----------------------------------------------------------------------------

def find_port(start: int, tries: int = 12) -> int:
    for port in range(start, start + tries):
        try:
            srv = ThreadingHTTPServer(("127.0.0.1", port), Handler)
            srv.server_close()
            return port
        except OSError:
            continue
    print(f"⛔ No se encontró un puerto libre a partir de {start}.")
    sys.exit(1)


def main():
    parser = argparse.ArgumentParser(description="Interfaz gráfica de android_clean.py")
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--no-browser", action="store_true", help="no abrir el navegador")
    args = parser.parse_args()

    if not shutil.which("adb"):
        print("⛔ Falta instalar ADB (Android Platform Tools).")
        print("   En Mac:  brew install --cask android-platform-tools")
        print("   En Windows/Linux: https://developer.android.com/tools/releases/platform-tools")
        sys.exit(2)

    port = find_port(args.port)
    server = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    url = f"http://127.0.0.1:{port}"

    threading.Thread(target=server.serve_forever, daemon=True).start()
    print("🧹 Limpieza de Teléfono Android — interfaz activa")
    print(f"   Abierta en: {url}")
    print("   Deja esta ventana abierta mientras uses los botones.")
    print("   Para terminar: cierra esta ventana o presiona Ctrl+C.")

    if not args.no_browser:
        threading.Timer(0.4, webbrowser.open, args=(url,)).start()

    try:
        while True:
            threading.Event().wait(3600)
    except KeyboardInterrupt:
        print("\n👋 Interfaz cerrada. Hasta pronto.")
        server.shutdown()


if __name__ == "__main__":
    main()
