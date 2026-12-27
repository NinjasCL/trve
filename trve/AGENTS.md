# Trve Android Cleaner 📱🔫🐼

## Descripción

Limpieza y auditoría de **adware, junkware y stalkerware en dispositivos Android vía ADB**.

Creado tras el análisis de seguridad del **2026-12-18** a un Xiaomi Android 16, donde se detectaron apps maliciosas disfrazadas de servicios del sistema, distribuidas vía **GetApps de Xiaomi**. El script permite repetir la limpieza cuando sea necesario y **ampliar el catálogo** con nuevas apps detectadas editando `trve/malware.json`.

Incluye una **interfaz web** con dos estéticas (Black Metal por defecto y modo amigable/kawaii) y un **CLI** con salida terminal o JSON para automatizaciones.

---

## 📋 Catálogo actual (259 entradas)

| Grupo | Entradas | Fuente verificada |
|---|---|---|
| Detectadas localmente | 3 | Análisis ADB 2026-12-18 ("Files Service", "Salvyn", GetApps) |
| Troyano Android.MagicAd (1, 2 y 3) | 49 | [Doctor Web IoC, jun-2026](https://github.com/DoctorWebLtd/malware-iocs/blob/master/Android.MagicAd.1/README.adoc) — distribuido por Xiaomi GetApps y Samsung Galaxy Store |
| Stalkerware comercial | ~198 | [AssoEchap / Coalition Against Stalkerware](https://github.com/AssoEchap/stalkerware-indicators) + [Rao et al., FTC 2022](https://www.ftc.gov/system/files/ftc_gov/pdf/18-Rao-Assessing-the-Functionality-and-Insecurity-of-Consumer-Android-Spyware-Apps.pdf) — mSpy, FlexiSpy, Hoverwatch, TheTruthSpy, Cocospy/Spyic/Spyzie, KidsGuard, MobileTrackerFree, LetMeSpy, Snoopza, Cerberus, MeuSpy, etc. |
| Adware HiddenAds | 3 | [Bitdefender Labs 2023](https://bitdefender.com/en-us/blog/labs/tens-of-thousands-of-compromised-android-apps-found-by-bitdefender-anomaly-detection-technology) |
| Patrones regex (familias generativas) | 6 | Hoverwatch (`com.android.core.mnt?`), Snoopza (`mng?`), LetMeSpy (`pl.lidwin.*`), Cerberus, VIPTrack, MobileTool |

Ver conteo exacto en cualquier momento con `python3 trve/trve.py --list --json` (desde la raíz del repositorio).

---

## 🔧 Requisitos

- **Python 3.10+** (solo librería estándar; no requiere `pip install`)
- **`adb`** (Android Platform Tools):
  - macOS: `brew install --cask android-platform-tools`
  - Windows/Linux: [Android Platform Tools](https://developer.android.com/tools/releases/platform-tools) y agregar la carpeta al `PATH`
- **Teléfono conectado por USB** con **Modo Desarrollador** y **Depuración USB** activada y autorizada:
  1. Ajustes → Acerca del teléfono → tocar **“Número de compilación”** 7 veces (activa Modo Desarrollador)
  2. Ajustes → Opciones de desarrollador → activar **Depuración USB**
  3. Conectar el cable USB, desbloquear el teléfono y aceptar **“¿Permitir depuración USB?”** (marcar *Permitir siempre desde este equipo*)

La GUI verifica automáticamente si `adb` está instalado antes de habilitar cualquier acción y muestra instrucciones de instalación si falta.

---

## 💻 Uso

### 🖱️ Interfaz gráfica (para personas sin conocimientos técnicos)

**La forma más fácil**: doble clic en **`trve.command`** (macOS), **`trve.sh`** (Linux) o **`trve.cmd`** (Windows) en la **raíz del repositorio**. Estos lanzadores ejecutan `python3 trve/gui.py`. Se abre el navegador con una página de botones grandes:

1. Conecta el teléfono por USB — la página te guía con pasos si falta ADB, modo desarrollador o permiso
2. Presiona **🔍 REVISAR TELÉFONO** (no cambia nada, solo informa)
3. Presiona **🧹 LIMPIAR MI TELÉFONO** — confirma y listo
4. Opcional: **📋 VER MIS APLICACIONES** y **🔄 REINICIAR TELÉFONO**

Cada lanzador ejecuta `python3 trve/gui.py` y **reenvía los argumentos que se le pasen**; por defecto abre la edición **Black Metal (puerto 8666)**. El **modo lobotomy solo se activa si se pasa el parámetro explícitamente**:

| Sistema | Black Metal (default) | Kawaii / lobotomy |
|---|---|---|
| macOS | doble clic en `trve.command` | `./trve.command --lobotomy` |
| Linux | `./trve.sh` | `./trve.sh --lobotomy` |
| Windows | doble clic en `trve.cmd` | `trve.cmd --lobotomy` |

También puede lanzarse directamente desde la raíz del repositorio:

```bash
python3 trve/gui.py                 # Black Metal · http://127.0.0.1:8666
python3 trve/gui.py --lobotomy      # Kawaii · http://127.0.0.1:8777
python3 trve/gui.py --no-browser    # no abrir navegador (para pruebas)
python3 trve/gui.py --port 9000     # sobrescribe el puerto del tema
```

**Detección y presentación en la GUI:**
- Sondea `GET /api/status` cada 2 s: verifica `adb`, ejecuta `adb devices`, clasifica `no_adb / none / unauthorized / offline / device` y muestra el modelo vía `adb shell getprop`.
- Antes de cualquier acción valida que haya un dispositivo autorizado; los botones permanecen deshabilitados si no está listo.
- Los resultados del núcleo se limpian de códigos ANSI y se adaptan al tema con emojis/caracteres ASCII:
  - **Black Metal:** `⛧ ☠ † ⸸ ☩ 🜏`, cabeceras `═══☩══`, lenguaje de ritual/purga.
  - **Lobotomy:** `✅ ❌ ⚠️ 🔹 🌸 ✨`, lenguaje amigable y claro.
- Créditos en el footer adaptados a cada tema: `🥷 Ninjas.cl 🇨🇱`.

### ⌨️ Línea de comandos

Desde la raíz del repositorio (o entra a `trve/` y usa `python3 trve.py ...` sin el prefijo `trve/`):

```bash
# Auditar el dispositivo sin cambiar nada
python3 trve/trve.py --audit

# Auditar + listar todas las apps de terceros instaladas
python3 trve/trve.py --audit --apps

# Limpiar las apps maliciosas del catálogo que estén presentes
python3 trve/trve.py

# Simular la limpieza sin tocar el teléfono
python3 trve/trve.py --dry-run

# Limpiar y reiniciar el teléfono al terminar
python3 trve/trve.py --reboot

# Ver el catálogo de apps maliciosas conocidas
python3 trve/trve.py --list

# Si hay varios teléfonos conectados
python3 trve/trve.py --serial <SERIAL>

# Salida JSON para APIs / automatización (terminal por defecto si no se pasa)
python3 trve/trve.py --audit --json
python3 trve/trve.py --list --json
python3 trve/trve.py --dry-run --json
```

Con `--json` se emite **un único objeto JSON en `stdout`**, sin colores ANSI ni texto decorativo. En errores devuelve `{"ok": false, "error": "..."}`. Los códigos de salida se mantienen: `0` limpio/OK, `1` hallazgos o fallos, `2` error de requisitos.

- `--audit --json`: `serial`, `device`, `findings_count`, `clean`, `accessibility_services`, `notification_listeners`, `unknown_notification_listeners`, `device_admins`, `catalog_total`, `malicious_present`, `third_party_apps` (con `--apps`).
- Limpieza `--json`: `dry_run`, `reboot_requested`, `catalog_total`, `found`, `actions` (por paquete: `ok`, `method`, `message`), `still_installed`, `reboot_sent`, `failures`.

---

## 🔍 Qué revisa la auditoría (`--audit`)

1. **Servicios de accesibilidad** activos (vector clásico de spyware/troyanos bancarios)
2. **Listeners de notificaciones** no reconocidos (lectura de todas las notificaciones)
3. **Administradores de dispositivo** activos (persistencia/borrado remoto)
4. **Apps del catálogo** presentes en el teléfono (coincidencia exacta y por patrones)
5. Opcional: listado completo de apps de terceros (`--apps`)

---

## 🧹 Qué hace la limpieza (sin flags)

Por cada app del catálogo presente en el teléfono:

1. `am force-stop <paquete>` — detiene el proceso si está corriendo
2. `pm uninstall --user 0 <paquete>` — la desinstala para el usuario principal
3. Fallback: si no se puede desinstalar (app de sistema), intenta `pm disable-user --user 0`
4. **Verificación final** — confirma que ninguna quedó instalada
5. Con `--reboot`: `adb reboot` para purgar trabajos programados residuales

---

## 🗂️ Estructura del proyecto

| Archivo | Rol |
|---|---|
| `trve/gui.py` | Interfaz web única (Black Metal por defecto / `--lobotomy`), servidor HTTP local, detección y formateo por tema |
| `trve/trve.py` | Núcleo: ADB, catálogo, auditoría, limpieza y CLI con salida terminal o `--json` |
| `trve/malware.json` | Catálogo verificable de paquetes y patrones |
| `trve.command` / `trve.sh` / `trve.cmd` (raíz) | Lanzadores de `python3 trve/gui.py` para macOS / Linux / Windows (reenvían argumentos; `--lobotomy` solo si se pasa) |
| `README.md` (raíz) | Guía de uso paso a paso para personas sin conocimientos técnicos |
| `trve/AGENTS.md` | Documentación técnica del proyecto |

---

## ➕ Cómo agregar nuevas apps detectadas

Edita `trve/malware.json`. Hay tres formatos de entrada:

**1. Paquete exacto:**
```json
{ "package": "com.ejemplo.appmaliciosa", "label": "Nombre visible",
  "risk": "ALTA", "action": "uninstall", "reason": "...", "source": "..." }
```

**2. Familia (se expande automáticamente en entradas individuales):**
```json
{ "label": "Familia X", "risk": "ALTA", "action": "uninstall",
  "reason": "...", "source": "...",
  "packages": ["com.x.app1", "com.x.app2", "com.x.app3"] }
```

**3. Patrón regex (fullmatch) para familias con nombres generativos:**
```json
{ "package_pattern": "com\\.ejemplo\\.[a-z]{4}$", "label": "Familia generativa",
  "risk": "ALTA", "action": "uninstall", "reason": "...", "source": "..." }
```

- `action`: `"uninstall"` (desinstalar) o `"disable"` (solo deshabilitar, para apps de sistema que se quieren neutralizar sin quitar)
- `risk`: etiqueta libre (ALTA, MEDIA-ALTA, MEDIA...)
- `source`: procedencia de la detección (paper, laboratorio, análisis propio) para mantener la trazabilidad

**Reglas de calidad del catálogo:** solo se agregan nombres de paquete verificados (laboratorios de seguridad, papers académicos o análisis propio con evidencia). Nunca agregar paquetes "de memoria" sin verificar: un falso positivo desinstalaría una app legítima. Duplicados entre familias se toleran (se usa la primera entrada) y se avisan.

---

## 🔍 Indicadores usados para detectar adware (para futuros análisis)

- **Nombre de paquete aleatorio** (`vuldin salvyn`, `loamhollowburrowpuzzle`) con label que imita un servicio del sistema ("Files Service")
- **Certificados de firma sin identidad real** (CN=Android/Google de AOSP o placeholders como CN=US) — verificables con: `apksigner verify --print-certs <apk>`
- **Auto-inicio en boot** (`RECEIVE_BOOT_COMPLETED`) + servicios WorkManager
- **Overlays recientes**: `adb shell appops get <paquete>` → `SYSTEM_ALERT_WINDOW` con `rejectTime` reciente
- **Instalación vía GetApps** (`installer=com.xiaomi.mipicks`), tienda poco filtrada
- **Consultas de presencia** de Facebook/Instagram/Amazon en el manifest (`<queries>`)
- Vía `aapt dump badging <apk>`: label que no coincide con el paquete
- **Nombres que imitan componentes del sistema**: `com.android.core.*`, `update.service.android`, `com.systemservice`, `com.play.services` (el Play Services real es `com.google.android.gms`)

---

## Notas

- Para **restaurar GetApps** si algún día se necesita:
  `adb shell pm install-existing com.xiaomi.mipicks`
- El script no requiere root: usa `pm uninstall --user 0`, que se puede revertir con `pm install-existing` para apps de sistema
- **Cerberus** figura en el catálogo por estar clasificado como stalkerware por la Coalition Against Stalkerware; también se comercializa como app antirrobo. Si tú mismo lo instalaste, puedes quitarlo del catálogo o ignorar la detección.
- El stalkerware requiere acceso físico al teléfono para instalarse: si aparece alguno, además de desinstalarlo conviene cambiar contraseñas y revisar quién tuvo acceso al dispositivo
- Ejecutar `--audit` después de instalar apps nuevas es una buena rutina
