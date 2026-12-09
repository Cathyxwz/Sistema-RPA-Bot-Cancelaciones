[![Python](https://img.shields.io/badge/Python-3776AB?style=for-the-badge&logo=python&logoColor=white)](https://www.python.org/) [![Windows](https://img.shields.io/badge/Windows-0078D4?style=for-the-badge&logo=windows&logoColor=white)](https://www.microsoft.com/windows) [![Oracle](https://img.shields.io/badge/Oracle-F80000?style=for-the-badge&logo=oracle&logoColor=white)](https://www.oracle.com/) [![Google Apps Script](https://img.shields.io/badge/Google%20Apps%20Script-4285F4?style=for-the-badge&logo=google&logoColor=white)](https://developers.google.com/apps-script) [![Google Sheets](https://img.shields.io/badge/Google%20Sheets-34A853?style=for-the-badge&logo=google-sheets&logoColor=white)](https://developers.google.com/apps-script/reference/spreadsheet)

# RPA para aplicativo empresarial Oracle de cancelaciones

Automatización de escritorio para procesar cancelaciones en un aplicativo empresarial Oracle. Recibe registros desde un CSV local o, de forma opcional, Google Sheets mediante un endpoint propio de Google Apps Script. Este repositorio no incluye credenciales, IDs de hojas, URLs de despliegue, datos reales ni el nombre de una empresa. Configura el acceso localmente y valida el flujo en el entorno de destino.

> **Alcance:** el adaptador incluido está orientado a un flujo de cancelaciones en Oracle Forms. No es un bot universal listo para producción: pantallas, textos OCR, coordenadas, campos y pasos requieren ajuste y validación para cada implementación.

---

## ✉️ Resumen del proyecto

El bot lee registros de un CSV o de una hoja, valida sus campos y automatiza una secuencia de pantallas de escritorio. Al finalizar, guarda el estado y la fecha de cada registro en el CSV o los reporta a la hoja mediante Apps Script.

- Procesa registros desde CSV con `;` como separador y agrega columnas de resultado.
- Puede consultar pendientes y reportar resultados a una hoja de Google Sheets.
- Automatiza teclado, mouse y lectura OCR en Windows.
- Permite configurar localmente la aplicación, la cuenta de acceso y los parámetros del flujo.
- Mantiene logs, capturas, respaldos, archivos operativos y credenciales fuera del repositorio.

## ✨ Funciones

- Valida encabezados requeridos y evita reprocesar filas con estado final.
- Registra el resultado, la observación y la fecha de cancelación.
- En el modo de Sheets, admite lotes, modo de solo lectura y reintentos de reporte.
- Usa un endpoint Apps Script genérico con clave configurada fuera del código.
- Permite personalizar la navegación, las esperas, las posiciones y las reglas de OCR.
- Incluye un CSV de ejemplo vacío y una plantilla de configuración sin valores secretos.

La automatización controla la interfaz activa del equipo. No uses el mouse ni el teclado mientras se ejecuta y valida primero con una cuenta y registros de prueba.

## 🧩 Archivos del proyecto

| Archivo | Responsabilidad |
|---|---|
| `bot/main.py` | Valida registros, procesa CSV o coordina lotes de Sheets y registra resultados. |
| `bot/desktop_rpa/` | Adaptador de escritorio para navegación, teclado, OCR, ventanas y formularios. |
| `bot/sheets_api.py` | Cliente HTTP genérico para el endpoint configurado de Apps Script. |
| `apps_script/ApiEnvio.gs` | Operaciones de lectura y actualización de registros en una hoja. |
| `apps_script/Enrutador.gs` | Enrutador de solicitudes `doPost` de Apps Script. |
| `apps_script/Globales.gs` | Esquema y valores de configuración de ejemplo para la hoja. |
| `.env.example` | Nombres de variables locales; los valores están vacíos. |
| `plantilla/modelo/PLANTILLA_CANCELACIONES_MODELO.csv` | CSV de ejemplo con encabezados y sin registros. |
| `EJECUTAR_CON_CSV.bat` | Ejecuta el CSV más reciente de `plantilla\`. |
| `EJECUTAR_BOT_API.bat` | Usa Sheets si está configurado; si no, busca un CSV local. |
| `requirements.txt` | Dependencias Python. |
| `LICENSE` | Licencia MIT. |

## 🔄 Flujo de uso

```text
CSV local                         Google Sheets (opcional)
    │                                      │
    └──────────────┬───────────────────────┘
                   ↓
          bot/main.py valida registros
                   ↓
       bot/desktop_rpa/ opera la aplicación
                   ↓
       Guarda resultados en CSV o mediante Apps Script
```

## ⚙️ Requisitos

- Windows 10 u 11.
- Python 3.10 o posterior.
- La aplicación de escritorio que se automatizará, instalada y accesible en el equipo.
- Para el modo opcional de Sheets: una hoja propia y un proyecto de Google Apps Script desplegado como aplicación web.

## 🚀 Instalación

Desde PowerShell, en la carpeta del proyecto:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
Copy-Item .env.example .env
```

Completa `.env` con los valores de tu entorno. No compartas ni subas ese archivo. Configura `RPA_APP_EXECUTABLE` o `RPA_APP_LAUNCH_URL` para abrir la aplicación; completa usuario, contraseña y base de datos solo si el inicio de sesión los requiere.

## 🖥️ Procesar desde CSV

1. Copia `plantilla\modelo\PLANTILLA_CANCELACIONES_MODELO.csv` a `plantilla\`.
2. Completa las filas con tus propios datos y cierra el archivo en Excel antes de ejecutar.
3. Ejecuta `EJECUTAR_CON_CSV.bat` o indica un archivo explícitamente:

   ```powershell
   .\.venv\Scripts\python.exe -m bot.main --prueba-csv "plantilla\mi_archivo.csv"
   ```

El CSV requiere las columnas `CIA`, `PRODUCTO`, `NRO POLIZA`, `COD MODIF`, `SUB CODIGO`, `DESCRIPCION`, `FECHA ANULACION`, `TIPO COBRO FINAL` y `VALOR`. El bot añade o actualiza `ESTADO`, `OBSERVACION BOT` y `FECHA DE CANCELACION`. Los registros marcados `CANCELADA` o `INTENTO FALLIDO` no se vuelven a procesar.

## ☁️ Integrar Google Sheets (opcional)

La integración es una plantilla genérica: crea y configura tus propios recursos. No hay un endpoint desplegado ni una clave incluidos en este repositorio.

1. Crea una hoja propia con los encabezados que usa `COLUMNAS_SHEETS` en `bot/main.py`.
2. En un proyecto nuevo de Apps Script, agrega `Globales.gs`, `ApiEnvio.gs` y `Enrutador.gs`.
3. En `Globales.gs`, reemplaza el ID de hoja de ejemplo y ajusta la pestaña y los encabezados.
4. En las propiedades del proyecto de Apps Script, define una clave aleatoria larga para `API_KEY`.
5. Despliega el proyecto como aplicación web y configura su URL `/exec` como `APPSCRIPT_URL` en tu `.env` local.
6. Configura la misma clave como `API_KEY` en `.env`. No la incluyas en el código, URL, CSV ni Git.
7. Confirma la configuración con una consulta de solo lectura:

   ```powershell
   .\.venv\Scripts\python.exe -m bot.main --dry-run
   ```

`--dry-run` consulta los pendientes sin abrir ni operar la aplicación de escritorio. Usa `--limite 5` para probar con un lote pequeño y `--una-sola` para procesar un único lote.

El acceso a una aplicación web depende de los permisos seleccionados al desplegarla. Usa una clave única y restringe el acceso siempre que la arquitectura lo permita; almacenar una clave en Script Properties no convierte en privada una URL desplegada públicamente.

## 🛠️ Adaptar el flujo del aplicativo Oracle

Antes de ejecutar cancelaciones en el entorno Oracle de la organización:

1. Configura `RPA_MODULE_CODE`, `RPA_WINDOW_TITLE_KEYWORDS` y `RPA_APP_PROCESS_NAMES` en `.env`.
2. Define `RPA_COMPANIES` con códigos y desplazamientos del selector, siguiendo el formato `codigo:desplazamientos`.
3. Ajusta las opciones de cancelación en `.env` y revisa pausas, coordenadas, textos OCR y condiciones de pantalla en `bot/desktop_rpa/config.py`.
4. Adapta las secuencias de navegación y campos en `bot/desktop_rpa/navegacion.py` y `bot/desktop_rpa/poliza.py`.
5. Actualiza los nombres de columnas de entrada en `bot/main.py` si tu fuente tiene otro esquema.
6. Prueba en un entorno controlado y confirma cada pantalla y resultado antes de procesar datos reales.

La resolución, el idioma, las ventanas emergentes y los tiempos de respuesta afectan el comportamiento. PyAutoGUI detiene la automatización si el mouse llega a la esquina superior izquierda.

## 🔐 Privacidad y seguridad

- No hay claves, usuarios, contraseñas, URLs privadas, IDs de hojas ni registros reales en los archivos versionados.
- `.env`, logs, capturas, respaldos y CSV operativos están excluidos por `.gitignore`; revisa el estado de Git antes de publicar archivos nuevos.
- `.env.example` solo documenta nombres de variables y deja vacíos sus valores.
- Guarda cualquier credencial únicamente en configuración local y rota claves que hayan sido expuestas anteriormente.
- Las capturas locales pueden mostrar información de la aplicación; protégelas y elimínalas según la política de tu organización.
- Usa permisos mínimos y cuentas de prueba. Verifica los resultados antes de automatizar datos reales.

## 🧰 Tecnologías

- Python, PyAutoGUI, PyGetWindow, Pillow, Requests y python-dotenv.
- Windows PowerShell y OCR nativo de Windows.
- Google Apps Script y Google Sheets para la integración opcional.

## 📄 Licencia

Este proyecto se distribuye bajo la licencia [MIT](LICENSE).
