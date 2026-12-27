# Trve Android Cleaner 📱🔫🐼

**Una ayuda sencilla para limpiar tu teléfono Android.**

Este programa busca y quita aplicaciones molestas o peligrosas que a veces se instalan solas (anuncios que aparecen sin motivo, apps disfrazadas de "servicios del sistema" o programas espía). No borra tus fotos, tus mensajes ni tus contactos.

Funciona conectando el teléfono al computador con un cable USB. Todo se hace desde una página con **botones grandes**, sin necesidad de saber de informática.

---

## Antes de empezar (una sola vez)

Necesitas tres cosas:

### 1. Python en tu computador
- **macOS:** ya viene instalado en casi todos los Mac. Si no, bájalo de [python.org/downloads](https://www.python.org/downloads/).
- **Windows:** bájalo de [python.org/downloads](https://www.python.org/downloads/) y, al instalar, **marca la casilla “Add Python to PATH”**.
- **Linux:** normalmente ya está instalado. Si no: `sudo apt install python3` (Ubuntu/Debian) o equivalente.

### 2. La herramienta ADB (el "puente" entre el computador y el teléfono)
- **macOS:** abre la app *Terminal* y escribe:
  ```bash
  brew install --cask android-platform-tools
  ```
  (Si no tienes Homebrew, pídelo a alguien o instálalo desde [brew.sh](https://brew.sh)).
- **Windows / Linux:** descarga **Platform Tools** desde [developer.android.com/tools/releases/platform-tools](https://developer.android.com/tools/releases/platform-tools), descomprime la carpeta y agrégala al PATH de Windows (o muévela junto a este proyecto).

### 3. Preparar el teléfono
En tu teléfono Android:

1. Ve a **Ajustes → Acerca del teléfono** y toca **“Número de compilación”** **7 veces** seguidas. Aparecerá un mensaje diciendo que ya eres desarrollador.
2. Ve a **Ajustes → Opciones de desarrollador** y activa **“Depuración USB”**.
3. Conecta el teléfono al computador **con el cable USB** y desbloquea la pantalla.
4. Si aparece una pregunta que dice **“¿Permitir depuración USB?”**, marca **“Permitir siempre desde este equipo”** y toca **Permitir**.

> Si no aparece la pregunta, desconecta y vuelve a conectar el cable, o revisa que el cable sirva para datos (no solo para cargar).

---

## Cómo abrirlo (lo más fácil)

Abre la carpeta de este proyecto y haz **doble clic** en el archivo de tu sistema:

| Tu computador | Archivo |
|---|---|
| macOS | **`trve.command`** |
| Linux | **`trve.sh`** |
| Windows | **`trve.cmd`** |

Se abrirá automáticamente tu navegador con una página de botones grandes. Deja abierta la ventana negra que aparece mientras usas la página (es el programa funcionando). Para cerrar todo, cierra esa ventana o presiona `Ctrl+C`.

Si prefieres escribirlo en la Terminal:

```bash
python3 trve/gui.py
```

---

## Cómo usarlo (3 pasos)

1. **Mira el estado arriba de la página:**
   - ✅ *Teléfono conectado y listo* → puedes continuar.
   - ⏳ *Esperando permiso* → mira tu teléfono y toca **Permitir**.
   - 📱 *Sin teléfono conectado* → conecta el cable y sigue los pasos que muestra la página.
   - ⚠ *Falta ADB* → instala la herramienta ADB del paso 2 y vuelve a abrir el programa.

2. Presiona **🔍 REVISAR TELÉFONO**.
   Solo informa: **no cambia ni borra nada**. Te dirá si hay apps sospechosas o permisos raros activos.

3. Si la revisión encontró algo, presiona **🧹 LIMPIAR MI TELÉFONO** y confirma.
   El programa detiene y desinstala solo las apps del catálogo verificado. Al terminar verifica que no queden.

Botones opcionales:
- **📋 VER MIS APLICACIONES**: lista todas las apps instaladas por ti.
- **🔄 REINICIAR TELÉFONO**: reinicia el teléfono (útil si quedaron servicios en segundo plano).

Cuando termines, puedes cerrar la página y la ventana del programa.

---

## Preguntas frecuentes

**¿Puede borrar mis fotos o mi WhatsApp?**  
No. Solo actúa sobre una lista de nombres de paquetes verificados (`trve/malware.json`) y sobre permisos del sistema. No toca tus archivos personales.

**¿Necesito root o desbloquear el bootloader?**  
No. Usa los permisos normales de ADB.

**¿Qué pasa si se desinstala GetApps (la tienda de Xiaomi)?**  
Fue incluida porque es el canal por donde se distribuyeron los anuncios detectados. Si algún día la necesitas, se recupera con:
```bash
adb shell pm install-existing com.xiaomi.mipicks
```

**¿No se pudo quitar alguna app?**  
Vuelve a presionar **🧹 LIMPIAR MI TELÉFONO**. Si sigue fallando, pide ayuda a alguien con experiencia y muéstrale el texto del resultado.

**¿Cómo sé si encontró algo?**  
En la página verás el detalle. También puedes volver a presionar **🔍 REVISAR TELÉFONO** cuando quieras; no modifica nada.

---

## Para personas técnicas

Dentro de `trve/` está el motor `trve.py` (ADB, auditoría, limpieza y catálogo) con salida de texto o `--json` para APIs, y `gui.py` (servidor web local). Ver documentación completa en [`trve/AGENTS.md`](trve/AGENTS.md).

Ejemplos desde la raíz:

```bash
python3 trve/trve.py --audit
python3 trve/trve.py --audit --json
python3 trve/trve.py --dry-run
python3 trve/trve.py --list --json
```

---

## Licencia y créditos

MIT · Creado con amor por [Ninjas.cl](https://ninjas.cl) 🥷🇨🇱
