[![Python](https://img.shields.io/badge/Python-3776AB?style=for-the-badge&logo=python&logoColor=white)](https://www.python.org/) [![Windows](https://img.shields.io/badge/Windows-0078D4?style=for-the-badge&logo=windows&logoColor=white)](https://www.microsoft.com/windows) [![Google Apps Script](https://img.shields.io/badge/Google%20Apps%20Script-4285F4?style=for-the-badge&logo=google&logoColor=white)](https://developers.google.com/apps-script) [![Google Sheets](https://img.shields.io/badge/Google%20Sheets-34A853?style=for-the-badge&logo=google-sheets&logoColor=white)](https://developers.google.com/apps-script/reference/spreadsheet)

# RPA configurable para procesos de cancelación

Base de automatización de escritorio para procesar registros desde CSV o Google Sheets. La integración con la aplicación de destino, sus pantallas, textos, coordenadas y reglas se deben adaptar antes de usarla: no incluye una conexión ni credenciales de ningún cliente.

---

## ✉️ Resumen del proyecto

- Lee registros de un archivo CSV o de una hoja de Google Sheets.
- Automatiza una secuencia de pantallas de escritorio usando teclado, mouse y OCR de Windows.
- Actualiza el estado y la fecha del registro procesado; los errores quedan disponibles para revisión.
- Incluye una API de Apps Script opcional para leer pendientes y reportar resultados.
- Mantiene credenciales y URLs en la configuración local, fuera del repositorio.
- Evita escribir identificadores de registro y valores del CSV en el log.

> **Importante:** es una plantilla técnica, no un bot universal listo para producción. La navegación, validaciones OCR, coordenadas y campos de [bot/desktop_rpa/](bot/desktop_rpa/) reflejan un flujo de escritorio concreto y requieren adaptación y pruebas con la aplicación elegida.

## 🧩 Archivos del proyecto

| Archivo | Función |
|---|---|
| `bot/main.py` | Carga CSV o procesa lotes desde Sheets y coordina los resultados. |
| `bot/sheets_api.py` | Cliente HTTP del endpoint de Apps Script. |
| `bot/desktop_rpa/` | Adaptador Windows: navegación, teclado, OCR, capturas y formulario. |
| `apps_script/Globales.gs` | Configuración de la hoja, encabezados y estados. |
| `apps_script/ApiEnvio.gs` | Endpoint autenticado para leer pendientes y guardar resultados. |
| `apps_script/Enrutador.gs` | Punto de entrada `doPost` de Apps Script. |
| `plantilla/modelo/PLANTILLA_CANCELACIONES_MODELO.csv` | Plantilla vacía de ejemplo, sin datos reales. |
| `LICENSE` | Licencia MIT. |
| `EJECUTAR_BOT_API.bat` | Ejecuta el flujo de Sheets si hay URL configurada; de lo contrario, busca un CSV. |
| `EJECUTAR_CON_CSV.bat` | Ejecuta la plantilla CSV más reciente de `plantilla\`. |
| `.env.example` | Nombres de variables de configuración; no contiene credenciales. |

## 🔄 Flujo de uso

```text
CSV local                         Google Sheets (opcional)
    │                                      │
    └──────────────┬───────────────────────┘
                   ↓
          bot/main.py valida y transforma registros
                   ↓
       bot/desktop_rpa/ automatiza la aplicación
                   ↓
       Guarda resultados en CSV o mediante Apps Script
```

## 🚀 Instalación

Requisitos: Windows, Python 3.10 o posterior, y una aplicación de escritorio instalada y accesible en el equipo.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
Copy-Item .env.example .env
```

Edita `.env` localmente. **No compartas ni subas ese archivo.** Configura el acceso a la aplicación con `RPA_APP_EXECUTABLE` o `RPA_APP_LAUNCH_URL`, además del usuario, contraseña y base de datos si la pantalla de inicio de sesión los requiere. Los valores ficticios de `.env.example` no sirven para conectarse a una aplicación.

## ⚙️ Adaptar el RPA a otra aplicación

Antes de ejecutar una cancelación, revisa y personaliza el adaptador:

1. En `.env`, configura `RPA_MODULE_CODE`, `RPA_WINDOW_TITLE_KEYWORDS` y `RPA_APP_PROCESS_NAMES` según la aplicación.
2. `RPA_COMPANIES` acepta pares `codigo:desplazamientos`, separados por coma. El desplazamiento es la cantidad de flechas abajo desde la primera opción; confirma el orden en una sesión de prueba.
3. En `.env`, configura `CAUSAL_CANCELACION` o `FLECHAS_CANALES`. En `bot/desktop_rpa/config.py`, ajusta pausas, textos OCR, coordenadas y reglas de cambio de pantalla.
4. En `bot/desktop_rpa/navegacion.py` y `bot/desktop_rpa/poliza.py`, adapta los pasos, teclas y campos del flujo.
5. En `bot/main.py`, ajusta `COLUMNAS_CSV` y `COLUMNAS_SHEETS` a los encabezados y campos de tus fuentes.
6. Prueba primero en un entorno de pruebas con registros controlados. La automatización opera la interfaz activa; no uses teclado o mouse mientras corre. La esquina superior izquierda activa el mecanismo de parada de PyAutoGUI.

La resolución de pantalla, el idioma, las ventanas emergentes y los tiempos de respuesta pueden cambiar el resultado. Revisa las coordenadas y condiciones OCR antes de cada despliegue.

## 📄 Procesar desde CSV

1. Copia `plantilla\modelo\PLANTILLA_CANCELACIONES_MODELO.csv` a `plantilla\`.
2. Completa las filas y revisa que los identificadores se importen como texto en la hoja de cálculo.
3. Cierra el CSV en Excel: el bot actualiza el archivo con estado, observación y fecha.
4. Ejecuta `EJECUTAR_CON_CSV.bat` o:

```powershell
.\.venv\Scripts\python.exe -m bot.main --prueba-csv "plantilla\mi_archivo.csv"
```

La plantilla de ejemplo solo contiene encabezados. El CSV usa `;` como separador. Las columnas de resultado son `ESTADO`, `OBSERVACION BOT` y `FECHA DE CANCELACION`.

## ☁️ Integrar Google Sheets (opcional)

1. Crea una hoja propia con las columnas necesarias. Los encabezados solicitados por defecto están en `COLUMNAS_SHEETS`, en `bot/main.py`.
2. En un proyecto nuevo de Apps Script, agrega `Globales.gs`, `ApiEnvio.gs` y `Enrutador.gs`.
3. En `Globales.gs`, reemplaza `ID_LIBRO` por el ID de tu hoja y configura el nombre de la pestaña y los encabezados.
4. En **Configuración del proyecto → Propiedades del script**, crea `API_KEY` con una clave aleatoria larga.
5. Implementa el proyecto como aplicación web y copia la URL `/exec` a `APPSCRIPT_URL` en `.env`.
6. Copia el mismo valor de `API_KEY` a `.env`; nunca lo pongas en el código, la URL, el CSV ni en un commit.
7. Ejecuta primero el modo de lectura:

```powershell
.\.venv\Scripts\python.exe -m bot.main --dry-run
```

La clave se envía en el cuerpo JSON de solicitudes HTTPS, no en la URL. La implementación web puede quedar accesible públicamente según los permisos elegidos; usa una clave única y restringe el acceso siempre que tu arquitectura lo permita. Una clave en Script Properties no convierte en privada una URL pública.

`--dry-run` solo aplica al flujo de Sheets: consulta pendientes sin abrir la aplicación ni ejecutar acciones. Para un lote pequeño usa `--limite 5`; para limitar a un lote usa `--una-sola`.

## 🔐 Privacidad y seguridad

- `.env`, logs, capturas, respaldos, archivos CSV de trabajo, PDFs y ajustes locales se excluyen del repositorio mediante `.gitignore`.
- No se versionan claves, usuarios, contraseñas, URLs privadas, IDs de hojas ni datos de registros. Configura tus propios valores localmente.
- Rota cualquier credencial que haya estado guardada en texto plano o compartida previamente; borrarla del árbol actual no invalida una clave comprometida.
- El log local registra filas y estados, no identificadores ni valores de póliza. Las capturas de pantalla pueden contener información visible de la aplicación y se guardan localmente: protégelas y elimínalas según la política de tu organización.
- Usa una cuenta de prueba con permisos mínimos y valida cada cambio en un entorno controlado antes de operar datos reales.

## 🛠️ Tecnologías

- Python: PyAutoGUI, PyGetWindow, Pillow, Requests y python-dotenv.
- Windows PowerShell y OCR nativo de Windows.
- Google Apps Script y Google Sheets para el flujo opcional por API.

## 📄 Licencia

Este proyecto se distribuye bajo la licencia [MIT](LICENSE).
