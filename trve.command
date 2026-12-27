#!/usr/bin/env bash
# macOS — doble clic para abrir la interfaz Black Metal (puerto 8666).
# Para abrir el modo amigable/kawaii: ./trve.command --lobotomy (puerto 8777)

cd "$(dirname "$0")" || exit 1

if ! command -v python3 >/dev/null 2>&1; then
  echo "⛧ No se encontró python3. Instala Python 3.10+ desde https://www.python.org/downloads/"
  echo "Presiona Enter para cerrar..."
  read -r _
  exit 2
fi

python3 trve/gui.py "$@"
status=$?

if [ "$status" -ne 0 ]; then
  echo ""
  echo "⛧ La interfaz terminó con error ($status)."
  echo "Presiona Enter para cerrar..."
  read -r _
fi

exit "$status"
