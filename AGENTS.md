# Trve Android Cleaner 📱🔫🐼

## Descripción

Limpieza y auditoría de **adware, junkware y stalkerware en dispositivos Android vía ADB**.

Creado tras el análisis de seguridad del **2026-12-18** a un Xiaomi Android 16, donde se detectaron apps maliciosas disfrazadas de servicios del sistema, distribuidas vía **GetApps de Xiaomi**. El script permite repetir la limpieza cuando sea necesario y **ampliar el catálogo** con nuevas apps detectadas editando `malware.json`.

---

## 📋 Catálogo actual (260 entradas)

| Grupo | Entradas | Fuente verificada |
|---|---|---|
| Detectadas localmente | 3 | Análisis ADB 2026-12-18 ("Files Service", "Salvyn", GetApps) |
| Troyano Android.MagicAd (1, 2 y 3) | 49 | [Doctor Web IoC, jun-2026](https://github.com/DoctorWebLtd/malware-iocs/blob/master/Android.MagicAd.1/README.adoc) — distribuido por Xiaomi GetApps y Samsung Galaxy Store |
| Stalkerware comercial | ~200 | [AssoEchap / Coalition Against Stalkerware](https://github.com/AssoEchap/stalkerware-indicators) + [Rao et al., FTC 2022](https://www.ftc.gov/system/files/ftc_gov/pdf/18-Rao-Assessing-the-Functionality-and-Insecurity-of-Consumer-Android-Spyware-Apps.pdf) — mSpy, FlexiSpy, Hoverwatch, TheTruthSpy, Cocospy/Spyic/Spyzie, KidsGuard, MobileTrackerFree, LetMeSpy, Snoopza, Cerberus, MeuSpy, etc. |
| Adware HiddenAds | 3 | [Bitdefender Labs 2023](https://bitdefender.com/en-us/blog/labs/tens-of-thousands-of-compromised-android-apps-found-by-bitdefender-anomaly-detection-technology) |
| Patrones regex (familias generativas) | 6 | Hoverwatch (`com.android.core.mnt?`), Snoopza (`mng?`), LetMeSpy (`pl.lidwin.*`), Cerberus, VIPTrack, MobileTool |

---

## 🔧 Requisitos

- Python 3.10+ (solo librería estándar)
- `adb` (Android Platform Tools): `brew install --cask android-platform-tools`
- Teléfono conectado por USB con **Depuración USB** activada y autorizada

---

## 💻 Uso

### 🖱️ Interfaz gráfica (para personas sin conocimientos técnicos)

**La forma más fácil**: doble clic en **`Limpiar mi telefono.command`** (macOS).
Se abre el navegador con una página de botones grandes:

1. Conecta el teléfono por USB — la página te guía con pasos si falta algo
2. Presiona **🔍 REVISAR TELÉFONO** (no cambia nada, solo informa)
3. Presiona **🧹 LIMPIAR MI TELÉFONO** — confirma y listo
4. Opcional: **📋 VER MIS APLICACIONES** y **🔄 REINICIAR TELÉFONO**

La página muestra el estado del teléfono en vivo (conectado / esperando permiso / desconectado) con instrucciones paso a paso, y el resultado en lenguaje simple.
También se puede lanzar manualmente: `python3 gui.py` (usa solo librería estándar, abre el navegador solo; flags `--no-browser` y `--port` disponibles).

### ⌨️ Línea de comandos

```bash
# Auditar el dispositivo sin cambiar nada
python3 trve.py --audit

# Auditar + listar todas las apps de terceros instaladas
python3 trve.py --audit --apps

# Limpiar las apps maliciosas del catálogo que estén presentes
python3 trve.py

# Simular la limpieza sin tocar el teléfono
python3 trve.py --dry-run

# Limpiar y reiniciar el teléfono al terminar
python3 trve.py --reboot

# Ver el catálogo de apps maliciosas conocidas
python3 trve.py --list

# Si hay varios teléfonos conectados
python3 trve.py --serial <SERIAL>
```

### 🔍 Qué revisa la auditoría (`--audit`)

1. **Servicios de accesibilidad** activos (vector clásico de spyware/troyanos bancarios)
2. **Listeners de notificaciones** no reconocidos (lectura de todas las notificaciones)
3. **Administradores de dispositivo** activos (persistencia/borrado remoto)
4. **Apps del catálogo** presentes en el teléfono (coincidencia exacta y por patrones)
5. Opcional: listado completo de apps de terceros (`--apps`)

### 🧹 Qué hace la limpieza (sin flags)

Por cada app del catálogo presente en el teléfono:

1. `am force-stop <paquete>` — detiene el proceso si está corriendo
2. `pm uninstall --user 0 <paquete>` — la desinstala para el usuario principal
3. Fallback: si no se puede desinstalar (app de sistema), intenta `pm disable-user --user 0`
4. **Verificación final** — confirma que ninguna quedó instalada
5. Con `--reboot`: `adb reboot` para purgar trabajos programados residuales

### 🧹 Qué hace la limpieza (sin flags)

Por cada app del catálogo presente en el teléfono:

1. `am force-stop <paquete>` — detiene el proceso si está corriendo
2. `pm uninstall --user 0 <paquete>` — la desinstala para el usuario principal
3. Fallback: si no se puede desinstalar (app de sistema), intenta `pm disable-user --user 0`
4. **Verificación final** — confirma que ninguna quedó instalada
5. Con `--reboot`: `adb reboot` para purgar trabajos programados residuales

---

## ➕ Cómo agregar nuevas apps detectadas

Edita `malware.json`. Hay tres formatos de entrada:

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
