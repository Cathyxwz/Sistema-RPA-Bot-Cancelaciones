"""Lectura de pantalla con OCR de Windows: barra de mensajes y textos visibles."""

import logging
import subprocess
import tempfile
import unicodedata
from pathlib import Path

import pyautogui

from .config import BARRA_ALTO, BARRA_DESDE_ABAJO, MENSAJES_BLOQUEO, PATRON_ERROR, SCRIPT_OCR
from .errores import Erroraplicacion
from .capturas import _captura
from .ventana import _ventana_app_destino

log = logging.getLogger("app_destino")


def _es_aviso_visualiza_errores(mensaje: str) -> bool:
    """Aviso normal 'TECLA < VISUALIZA ERRORES > PERMITE VER LA TOTALIDAD DEL TEXTO DEL ERROR'.

    Sale junto con la ventana de control técnico; no es un error por sí mismo.
    """
    return "VISUALIZA" in mensaje and "TOTALIDAD" in mensaje


def _normalizar(texto: str) -> str:
    """Mayúsculas, sin tildes y con espacios simples (para comparar texto OCR)."""
    sin_tildes = unicodedata.normalize("NFKD", texto)
    sin_tildes = "".join(c for c in sin_tildes if not unicodedata.combining(c))
    return " ".join(sin_tildes.upper().split())


def _mensaje_barra() -> str:
    """Lee con OCR el mensaje de la barra inferior de aplicacion ("" si falla)."""
    def region(v):
        abajo = v.top + v.height
        return (max(v.left, 0), max(abajo - BARRA_DESDE_ABAJO, 0), v.width, BARRA_ALTO)
    texto = _ocr(region)
    if texto:
        log.debug("  Se recibió texto en la barra de mensajes")
    return texto


def _pantalla_actual() -> str:
    """Lee con OCR todo el texto visible de la ventana de aplicacion."""
    def region(v):
        return (max(v.left, 0), max(v.top, 0), v.width, v.height)
    return _ocr(region)


def _ocr(calcular_region) -> str:
    """OCR de Windows sobre una región de la ventana de aplicacion ("" si falla)."""
    try:
        v = _ventana_app_destino()
        imagen = pyautogui.screenshot(region=calcular_region(v))
        imagen = imagen.resize((imagen.width * 2, imagen.height * 2))
        return _normalizar(_ocr_imagen(imagen))
    except Erroraplicacion:
        raise
    except Exception:  # noqa: BLE001
        log.warning("  No se pudo leer la pantalla con OCR", exc_info=True)
        return ""


def _ocr_imagen(imagen) -> str:
    """OCR de Windows sobre una imagen PIL ya preparada."""
    with tempfile.TemporaryDirectory() as tmp:
        ruta = Path(tmp) / "img.png"
        imagen.save(ruta)
        salida = subprocess.run(
            ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass",
             "-File", str(SCRIPT_OCR), str(ruta)],
            capture_output=True, text=True, timeout=30,
            creationflags=subprocess.CREATE_NO_WINDOW, check=False,
        )
    return salida.stdout


def _validar_barra(paso: str) -> str:
    """Si la barra muestra un mensaje de bloqueo → Erroraplicacion (el caller hace F4).

    Devuelve el texto leído para que el caller decida el siguiente paso.
    """
    mensaje = _mensaje_barra()
    bloqueo = next((m for m in MENSAJES_BLOQUEO if m in mensaje), None)
    if not bloqueo and not _es_aviso_visualiza_errores(mensaje) and PATRON_ERROR.search(mensaje):
        bloqueo = "ERROR"
    if bloqueo:
        _captura(f"bloqueo_{paso}")
        raise Erroraplicacion(f"Error de validación en el paso {paso}: {bloqueo}")
    return mensaje


def _hay_texto(*textos: str) -> bool:
    """True si alguno de los textos aparece en la pantalla actual de aplicacion (OCR)."""
    pantalla = _pantalla_actual()
    return any(t in pantalla for t in textos)


def en_formulario_cancelacion() -> bool:
    """True si la pantalla visible contiene el campo de código de modificación."""
    # "COD.MODIF" solo existe en el formulario (el menú también dice "REHABILITACION")
    pantalla = _pantalla_actual().replace(" ", "").replace(".", "")
    return "CODMODIF" in pantalla


def en_seleccion_compania() -> bool:
    """True si se ve la pantalla de login con '* Seleccione la compania *'."""
    return "SELECCIONE LA COMPANIA" in _mensaje_barra()


def en_menu_modificaciones() -> bool:
    """True si se ve el MENU DE MODIFICACIONES con la opción ANULACION / REHABILITACION."""
    pantalla = _pantalla_actual()
    # "REHABILITACION" distingue este menú del MENU GENERAL DE EMISION, que también
    # muestra "MENU DE MODIFICACIONES" (opción 1) y la palabra "Anulacion".
    return "MENU DE MODIFICACIONES" in pantalla and "REHABILITACION" in pantalla


def _barra_es_digite_opcion(barra: str) -> bool:
    """La barra de DIGITE SU OPCION dice 'DESPLACESE PARA SELECCIONAR ... INGRESE EL NUMERO'."""
    return "SELECCIONAR" in barra and "INGRESE EL NUMERO" in barra
