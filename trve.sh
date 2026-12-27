#!/usr/bin/env bash
# Linux — ejecutar para abrir la interfaz Black Metal (puerto 8666).
# Para abrir el modo amigable/kawaii: ./trve.sh --lobotomy (puerto 8777)

cd "$(dirname "$0")" || exit 1

if ! command -v python3 >/dev/null 2>&1; then
  echo "⛧ No se encontró python3. Instala Python 3.10+ con tu gestor de paquetes."
  exit 2
fi

exec python3 trve/gui.py "$@"
