#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
trve.py — Auditoría y limpieza de adware/junkware/stalkerware en Android vía ADB.

Creado tras el análisis de seguridad del 2026-12-18 a un Xiaomi Android 16 donde se
detectó adware disfrazado de servicios del sistema, distribuido vía GetApps.

El catálogo `malware.json` incluye:
  - Apps detectadas en el análisis local
  - Troyanos Android.MagicAd (Doctor Web, jun-2026, distribuidos por Xiaomi GetApps)
  - Stalkerware comercial verificado (AssoEchap / Coalition Against Stalkerware, FTC)

Formatos de entrada del catálogo:
  - "package":        nombre de paquete exacto
  - "packages":       lista de paquetes de una misma familia (se expande)
  - "package_pattern": regex (fullmatch) para familias con nombres generativos

Uso:
    python3 trve.py              # Limpia las apps del catálogo presentes
    python3 trve.py --audit      # Solo audita, no cambia nada
    python3 trve.py --dry-run    # Muestra qué haría, sin ejecutarlo
    python3 trve.py --reboot    # Limpia y reinicia el teléfono
    python3 trve.py --list       # Muestra el catálogo de apps conocidas
    python3 trve.py --apps       # Audit + lista todas las apps de terceros
    python3 trve.py --json       # Salida JSON (con --audit/--list/--dry-run/--reboot)

Requisitos: adb (Android Platform Tools) y el teléfono conectado con
depuración USB autorizada.
"""

import argparse
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
CATALOG_PATH = SCRIPT_DIR / "malware.json"

# -----------------------------------------------------------------------------
# Salida por consola
# -----------------------------------------------------------------------------
USE_COLOR = sys.stdout.isatty()
JSON_MODE = False

GREEN, RED, YELLOW, CYAN, BOLD, DIM = "32", "31", "33", "36", "1", "2"


def c(text: str, code: str) -> str:
    """Envuelve texto con un código ANSI si la salida es una terminal."""
    if not USE_COLOR:
        return text
    return f"\033[{code}m{text}\033[0m"


def ok(text: str) -> str:
    return c("✓", GREEN) + f" {text}"


def warn(text: str) -> str:
    return c("⚠", YELLOW) + f" {text}"


def err(text: str) -> str:
    return c("✗", RED) + f" {text}"


def info(text: str) -> str:
    return c("•", CYAN) + f" {text}"


def title(text: str) -> str:
    return c(text, BOLD)


def emit_json(obj: dict):
    print(json.dumps(obj, ensure_ascii=False, indent=2))


def die(message: str, code: int = 2):
    if JSON_MODE:
        emit_json({"ok": False, "error": message})
    else:
        print(err(message), file=sys.stderr)
    sys.exit(code)


# -----------------------------------------------------------------------------
# Ejecución de comandos ADB
# -----------------------------------------------------------------------------

def run_adb(args: list[str], serial: str | None = None, timeout: int = 60) -> tuple[int, str]:
    """Ejecuta un comando adb y devuelve (código de salida, salida normalizada)."""
    cmd = ["adb"]
    if serial:
        cmd += ["-s", serial]
    cmd += args
    try:
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
        output = (proc.stdout or proc.stderr or "").replace("\r\n", "\n").strip()
        return proc.returncode, output
    except subprocess.TimeoutExpired:
        return 124, ""
    except FileNotFoundError:
        die("adb no está instalado o no está en el PATH (instala Android Platform Tools).")


def adb_shell(shell_args: list[str], serial: str | None = None, timeout: int = 60) -> tuple[int, str]:
    return run_adb(["shell"] + shell_args, serial=serial, timeout=timeout)


# -----------------------------------------------------------------------------
# Dispositivo
# -----------------------------------------------------------------------------

def get_devices() -> list[tuple[str, str]]:
    """Devuelve [(serial, estado)] de los dispositivos conectados."""
    _, out = run_adb(["devices"])
    devices = []
    for line in out.splitlines()[1:]:
        parts = line.split()
        if len(parts) >= 2 and not parts[0].startswith("*"):
            devices.append((parts[0], parts[1]))
    return devices


def require_device(args_serial: str | None) -> str:
    """Verifica que haya exactamente un dispositivo autorizado y devuelve su serial."""
    devices = get_devices()
    if not devices:
        die("No hay dispositivos ADB conectados. Conecta el teléfono por USB con "
            "depuración activada y autoriza el diálogo 'Permitir depuración USB'.")

    if args_serial:
        for serial, state in devices:
            if serial == args_serial:
                if state != "device":
                    die(f"El dispositivo {serial} está en estado '{state}'. "
                        "Desbloquea el teléfono y acepta el diálogo de depuración USB.")
                return serial
        die(f"No se encontró el dispositivo --serial {args_serial}. Dispositivos: {devices}")

    authorized = [s for s, state in devices if state == "device"]
    unauthorized = [s for s, state in devices if state == "unauthorized"]

    if unauthorized and not authorized:
        die("El teléfono aparece como 'unauthorized': desbloquéalo y acepta el diálogo "
            "'¿Permitir depuración USB?' (marca 'Permitir siempre desde este equipo').")
    if len(authorized) != 1:
        die(f"Hay {len(authorized)} dispositivos conectados ({authorized}). "
            "Especifica uno con --serial <serial>.")
    return authorized[0]


def device_info(serial: str) -> str:
    """Modelo y versión de Android del dispositivo."""
    _, model = adb_shell(["getprop", "ro.product.model"], serial)
    _, brand = adb_shell(["getprop", "ro.product.brand"], serial)
    _, android = adb_shell(["getprop", "ro.build.version.release"], serial)
    return f"{brand or '?'} {model or '?'} (Android {android or '?'})"


def get_installed_packages(serial: str) -> set[str]:
    """Devuelve el conjunto de TODOS los paquetes instalados (usuario 0)."""
    _, out = adb_shell(["pm", "list", "packages"], serial, timeout=120)
    return {line.replace("package:", "").strip()
            for line in out.splitlines() if line.startswith("package:")}


# -----------------------------------------------------------------------------
# Catálogo de malware (malware.json)
# -----------------------------------------------------------------------------

def _expand_entry(entry: dict) -> list[dict]:
    """Expande una entrada de familia (con lista 'packages') en entradas individuales."""
    if "packages" in entry:
        expanded = []
        for pkg in entry["packages"]:
            e = {k: v for k, v in entry.items() if k != "packages"}
            e["package"] = pkg
            expanded.append(e)
        return expanded
    return [entry]


def _validate_entry(entry: dict, origin: str) -> dict:
    """Valida y completa con defaults una entrada del catálogo."""
    if "package" not in entry and "package_pattern" not in entry:
        die(f"Entrada sin 'package' ni 'package_pattern' en malware.json ({origin}): {entry}")
    if "package_pattern" in entry:
        try:
            entry["_regex"] = re.compile(entry["package_pattern"])
        except re.error as e:
            die(f"Regex inválida en malware.json ({origin}): {e}")
    entry.setdefault("label", entry.get("package", entry.get("package_pattern", "?")))
    entry.setdefault("risk", "?")
    entry.setdefault("reason", "")
    entry.setdefault("source", "")
    entry.setdefault("note", "")
    entry.setdefault("action", "uninstall")
    if entry["action"] not in {"uninstall", "disable"}:
        die(f"Acción inválida '{entry['action']}' en malware.json "
            f"(válidas: uninstall, disable): {entry}")
    return entry


def load_catalog() -> dict:
    """Carga malware.json junto al script.

    Devuelve {"packages": [...], "patterns": [...]} con entradas validadas.
    Las entradas de familia (con lista 'packages') se expanden en individuales.
    """
    if not CATALOG_PATH.exists():
        die(f"No se encontró el catálogo: {CATALOG_PATH}")
    try:
        data = json.loads(CATALOG_PATH.read_text(encoding="utf-8"))
        raw = data.get("packages", [])
        raw_patterns = data.get("patterns", [])
    except json.JSONDecodeError as e:
        die(f"malware.json tiene un error de sintaxis: {e}")

    packages: list[dict] = []
    seen: set[str] = set()
    for entry in raw:
        for e in _expand_entry(entry):
            e = _validate_entry(e, entry.get("label", "?"))
            pkg = e.get("package", "")
            if pkg in seen:
                # Duplicado legítimo entre familias (p.ej. mismo paquete en dos
                # variantes de un troyano con distinto hash): se conserva la primera.
                print(c(f"⚠ Paquete duplicado en malware.json (se usa la primera "
                        f"entrada): {pkg}", YELLOW), file=sys.stderr)
                continue
            seen.add(pkg)
            packages.append(e)

    patterns: list[dict] = []
    for entry in raw_patterns:
        e = _validate_entry(dict(entry), entry.get("label", "?"))
        if "package_pattern" not in e:
            die(f"Entrada en 'patterns' sin 'package_pattern': {entry}")
        patterns.append(e)

    return {"packages": packages, "patterns": patterns}


def catalog_total(catalog: dict) -> int:
    return len(catalog["packages"]) + len(catalog["patterns"])


def print_catalog(catalog: dict):
    if JSON_MODE:
        emit_json({
            "ok": True,
            "catalog": {
                "total": catalog_total(catalog),
                "packages": [{k: v for k, v in e.items() if not k.startswith("_")} for e in catalog["packages"]],
                "patterns": [{k: v for k, v in e.items() if not k.startswith("_")} for e in catalog["patterns"]],
            },
        })
        return
    print(title(f"🗂  Catálogo de malware/stalkerware ({catalog_total(catalog)} entradas)"))
    print()
    print(title(f"── Paquetes exactos ({len(catalog['packages'])}) " + "─" * 20))
    last_label = None
    for e in catalog["packages"]:
        if e["label"] != last_label:  # agrupar familias visualmente
            print(f"\n  {c('●', RED)} {title(e['label'])}")
            last_label = e["label"]
        print(f"      {e['package']}  ·  {c(e['risk'], YELLOW)}  ·  {e['action']}"
              + (f"  ·  {c(e['source'], DIM)}" if e["source"] else ""))
    patterns_title = f"── Patrones (regex fullmatch) ({len(catalog['patterns'])}) " + "─" * 10
    print(f"\n{title(patterns_title)}\n")
    for e in catalog["patterns"]:
        print(f"  {c('◌', RED)} {title(e['label'])}  ·  {c(e['risk'], YELLOW)}")
        print(f"      {e['package_pattern']}")
        if e["reason"]:
            print(f"      Motivo: {e['reason']}")
        print()


def match_catalog(catalog: dict, installed: set[str]) -> list[tuple[dict, str]]:
    """Devuelve [(entrada, paquete)] de apps del catálogo presentes en el dispositivo."""
    matched: list[tuple[dict, str]] = []
    matched_pkgs: set[str] = set()
    for e in catalog["packages"]:
        if e["package"] in installed:
            matched.append((e, e["package"]))
            matched_pkgs.add(e["package"])
    for e in catalog["patterns"]:
        for pkg in sorted(installed):
            if pkg in matched_pkgs:
                continue
            if e["_regex"].fullmatch(pkg):
                matched.append((e, pkg))
                matched_pkgs.add(pkg)
    return matched


# -----------------------------------------------------------------------------
# Consultas sobre el dispositivo
# -----------------------------------------------------------------------------

def get_accessibility_services(serial: str) -> list[str]:
    _, out = adb_shell(["settings", "get", "secure", "enabled_accessibility_services"], serial)
    return parse_component_list(out)


def get_notification_listeners(serial: str) -> list[str]:
    _, out = adb_shell(["settings", "get", "secure", "enabled_notification_listeners"], serial)
    return parse_component_list(out)


def parse_component_list(raw: str) -> list[str]:
    if not raw or raw == "null":
        return []
    return [comp for comp in raw.strip().split(":") if comp and comp != "null"]


def get_device_admins(serial: str) -> list[str]:
    """Extrae los administradores de dispositivo activos de dumpsys device_policy."""
    _, out = adb_shell(["dumpsys", "device_policy"], serial, timeout=90)
    admins, in_section = [], False
    for line in out.splitlines():
        if "Enabled Device Admins" in line:
            in_section = True
            continue
        if in_section:
            if line.strip().startswith(("Constants:", "mPasswordOwner", "Global Policies:")):
                in_section = False
                continue
            if "ComponentInfo{" in line:
                admins.append(line.strip())
    return admins


def list_third_party_packages(serial: str) -> list[str]:
    _, out = adb_shell(["pm", "list", "packages", "-3"], serial)
    pkgs = sorted(line.replace("package:", "").strip() for line in out.splitlines() if line.strip())
    return pkgs


# Componentes considerados legítimos (Xiaomi/Google) para no crear falsas alarmas.
KNOWN_LEGIT_LISTENERS = {
    "com.xiaomi.barrage",
    "com.google.android.projection.gearhead",
}


# -----------------------------------------------------------------------------
# Auditoría
# -----------------------------------------------------------------------------

def audit_device(serial: str, show_apps: bool = False) -> list[tuple[dict, str]]:
    """Revisa indicadores de compromiso y devuelve las apps del catálogo presentes."""
    device = device_info(serial)
    if not JSON_MODE:
        print(title("\n── AUDITORÍA DEL DISPOSITIVO " + "─" * 28))
        print(f"    {device}  ·  serial {serial}\n")

    findings = 0
    result: dict = {
        "ok": True,
        "command": "audit",
        "serial": serial,
        "device": device,
        "findings_count": 0,
        "clean": True,
    }

    # 1) Servicios de accesibilidad (vector clásico de spyware/troyanos)
    services = get_accessibility_services(serial)
    result["accessibility_services"] = services
    if services:
        findings += 1
        if not JSON_MODE:
            print(err("Servicios de accesibilidad ACTIVOS (revisar manualmente):"))
            for s in services:
                print(f"      {s}")
    else:
        if not JSON_MODE:
            print(ok("Servicios de accesibilidad: ninguno activo"))

    # 2) Listeners de notificaciones (spyware lee todas las notificaciones)
    listeners = get_notification_listeners(serial)
    unknown_listeners = []
    if listeners:
        unknown_listeners = [l for l in listeners
                   if l.split("/")[0] not in KNOWN_LEGIT_LISTENERS
                   and not l.split("/")[0].startswith(("com.android.", "com.google.android."))]
        if unknown_listeners:
            findings += 1
            if not JSON_MODE:
                print(warn("Listeners de notificación NO reconocidos:"))
                for l in unknown_listeners:
                    print(f"      {l}")
        if not JSON_MODE:
            print(ok("Listeners de notificación: " + ", ".join(listeners)))
    result["notification_listeners"] = listeners
    result["unknown_notification_listeners"] = unknown_listeners

    # 3) Administradores de dispositivo (persistencia/borrado remoto)
    admins = get_device_admins(serial)
    result["device_admins"] = admins
    if admins:
        findings += 1
        if not JSON_MODE:
            print(warn("Administradores de dispositivo activos (revisar):"))
            for a in admins:
                print(f"      {a}")
    else:
        if not JSON_MODE:
            print(ok("Administradores de dispositivo: ninguno activo"))

    # 4) Apps del catálogo presentes en el teléfono
    catalog = load_catalog()
    installed = get_installed_packages(serial)
    present = match_catalog(catalog, installed)
    present_items = [{"package": pkg, **{k: v for k, v in entry.items() if not k.startswith("_")}} for entry, pkg in present]
    result["catalog_total"] = catalog_total(catalog)
    result["malicious_present"] = present_items
    if present:
        findings += 1
        if not JSON_MODE:
            print(err("Apps MALICIOSAS del catálogo PRESENTES:"))
            for entry, pkg in present:
                print(f"      {title(entry['label'])} ({pkg}) — riesgo {entry['risk']}")
    else:
        if not JSON_MODE:
            print(ok(f"Apps del catálogo: ninguna presente "
                     f"({catalog_total(catalog)} entradas conocidas)"))

    # 5) Listado completo de apps de terceros (opcional)
    third_party = list_third_party_packages(serial) if show_apps else None
    if third_party is not None:
        result["third_party_apps"] = third_party
        if not JSON_MODE:
            print(f"\n{info(f'Apps de terceros instaladas ({len(third_party)}):')}")
            for p in third_party:
                print(f"      {p}")

    result["findings_count"] = findings
    result["clean"] = findings == 0

    if JSON_MODE:
        emit_json(result)
    else:
        print()
        if findings == 0:
            print(ok("DISPOSITIVO LIMPIO: no se encontraron indicadores de compromiso. 🎉"))
        else:
            print(warn(f"{findings} hallazgo(s) requieren atención."))
        print()
    return present


# -----------------------------------------------------------------------------
# Limpieza
# -----------------------------------------------------------------------------

def force_stop(package: str, serial: str):
    adb_shell(["am", "force-stop", package], serial)


def remove_package(entry: dict, pkg: str, serial: str, dry_run: bool = False) -> dict:
    """Ejecuta la acción definida para una app del catálogo.

    Devuelve un dict con el resultado (y también imprime en modo terminal).
    """
    action = entry["action"]
    result = {
        "package": pkg,
        "label": entry.get("label", pkg),
        "risk": entry.get("risk", "?"),
        "action": action,
        "source": entry.get("source", ""),
        "ok": False,
        "method": None,
        "dry_run": dry_run,
        "message": "",
    }

    if not JSON_MODE:
        print(f"\n  {c('●', RED)} {title(entry['label'])} ({pkg})")
        print(f"      Riesgo: {c(entry['risk'], YELLOW)}"
              + (f"  ·  Fuente: {entry['source']}" if entry["source"] else ""))
        if entry["reason"]:
            print(f"      Motivo: {entry['reason']}")
        if entry["note"]:
            print(f"      {c('Nota: ' + entry['note'], DIM)}")

    if dry_run:
        verb = "desinstalaría" if action == "uninstall" else "deshabilitaría"
        result.update(ok=True, method="dry-run", message=f"Se {verb}.")
        if not JSON_MODE:
            print(f"      {c('[dry-run] Se ' + verb, YELLOW)}")
        return result

    if action == "uninstall":
        force_stop(pkg, serial)
        code, out = adb_shell(["pm", "uninstall", "--user", "0", pkg], serial, timeout=120)
        if "Success" in out:
            result.update(ok=True, method="uninstall", message="Proceso detenido y app desinstalada (usuario 0).")
            if not JSON_MODE:
                print(ok("Proceso detenido y app desinstalada (usuario 0)."))
            return result
        # Fallback: apps de sistema que no se pueden desinstalar
        code, out2 = adb_shell(["pm", "disable-user", "--user", "0", pkg], serial, timeout=120)
        if "Success" in out2 or code == 0:
            result.update(ok=True, method="disable-fallback",
                          message=f"No se pudo desinstalar ({out}); se deshabilitó como fallback.")
            if not JSON_MODE:
                print(warn(f"No se pudo desinstalar ({out}); se DESHABILITÓ como fallback."))
            return result
        result.update(ok=False, method="uninstall", message=f"Falló desinstalar y deshabilitar: {out or out2}")
        if not JSON_MODE:
            print(err(f"Falló desinstalar y deshabilitar: {out or out2}"))
        return result

    # action == "disable"
    code, out = adb_shell(["pm", "disable-user", "--user", "0", pkg], serial, timeout=120)
    if "Success" in out or code == 0:
        result.update(ok=True, method="disable", message="App deshabilitada.")
        if not JSON_MODE:
            print(ok("App deshabilitada."))
        return result
    result.update(ok=False, method="disable", message=f"Falló deshabilitar: {out}")
    if not JSON_MODE:
        print(err(f"Falló deshabilitar: {out}"))
    return result


def clean_device(serial: str, reboot: bool, dry_run: bool = False) -> int:
    """Elimina todas las apps del catálogo presentes. Devuelve nº de fallos."""
    catalog = load_catalog()
    device = device_info(serial)
    if not JSON_MODE:
        print(title(f"🧹 LIMPIEZA — {device}"))
        print(f"    Catálogo: {catalog_total(catalog)} entradas\n")

    installed = get_installed_packages(serial)
    present = match_catalog(catalog, installed)
    result = {
        "ok": True,
        "command": "clean",
        "serial": serial,
        "device": device,
        "dry_run": dry_run,
        "reboot_requested": reboot,
        "catalog_total": catalog_total(catalog),
        "found": [{"package": pkg, "label": e.get("label", pkg), "risk": e.get("risk"), "action": e.get("action")}
                  for e, pkg in present],
        "actions": [],
        "still_installed": [],
        "reboot_sent": False,
        "failures": 0,
    }

    if not present:
        if JSON_MODE:
            result["message"] = "Ninguna app del catálogo está instalada. Nada que limpiar."
            emit_json(result)
        else:
            print(ok("Ninguna app del catálogo está instalada. Nada que limpiar. 🎉"))
        return 0

    if not JSON_MODE:
        print(f"{info(f'{len(present)} app(s) maliciosa(s) por eliminar:')}")

    failures = 0
    for entry, pkg in present:
        action_result = remove_package(entry, pkg, serial, dry_run=dry_run)
        result["actions"].append(action_result)
        if not action_result.get("ok"):
            failures += 1

    # Verificación final
    still_installed: list[str] = []
    if not dry_run:
        if not JSON_MODE:
            print(f"\n{title('── VERIFICACIÓN FINAL ' + '─' * 41)}")
        remaining = [p for _, p in present]
        if remaining:
            installed_after = get_installed_packages(serial)
            still_installed = [p for p in remaining if p in installed_after]
        if still_installed:
            failures += 1
            if not JSON_MODE:
                print(err(f"Siguen instaladas: {', '.join(still_installed)}"))
        else:
            if not JSON_MODE:
                print(ok(f"Las {len(present)} app(s) fueron eliminadas correctamente."))
    result["still_installed"] = still_installed

    if reboot and not dry_run:
        if not JSON_MODE:
            print(f"\n{info('Reiniciando el teléfono...')}")
        run_adb(["reboot"], serial)
        result["reboot_sent"] = True
        if not JSON_MODE:
            print(ok("Reinicio enviado. El teléfono quedará fuera de línea ~1 minuto."))

    result["failures"] = failures
    result["ok"] = failures == 0

    if JSON_MODE:
        emit_json(result)

    return failures


# -----------------------------------------------------------------------------
# CLI
# -----------------------------------------------------------------------------

def main():
    parser = argparse.ArgumentParser(
        description="Limpieza y auditoría de adware/junkware en Android vía ADB. "
                    f"Catálogo editable en {CATALOG_PATH.name}.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="Ejemplos:\n"
               "  %(prog)s --audit          auditar sin cambiar nada\n"
               "  %(prog)s --audit --json   auditar y devolver resultado JSON\n"
               "  %(prog)s                  limpiar apps maliciosas presentes\n"
               "  %(prog)s --dry-run --reboot   simular limpieza + reinicio\n",
    )
    parser.add_argument("--audit", action="store_true",
                        help="solo auditar indicadores de compromiso (no cambia nada)")
    parser.add_argument("--dry-run", action="store_true",
                        help="mostrar qué se haría sin tocar el dispositivo")
    parser.add_argument("--reboot", action="store_true",
                        help="reiniciar el teléfono al terminar la limpieza")
    parser.add_argument("--apps", action="store_true",
                        help="en --audit, listar también todas las apps de terceros")
    parser.add_argument("--list", action="store_true",
                        help="mostrar el catálogo de apps maliciosas conocidas")
    parser.add_argument("--json", action="store_true",
                        help="emitir resultado en JSON (útil para APIs/automatización)")
    parser.add_argument("--serial", metavar="ID",
                        help="serial del dispositivo (si hay varios conectados)")
    args = parser.parse_args()

    global JSON_MODE
    JSON_MODE = bool(args.json)
    if JSON_MODE:
        # Evita códigos ANSI en cualquier salida accidental.
        global USE_COLOR
        USE_COLOR = False

    if not shutil.which("adb"):
        die("adb no está en el PATH. Instala Android Platform Tools "
            "(brew install --cask android-platform-tools).")

    catalog = load_catalog()

    if args.list:
        print_catalog(catalog)
        return

    serial = require_device(args.serial)

    if args.audit:
        present = audit_device(serial, show_apps=args.apps)
        if present and not JSON_MODE:
            print(info("Ejecuta este script sin --audit para eliminar las apps detectadas."))
        sys.exit(0 if not present else 1)

    failures = clean_device(serial, reboot=args.reboot, dry_run=args.dry_run)
    if args.dry_run and not JSON_MODE:
        print(f"\n{c('[dry-run] No se realizó ningún cambio.', YELLOW)}")
    sys.exit(1 if failures else 0)


if __name__ == "__main__":
    main()
