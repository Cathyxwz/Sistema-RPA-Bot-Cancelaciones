"""Ajustes del adaptador de escritorio y coordenadas del flujo."""

import os
import re
from pathlib import Path

import pyautogui


pyautogui.FAILSAFE = True
pyautogui.PAUSE = 0.15

PAUSA_CAMPO = 0.4
PAUSA_PANTALLA = 2.0
TIMEOUT_APERTURA = 120

RPA_APP_EXECUTABLE = os.getenv("RPA_APP_EXECUTABLE", "").strip()
RPA_APP_LAUNCH_URL = os.getenv("RPA_APP_LAUNCH_URL", "").strip()
RPA_MODULE_CODE = os.getenv("RPA_MODULE_CODE", "").strip()


def _leer_companias() -> dict[str, int]:
    """Lee pares codigo:desplazamientos desde RPA_COMPANIES."""
    resultado = {}
    for entrada in os.getenv("RPA_COMPANIES", "").split(","):
        entrada = entrada.strip()
        if not entrada:
            continue
        try:
            codigo, desplazamientos = entrada.split(":", 1)
            desplazamientos = int(desplazamientos)
        except ValueError as exc:
            raise ValueError("RPA_COMPANIES debe usar el formato codigo:desplazamientos") from exc
        if not codigo.strip() or desplazamientos < 0:
            raise ValueError("RPA_COMPANIES requiere códigos y desplazamientos no negativos")
        resultado[codigo.strip()] = desplazamientos
    return resultado


COMPANIAS = _leer_companias()
CARPETA_CAPTURAS = Path("capturas")
SCRIPT_OCR = Path(__file__).with_name("ocr_windows.ps1")

# Ajusta estas medidas al tamaño de la ventana y la resolución de pantalla del equipo.
BARRA_DESDE_ABAJO = 80
BARRA_ALTO = 65
REF_PANTALLA = (1366, 768)
CODIGOS_X = (38, 67)
CODIGOS_Y0, CODIGOS_PASO, CODIGOS_MEDIA_ALTURA = 252, 18.57, 7
FILAS_CAUSALES = 8
CASILLA_SN = (
    float(os.getenv("CASILLA_SN_X", "0.4897")),
    float(os.getenv("CASILLA_SN_Y", "0.5625")),
)

# Mensajes que detienen el registro actual. Adapta los textos al idioma de la aplicación.
MENSAJES_BLOQUEO = (
    "YA ESTA ANULADA",
    "ENDOSOS FUTUROS",
    "NO PUEDE",
    "SINIESTRO",
    "DEBE SER MENOR",
    "DEBE SER MAYOR",
    "NO EXISTE",
    "NO PERMITE",
    "NO SE PERMITE",
    "INVALID",
    "INCORRECT",
    "SIENDO ACTUALIZADA",
    "MULTICOMPANIA",
)
TEXTOS_BARRA_ORDEN_PAGO = ("CODIGO DEL BANCO",)
TEXTOS_ORDEN_PAGO = ("ORDEN DE PAGO",)
TEXTO_ENDOSOS_FUTUROS = "ENDOSOS FUTUROS"
ENTERS_ENDOSOS_FUTUROS = 2
TEXTOS_ALERTA_OK = ("ATENCION", "FINALIZO INCORRECTAMENTE", "SIENDO ACTUALIZADA")
PATRON_ERROR = re.compile(r"\bERROR\b")
TEXTO_DEBE_DIGITAR_S = "DEBE DIGITAR S"

DIALOGOS_JAVA = {
    "advertencia de seguridad": (0.745, 0.915),
    "información de seguridad": (0.745, 0.915),
    "¿desea ejecutar esta aplicación?": (0.745, 0.915),
}
TITULOS_FORMS = tuple(
    titulo.strip().lower()
    for titulo in os.getenv("RPA_WINDOW_TITLE_KEYWORDS", "oracle,forms").split(",")
    if titulo.strip()
)
TITULOS_EXCLUIDOS = (
    "kiro", "visual studio code", "vscode", "cursor", ".py", ".md", "powershell",
    "terminal", "símbolo del sistema", "chrome", "edge", "firefox", "explorador",
)
PROCESOS_RPA_APP = {
    "jp2launcher.exe", "java.exe", "javaw.exe", "javaws.exe",
    *(p.strip().lower() for p in os.getenv("RPA_APP_PROCESS_NAMES", "").split(",") if p.strip()),
}
if RPA_APP_EXECUTABLE:
    PROCESOS_RPA_APP.add(os.path.basename(RPA_APP_EXECUTABLE).lower())

MAX_F4_COMPANIA = int(os.getenv("MAX_F4_COMPANIA", "6"))
MAX_REINTENTOS_BLOQUE = 5
TEXTOS_VENTANA_N_ENTER = ("DESEA ELIMINAR LAS OBSERVACIONES", "RESPONDA S/N")
TEXTOS_BLOQUE_DESCRIPCION = ("DE POLIZA", "CANT.COPIAS FRENTE", "COPIAS ANX")
TEXTOS_DIGITE_OPCION = ("DIGITE SU OPCION", "NUMERACION DE MODIFICACION", "IMPRESION INMEDIATA")

FLECHAS_CANALES = os.getenv("FLECHAS_CANALES", "").strip()
CAUSAL_CANCELACION = os.getenv("CAUSAL_CANCELACION", "").strip()
TIMEOUT_FACTURA = int(os.getenv("TIMEOUT_FACTURA", "60"))

SALIDA_MENU_MODIFICACIONES = "menu_modificaciones"
SALIDA_MENU_GENERAL = "menu_general"
SALIDA_REINICIAR = "reiniciar"
