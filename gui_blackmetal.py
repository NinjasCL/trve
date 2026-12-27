#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
gui_blackmetal.py — Interfaz gráfica web con estética BLACK METAL

Pensada para personas sin conocimientos técnicos: se abre solo en el navegador
y todo funciona con botones grandes. Revisa, limpia y reinicia el teléfono.

Dirección artística Black Metal / Norwegian Dark Underground:
- Fondo negro absoluto (#050505)
- Paleta monocromática: negro, gris ceniza, blanco sucio y detalles rojo sangre
- Tipografías góticas, blackletter y serif desgastadas
- Texturas de papel envejecido, grano analógico, niebla y cenizas
- Estética 90s underground

Arranque:
    python3 gui_blackmetal.py           # abre el navegador automáticamente
    python3 gui_blackmetal.py --no-browser    # no abrir navegador (para pruebas)
    python3 gui_blackmetal.py --port 8765     # puerto concreto (por defecto 8765)

En macOS puedes usar el lanzador "Limpiar mi telefono.command" (doble clic).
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
# Trabajos en segundo fondo (un trabajo a la vez, salida capturada)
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
            except SystemExit as e:
                msg = f"⛔ {e.code}" if isinstance(e.code, str) else "⛔ Ocurrió un problema."
                print(msg, file=buf)
                with cls._lock:
                    cls._state["error"] = msg
            except Exception as e:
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

