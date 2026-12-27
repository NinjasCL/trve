#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
gui.py — Interfaz gráfica web para trve.py

Pensada para personas sin conocimientos técnicos: se abre en el navegador y
todo funciona con botones grandes. Revisa, limpia y reinicia el teléfono.

Por defecto inicia la edición Black Metal (TRVE KVLT). Con --lobotomy inicia
una versión amigable/kawaii para momentos de sensibilidad.

Arranque:
    python3 gui.py                 # edición Black Metal (puerto 8666)
    python3 gui.py --lobotomy      # edición amigable / kawai (puerto 8777)
    python3 gui.py --no-browser    # no abrir navegador (para pruebas)
    python3 gui.py --port 9000     # puerto concreto (sobrescribe el predeterminado)
"""

import argparse
import contextlib
import io
import json
import re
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

ANSI_RE = re.compile(r"\x1b\[[0-9;]*m")


def strip_ansi(text: str) -> str:
    return ANSI_RE.sub("", text)


def format_log(text: str, theme: dict) -> str:
    """Limpia ANSI y adapta la salida del nucleo al tema activo."""
    text = strip_ansi(text).replace("\r\n", "\n")
    for src, dst in theme.get("log_replacements", []):
        text = text.replace(src, dst)
    banner = theme.get("log_banner")
    if banner and text.strip():
        text = banner + "\n" + text
    return text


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
                msg = f"{THEME['err_prefix']} {e.code}" if isinstance(e.code, str) else f"{THEME['err_prefix']} Ocurrió un problema."
                print(msg, file=buf)
                with cls._lock:
                    cls._state["error"] = msg
            except Exception as e:  # noqa: BLE001
                print(f"{THEME['err_prefix']} Error inesperado: {e}", file=buf)
                with cls._lock:
                    cls._state["error"] = f"{THEME['err_prefix']} Error inesperado: {e}"
            finally:
                log = format_log(buf.getvalue(), THEME)
                with cls._lock:
                    cls._state["running"] = False
                    cls._state["done"] = True
                    cls._state["log"] = log

        threading.Thread(target=wrapper, daemon=True).start()
        return True


# -----------------------------------------------------------------------------
# Estado del dispositivo (con caché del modelo para no consultar cada vez)
# -----------------------------------------------------------------------------

_model_cache: dict[str, str] = {}


def status_snapshot() -> dict:
    """Estado de conexión y requisitos para el panel del frente."""
    if not shutil.which("adb"):
        return {"connected": False, "state": "no_adb",
                "message": "Falta instalar ADB (Android Platform Tools)"}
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
# Acciones de los botones (usan el núcleo de trve.py)
# -----------------------------------------------------------------------------


def do_audit():
    serial = pick_serial()
    if serial is None:
        print(f"{THEME['err_prefix']} Primero conecta el teléfono y acepta el permiso de depuración.")
        return
    core.audit_device(serial, show_apps=False)


def do_apps():
    serial = pick_serial()
    if serial is None:
        print(f"{THEME['err_prefix']} Primero conecta el teléfono y acepta el permiso de depuración.")
        return
    core.audit_device(serial, show_apps=True)


def do_clean():
    serial = pick_serial()
    if serial is None:
        print(f"{THEME['err_prefix']} Primero conecta el teléfono y acepta el permiso de depuración.")
        return
    failures = core.clean_device(serial, reboot=False)
    if failures:
        print(f"\n{THEME['warn_prefix']} No se pudieron quitar todas las apps problemáticas.")
        print("   Repite el botón LIMPIAR o pide ayuda a alguien con más experiencia.")
    else:
        print(f"\n{THEME['ok_prefix']} ¡Listo! Tu teléfono quedó limpio. Puedes cerrar esta página.")


def do_reboot():
    serial = pick_serial()
    if serial is None:
        print(f"{THEME['err_prefix']} Primero conecta el teléfono y acepta el permiso de depuración.")
        return
    print(f"{THEME['reboot_prefix']} Reiniciando el teléfono. Espera un momento y vuelve a conectarlo si es necesario.")
    core.run_adb(["reboot"], serial)


# -----------------------------------------------------------------------------
# Temas (Black Metal por defecto, Kawaii con --lobotomy)
# -----------------------------------------------------------------------------

THEME_BLACK_METAL = {
    "name": "TRVE ANDROID CLEANER — 📱🔫🐼 Black Metal Edition",
    "err_prefix": "⛧",
    "warn_prefix": "☠",
    "ok_prefix": "†",
    "reboot_prefix": "↻",
    "console_banner": "⛧ TRVE ANDROID CLEANER — 📱🔫🐼 Black Metal Edition",
    "console_missing_adb": "⛧ Falta instalar ADB (Android Platform Tools).",
    "console_port_err": "⛧ No se encontró un puerto libre a partir de {start}.",
    "console_bye": "\n† Interfaz cerrada. Hasta pronto.",
    "log_banner": "  ⛧⛧⛧  R E S U L T A D O   D E L   R I T U A L  ⛧⛧⛧\n  ───────────────────────────────────────────────",
    "log_replacements": [
        ("── AUDITORÍA DEL DISPOSITIVO ", "═══☩══  AUDITORÍA DEL DISPOSITIVO  ══☩═══"),
        ("── VERIFICACIÓN FINAL ",      "═══☩══  VERIFICACIÓN FINAL  ══☩═══"),
        ("✓ DISPOSITIVO LIMPIO: no se encontraron indicadores de compromiso. 🎉", "† DISPOSITIVO PURGADO: no se encontraron indicadores de compromiso. ⛧"),
        ("✓ Ninguna app del catálogo está instalada. Nada que limpiar. 🎉", "† Ninguna abominación hallada. Nada que purgar. ⛧"),
        ("✗ Apps MALICIOSAS del catálogo PRESENTES:", "⛧ ABOMINACIONES DETECTADAS EN EL DISPOSITIVO:"),
        ("✓ Apps del catálogo: ninguna presente", "† Grimorio: ninguna abominación presente"),
        ("✓ Servicios de accesibilidad: ninguno activo", "† Servicios de accesibilidad: silencio absoluto (ninguno)"),
        ("✓ Administradores de dispositivo: ninguno activo", "† Administradores de dispositivo: ninguno (sin cadenas)"),
        ("✓ Listeners de notificación: ", "† Listeners de notificación: "),
        ("⚠ Listeners de notificación NO reconocidos:", "☠ Listeners de notificación NO reconocidos (vigila):"),
        ("⚠ Administradores de dispositivo activos (revisar):", "☠ Administradores de dispositivo activos (revisar):"),
        ("⚠ No se pudo desinstalar", "☠ No se pudo desinstalar"),
        ("✓ Proceso detenido y app desinstalada (usuario 0).", "† Proceso ejecutado. Abominación desterrada (usuario 0)."),
        ("✓ App deshabilitada.", "† Abominación encadenada (deshabilitada)."),
        ("✗ Falló desinstalar y deshabilitar:", "⛧ Falló desinstalar y deshabilitar:"),
        ("✗ Falló deshabilitar:", "⛧ Falló deshabilitar:"),
        ("✗ Siguen instaladas:", "⛧ Siguen instaladas (resisten):"),
        ("✓ Las ", "† Las "),
        ("✓ Reinicio enviado.", "† Reinicio invocado."),
        ("🧹 LIMPIEZA —", "🜏 PURGA RITUAL —"),
        ("app(s) maliciosa(s) por eliminar:", "abominación(es) marcada(s) para purga:"),
        ("  ● ", "  ⛧ "),
        ("  ◌ ", "  ☩ "),
        ("🗂  Catálogo de malware/stalkerware", "⸸  Grimorio de malware/stalkerware"),
        ("✓", "†"),
        ("⚠", "☠"),
        ("✗", "⛧"),
        ("•", "⸸"),
        ("🎉", "⛧"),
    ],
    "html": """<!DOCTYPE html>
<html lang="es">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>TRVE ANDROID CLEANER — 📱🔫🐼 Black Metal Edition</title>
<style>
  :root {
    --bg: #050505; --bg2: #0b0b0b; --card: #0f0f0f; --ink: #d6d0c4; --muted: #7a746a;
    --blood: #8b0000; --bone: #e7e2d8; --line: #2a2422; --ok: #7f9a6a; --warn: #b0893a;
  }
  * { box-sizing: border-box; margin: 0; }
  body {
    font-family: "Times New Roman", "Georgia", "Garamond", serif;
    background: var(--bg); color: var(--ink); min-height: 100vh; padding: 28px 16px 60px;
    background-image:
      radial-gradient(ellipse at top, #1a0a0a 0%, transparent 55%),
      repeating-linear-gradient(180deg, transparent, transparent 2px, rgba(255,255,255,0.008) 2px, rgba(255,255,255,0.008) 4px);
  }
  .wrap { max-width: 760px; margin: 0 auto; }
  .sigil { text-align: center; color: #3a2a2a; font-size: 13px; letter-spacing: 10px; margin-bottom: 10px; user-select: none; }
  .banner { text-align: center; border: 1px solid var(--line); border-top: 2px solid var(--blood); border-bottom: 2px solid var(--blood);
    padding: 22px 16px 18px; margin-bottom: 10px; background: linear-gradient(180deg, #120808 0%, #0a0a0a 100%); }
  h1 { font-size: 34px; letter-spacing: 6px; color: var(--bone); text-transform: uppercase; font-weight: 700;
    text-shadow: 0 0 18px rgba(139,0,0,0.35); line-height: 1.15; }
  .kvlt { display: block; font-size: 13px; letter-spacing: 8px; color: #8a1a1a; margin-top: 10px; text-transform: uppercase; }
  .sub { color: var(--muted); font-size: 16px; margin: 16px 0 18px; text-align: center; font-style: italic; line-height: 1.6; }
  .pill { display: inline-flex; align-items: center; gap: 10px; font-size: 16px; font-weight: 700; padding: 10px 18px;
    border: 1px solid var(--line); margin-bottom: 10px; letter-spacing: 1px; text-transform: uppercase; background: #0c0c0c; }
  .pill.ok   { color: #9ab07f; border-color: #2e3a28; box-shadow: inset 0 0 0 1px #1a2216; }
  .pill.bad  { color: #c46a6a; border-color: #3a1a1a; box-shadow: inset 0 0 0 1px #220e0e; }
  .pill.warn { color: #d4b06a; border-color: #3a3018; box-shadow: inset 0 0 0 1px #221c0e; }
  .statusline { text-align: center; margin-bottom: 6px; }
  .model { color: var(--muted); font-size: 14px; text-align: center; min-height: 18px; margin-bottom: 14px; font-family: ui-monospace, "SF Mono", Menlo, monospace; }
  .card { background: var(--card); border: 1px solid var(--line); padding: 20px; margin-bottom: 16px; }
  .card-title { font-size: 12px; letter-spacing: 5px; color: #6a5a5a; text-transform: uppercase; margin-bottom: 14px; border-bottom: 1px solid #1e1a1a; padding-bottom: 10px; }
  .guide { display: none; border-color: #3a1a1a; background: #0d0909; }
  .guide.visible { display: block; }
  .guide h2 { font-size: 18px; margin-bottom: 12px; color: var(--bone); letter-spacing: 2px; text-transform: uppercase; }
  .guide ol { padding-left: 22px; font-size: 17px; line-height: 1.9; color: var(--ink); }
  .guide b { color: #e8d8d0; }
  .buttons { display: grid; gap: 12px; }
  button { font-family: "Times New Roman", "Georgia", serif; font-size: 20px; font-weight: 700; letter-spacing: 3px; text-transform: uppercase;
    padding: 18px 20px; border: 1px solid var(--line); cursor: pointer; width: 100%; background: #121212; color: var(--bone); transition: background .1s, border-color .1s, transform .03s; }
  button:hover:not(:disabled) { background: #191313; border-color: #4a2020; }
  button:active:not(:disabled) { transform: scale(.995); }
  button:disabled { opacity: .35; cursor: not-allowed; }
  .primary { background: linear-gradient(180deg, #2a0a0a 0%, #1a0606 100%); border-color: #5a1a1a; color: #f0dede; font-size: 22px; padding: 22px 20px; text-shadow: 0 0 20px rgba(139,0,0,0.25); }
  .primary:hover:not(:disabled) { background: linear-gradient(180deg, #3a1010 0%, #260a0a 100%); border-color: #7a2020; }
  .audit { border-color: #2a2a32; }
  .audit:hover:not(:disabled) { border-color: #4a4a5a; background: #141418; }
  .neutral { color: #b8b2a8; }
  .danger { color: #a07070; border-color: #2a1a1a; font-size: 16px; }
  .danger:hover:not(:disabled) { border-color: #5a2020; color: #d4a0a0; }
  .log-wrap { padding: 0; overflow: hidden; }
  .log-head { padding: 14px 20px; border-bottom: 1px solid var(--line); font-size: 12px; letter-spacing: 5px; color: #6a5a5a; text-transform: uppercase; display: flex; justify-content: space-between; align-items: center; }
  .log-head .rune { color: #4a2020; letter-spacing: 2px; font-size: 14px; }
  .log { white-space: pre-wrap; font-family: ui-monospace, "SF Mono", Menlo, Consolas, monospace; font-size: 14px; line-height: 1.75; max-height: 420px; overflow-y: auto; padding: 20px; color: #c9c1b2; background: #080808; min-height: 140px; border-top: 1px solid #141010; }
  .log::-webkit-scrollbar { width: 8px; } .log::-webkit-scrollbar-track { background: #0a0a0a; } .log::-webkit-scrollbar-thumb { background: #2a1a1a; }
  footer { text-align: center; color: #4a4440; font-size: 12px; margin-top: 26px; letter-spacing: 3px; text-transform: uppercase; line-height: 2; }
  footer .mark { color: #5a2020; }
  @media (max-width: 520px) { h1 { font-size: 24px; letter-spacing: 3px; } button { font-size: 17px; letter-spacing: 2px; } .primary { font-size: 19px; } }
</style>
</head>
<body>
<div class="wrap">
  <div class="sigil">† † †</div>
  <div class="banner">
    <h1>Trve Android Cleaner 📱🔫🐼</h1>
    <span class="kvlt">Black Metal Edition &nbsp;·&nbsp; Adware Exorcism</span>
  </div>
  <div class="sub">Revisa y purga las aplicaciones dañinas de tu teléfono.<br>Sin piedad. Sin rastros. Solo presiona botones.</div>

  <div class="statusline"><div id="pill" class="pill bad">☠ Buscando teléfono…</div></div>
  <div id="model" class="model"></div>

  <div id="guideAdb" class="card guide">
    <h2>⚠ Falta ADB (herramienta requerida)</h2>
    <ol>
      <li>Instala <b>Android Platform Tools</b> (incluye <code>adb</code>)</li>
      <li>En Mac (Homebrew): <b>brew install --cask android-platform-tools</b></li>
      <li>En Windows/Linux: descarga desde <b>developer.android.com/tools/releases/platform-tools</b></li>
      <li>Cuando termine la instalación, <b>cierra y vuelve a abrir</b> esta herramienta</li>
    </ol>
  </div>

  <div id="guideConnect" class="card guide">
    <h2>☩ Conecta tu teléfono (4 pasos)</h2>
    <ol>
      <li>Activa el <b>modo desarrollador</b> en tu teléfono (Ajustes → Acerca del teléfono → toca <b>“Número de compilación”</b> 7 veces)</li>
      <li>Activa la <b>Depuración USB</b> (Ajustes → Opciones de desarrollador → <b>Depuración USB</b>) y conecta el teléfono a este computador con el cable USB</li>
      <li>Desbloquea el teléfono: aparecerá la pregunta <b>“¿Permitir depuración USB?”</b></li>
      <li>Marca <b>“Permitir siempre desde este equipo”</b> y toca <b>Permitir</b></li>
    </ol>
  </div>

  <div id="guidePermission" class="card guide">
    <h2>☩ Falta un paso en el teléfono</h2>
    <ol>
      <li>Mira la pantalla de tu teléfono</li>
      <li>Toca <b>Permitir</b> en la pregunta “¿Permitir depuración USB?”</li>
      <li>Si no aparece la pregunta: desconecta y vuelve a conectar el cable</li>
    </ol>
  </div>

  <div class="card">
    <div class="card-title">Rituales</div>
    <div class="buttons">
      <button id="btnAudit" class="audit" disabled>🔍 &nbsp;Revisar teléfono</button>
      <button id="btnClean" class="primary" disabled>🜏 &nbsp;Limpiar mi teléfono</button>
      <button id="btnApps" class="neutral" disabled>📋 &nbsp;Ver mis aplicaciones</button>
      <button id="btnReboot" class="danger" disabled>↻ &nbsp;Reiniciar teléfono</button>
    </div>
  </div>

  <div class="card log-wrap">
    <div class="log-head"><span>Grimorio / Resultado</span><span class="rune">⸸</span></div>
    <div id="log" class="log">Cuando presiones un botón, aquí verás lo que pasa, paso a paso.

    ⛧  TRVE ANDROID CLEANER  📱🔫🐼  ⛧
    ----------------------------------
    Esperando órdenes...</div>
  </div>

  <footer>
    <span class="mark">†</span> Herramienta de limpieza para Android <span class="mark">†</span><br>
    Catálogo malware.json verificado · stdlib only · no gods no masters<br>
    <span class="mark">⸸</span> Forjado por 🥷 Ninjas.cl 🇨🇱 <span class="mark">⸸</span>
  </footer>
</div>
""",
}

THEME_LOBOTOMY = {
    "name": "Trve Android Cleaner 📱🔫🐼 — Modo Kawaii",
    "err_prefix": "⛔",
    "warn_prefix": "⚠",
    "ok_prefix": "✅",
    "reboot_prefix": "🔄",
    "console_banner": "🧹 Trve Android Cleaner 📱🔫🐼 — Modo Kawaii (lobotomy)",
    "console_missing_adb": "⛔ Falta instalar ADB (Android Platform Tools).",
    "console_port_err": "⛔ No se encontró un puerto libre a partir de {start}.",
    "console_bye": "\n👋 Interfaz cerrada. Hasta pronto.",
    "log_banner": "  🌸✨  Resultado de la revisión  ✨🌸\n  ─────────────────────────────────────",
    "log_replacements": [
        ("✓", "✅"),
        ("⚠", "⚠️"),
        ("✗", "❌"),
        ("•", "🔹"),
        ("🎉", "🎉"),
        ("🧹", "🧹"),
        ("🗂", "📦"),
        ("●", "🟥"),
        ("◌", "🟣"),
        ("── AUDITORÍA DEL DISPOSITIVO ", "🔍✨ REVISIÓN DEL TELÉFONO "),
        ("── VERIFICACIÓN FINAL ", "🔎✅ VERIFICACIÓN FINAL "),
        ("DISPOSITIVO LIMPIO:", "¡TU TELÉFONO ESTÁ LIMPIO!:"),
        ("Ninguna app del catálogo está instalada. Nada que limpiar.", "No encontré apps malas. No hay nada que limpiar. 🌈"),
        ("Apps MALICIOSAS del catálogo PRESENTES:", "🚨 Apps dañinas encontradas en tu teléfono:"),
        ("Apps del catálogo: ninguna presente", "Catálogo de apps malas: no encontré ninguna"),
        ("Servicios de accesibilidad: ninguno activo", "Servicios de accesibilidad: ninguno activo (todo bien)"),
        ("Administradores de dispositivo: ninguno activo", "Administradores de dispositivo: ninguno activo (todo bien)"),
        ("Listeners de notificación: ", "Quién puede leer notificaciones: "),
        ("LIMPIEZA —", "LIMPIEZA —"),
        ("app(s) maliciosa(s) por eliminar:", "app(s) dañina(s) para quitar:"),
        ("Proceso detenido y app desinstalada (usuario 0).", "Proceso detenido y app desinstalada. 🧼"),
        ("App deshabilitada.", "App desactivada. 💤"),
        ("Reinicio enviado.", "Reinicio enviado. 🔄"),
    ],
    "html": """<!DOCTYPE html>
<html lang="es">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Trve Android Cleaner 📱🔫🐼 — Modo Kawaii</title>
<style>
  :root { --ok:#16a34a; --bad:#dc2626; --warn:#d97706; --bg:#fff7fb; --card:#ffffff; --ink:#3f2a3a; --pink:#f9a8d4; --pink2:#fce7f3; --mint:#bbf7d0; }
  * { box-sizing: border-box; margin: 0; }
  body { font-family: "Comic Sans MS", "Trebuchet MS", "Segoe UI", Roboto, sans-serif; background: linear-gradient(180deg, #fff7fb 0%, #f0f9ff 100%);
         color: var(--ink); min-height: 100vh; padding: 24px 16px 60px; }
  .wrap { max-width: 720px; margin: 0 auto; }
  .banner { text-align: center; background: #fff; border: 3px solid #fbcfe8; border-radius: 24px; padding: 20px 16px; margin-bottom: 16px; box-shadow: 0 6px 0 #fce7f3; }
  h1 { font-size: 30px; margin-bottom: 6px; color: #be185d; }
  .kvlt { display: block; font-size: 14px; color: #a78bfa; margin-top: 6px; font-weight: 700; }
  .sub { color: #7c6f7a; font-size: 16px; margin-bottom: 18px; text-align: center; line-height: 1.6; }
  .statusline { text-align: center; }
  .pill { display: inline-flex; align-items: center; gap: 8px; font-size: 17px; font-weight: 700;
          padding: 10px 16px; border-radius: 999px; margin-bottom: 16px; border: 2px solid transparent; }
  .pill.ok   { background:#dcfce7; color:#166534; border-color:#86efac; }
  .pill.bad  { background:#fee2e2; color:#991b1b; border-color:#fca5a5; }
  .pill.warn { background:#fef3c7; color:#92400e; border-color:#fcd34d; }
  .model { color: #7c6f7a; font-size: 14px; text-align: center; min-height: 18px; margin-bottom: 10px; }
  .card { background: var(--card); border-radius: 20px; padding: 20px; margin-bottom: 16px; box-shadow: 0 2px 8px rgba(244,114,182,.12); border: 2px solid #fce7f3; }
  .card-title { font-size: 14px; color: #c084a5; font-weight: 800; margin-bottom: 12px; text-transform: uppercase; letter-spacing: 1px; }
  .guide { display: none; background: #fffafc; }
  .guide.visible { display: block; }
  .guide h2 { font-size: 19px; margin-bottom: 10px; color: #be185d; }
  .guide ol { padding-left: 24px; font-size: 17px; line-height: 1.8; }
  .buttons { display: grid; gap: 12px; }
  button { font-family: inherit; font-size: 20px; font-weight: 800; padding: 18px 20px; border: 2px solid transparent; border-radius: 16px;
           cursor: pointer; width: 100%; transition: transform .05s, filter .1s; box-shadow: 0 4px 0 rgba(0,0,0,.06); }
  button:hover:not(:disabled) { filter: brightness(0.98); }
  button:active:not(:disabled) { transform: translateY(2px); box-shadow: 0 2px 0 rgba(0,0,0,.06); }
  button:disabled { opacity: .45; cursor: not-allowed; box-shadow: none; }
  .primary { background: #86efac; color: #14532d; border-color: #4ade80; font-size: 22px; }
  .audit   { background: #bfdbfe; color: #1e3a8a; border-color: #93c5fd; }
  .neutral { background: #f5d0fe; color: #701a75; border-color: #e9d5ff; }
  .danger  { background: #fecaca; color: #991b1b; border-color: #fca5a5; font-size: 17px; }
  .log-wrap { padding: 0; overflow: hidden; }
  .log-head { padding: 14px 20px; border-bottom: 2px solid #fce7f3; font-size: 14px; font-weight: 800; color: #c084a5; display: flex; justify-content: space-between; align-items: center; }
  .log-head .rune { font-size: 18px; }
  .log { white-space: pre-wrap; font-family: ui-monospace, Menlo, monospace; font-size: 14px;
         line-height: 1.75; max-height: 420px; overflow-y: auto; padding: 20px; background: #fffafd; min-height: 140px; color: #4a3a4a; border-top: 2px dashed #f3d7e8; }
  footer { text-align: center; color: #b09ab0; font-size: 13px; margin-top: 24px; line-height: 1.9; }
</style>
</head>
<body>
<div class="wrap">
  <div class="banner">
    <h1>🧹 Trve Android Cleaner 📱🔫🐼</h1>
    <span class="kvlt">✨ Modo Kawaii / Lobotomy Edition ✨</span>
  </div>
  <div class="sub">Revisa y quita las aplicaciones dañinas de tu teléfono.<br>Todo con botones grandes y buena vibra. 🌸</div>

  <div class="statusline"><div id="pill" class="pill bad">📱 Buscando teléfono…</div></div>
  <div id="model" class="model"></div>

  <div id="guideAdb" class="card guide">
    <h2>🧰 Falta ADB (herramienta requerida)</h2>
    <ol>
      <li>Instala <b>Android Platform Tools</b> (incluye <code>adb</code>)</li>
      <li>En Mac (Homebrew): <b>brew install --cask android-platform-tools</b></li>
      <li>En Windows/Linux: descarga desde <b>developer.android.com/tools/releases/platform-tools</b></li>
      <li>Cuando termine la instalación, <b>cierra y vuelve a abrir</b> esta herramienta</li>
    </ol>
  </div>

  <div id="guideConnect" class="card guide">
    <h2>📲 Conecta tu teléfono (4 pasos)</h2>
    <ol>
      <li>Activa el <b>modo desarrollador</b> en tu teléfono (Ajustes → Acerca del teléfono → toca <b>“Número de compilación”</b> 7 veces) 🛠️</li>
      <li>Activa la <b>Depuración USB</b> (Ajustes → Opciones de desarrollador → <b>Depuración USB</b>) y conecta el teléfono a este computador con el cable USB</li>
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

  <div class="card">
    <div class="card-title">🌈 Acciones</div>
    <div class="buttons">
      <button id="btnAudit" class="audit" disabled>🔍 REVISAR TELÉFONO</button>
      <button id="btnClean" class="primary" disabled>🧹 LIMPIAR MI TELÉFONO</button>
      <button id="btnApps" class="neutral" disabled>📋 VER MIS APLICACIONES</button>
      <button id="btnReboot" class="danger" disabled>🔄 REINICIAR TELÉFONO</button>
    </div>
  </div>

  <div class="card log-wrap">
    <div class="log-head"><span>Resultado</span><span class="rune">🐼</span></div>
    <div id="log" class="log">Cuando presiones un botón, aquí verás lo que pasa, paso a paso.

    (｡◕‿◕｡)  Todo listo para ayudar.
    ---------------------------------
    Esperando órdenes...</div>
  </div>

  <footer>Herramienta de limpieza para Android · usa el catálogo malware.json verificable 🌸<br>Hecho con cariño por 🥷 Ninjas.cl 🇨🇱 ✨</footer>
</div>
""",
}

# -----------------------------------------------------------------------------
# Frontend compartido (JS)
# -----------------------------------------------------------------------------

JS = r"""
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
    const gA = document.getElementById('guideAdb');
    const gC = document.getElementById('guideConnect');
    const gP = document.getElementById('guidePermission');
    gA.classList.remove('visible'); gC.classList.remove('visible'); gP.classList.remove('visible');
    if (s.state === 'no_adb') {
      pill.className = 'pill bad'; pill.textContent = THEME.noAdb;
      gA.classList.add('visible'); model.textContent = '';
    } else if (!s.connected && s.state === 'none') {
      pill.className = 'pill bad'; pill.textContent = THEME.disconnected;
      gC.classList.add('visible'); model.textContent = '';
    } else if (s.state === 'unauthorized') {
      pill.className = 'pill warn'; pill.textContent = THEME.unauthorized;
      gP.classList.add('visible'); model.textContent = '';
    } else if (s.state === 'offline') {
      pill.className = 'pill warn'; pill.textContent = '⚠ ' + s.message;
      model.textContent = '';
    } else {
      pill.className = 'pill ok'; pill.textContent = THEME.readyPrefix + s.message;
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
  if (!confirm(THEME.confirmClean)) return;
  if (await post('/api/clean')) pollJob();
};
document.getElementById('btnApps').onclick = async () => {
  if (await post('/api/apps')) pollJob();
};
document.getElementById('btnReboot').onclick = async () => {
  if (!confirm(THEME.confirmReboot)) return;
  if (await post('/api/reboot')) pollJob();
};

pollStatus();
setInterval(pollStatus, 2000);
setInterval(pollJob, 900);
</script>
</body>
</html>"""

THEME: dict = THEME_BLACK_METAL  # se reemplaza en main()


def build_html(theme: dict) -> str:
    # Inyecta strings del tema en JS para mantener un solo frontend.
    theme_js = (
        "<script>const THEME = "
        + json.dumps({
            "noAdb": "⚠ Falta ADB (herramienta requerida)" if theme is THEME_BLACK_METAL else "🧰 Falta ADB (herramienta requerida)",
            "disconnected": "☠ Sin teléfono conectado" if theme is THEME_BLACK_METAL else "📱 Sin teléfono conectado",
            "unauthorized": "⏳ Esperando permiso del teléfono",
            "readyPrefix": "† " if theme is THEME_BLACK_METAL else "✅ ",
            "confirmClean": "Se desinstalarán las aplicaciones dañinas de tu teléfono.\n\n¿Continuar con la purga?" if theme is THEME_BLACK_METAL else "Se desinstalarán las aplicaciones dañinas de tu teléfono.\n\n¿Continuar?",
            "confirmReboot": "El teléfono se reiniciará ahora.\n\n¿Continuar?",
        }, ensure_ascii=False)
        + ";</script>"
    )
    return theme["html"] + theme_js + JS


# -----------------------------------------------------------------------------
# Servidor HTTP
# -----------------------------------------------------------------------------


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
            self._send(200, HTML_PAGE, "text/html; charset=utf-8")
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

HTML_PAGE = ""  # se construye en main()


def find_port(start: int, tries: int = 12) -> int:
    for port in range(start, start + tries):
        try:
            srv = ThreadingHTTPServer(("127.0.0.1", port), Handler)
            srv.server_close()
            return port
        except OSError:
            continue
    print(THEME["console_port_err"].format(start=start))
    sys.exit(1)


def main():
    global THEME, HTML_PAGE
    parser = argparse.ArgumentParser(description="Interfaz gráfica de trve.py")
    parser.add_argument("--port", type=int, default=None,
                        help="puerto (por defecto: 8666 black metal, 8777 lobotomy)")
    parser.add_argument("--no-browser", action="store_true", help="no abrir el navegador")
    parser.add_argument("--lobotomy", action="store_true",
                        help="interfaz amigable/kawaii (por defecto: black metal)")
    args = parser.parse_args()

    THEME = THEME_LOBOTOMY if args.lobotomy else THEME_BLACK_METAL
    HTML_PAGE = build_html(THEME)
    core.USE_COLOR = False  # la GUI muestra texto plano; evitamos codigos ANSI

    if not shutil.which("adb"):
        print(THEME["console_missing_adb"])
        print("   En Mac:  brew install --cask android-platform-tools")
        print("   En Windows/Linux: https://developer.android.com/tools/releases/platform-tools")
        print("   La interfaz se abrirá igual para mostrar los pasos de instalación.")

    default_port = 8777 if args.lobotomy else 8666
    port = find_port(args.port if args.port is not None else default_port)
    server = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    url = f"http://127.0.0.1:{port}"

    threading.Thread(target=server.serve_forever, daemon=True).start()
    print(THEME["console_banner"])
    print(f"   Abierta en: {url}")
    print("   Deja esta ventana abierta mientras uses los botones.")
    print("   Para terminar: cierra esta ventana o presiona Ctrl+C.")

    if not args.no_browser:
        threading.Timer(0.4, webbrowser.open, args=(url,)).start()

    try:
        while True:
            threading.Event().wait(3600)
    except KeyboardInterrupt:
        print(THEME["console_bye"])
        server.shutdown()


if __name__ == "__main__":
    main()
