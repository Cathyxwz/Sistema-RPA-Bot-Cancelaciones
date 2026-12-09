"""Capturas de pantalla de cada paso (carpeta capturas/)."""

import logging
import time

import pyautogui

from .config import CARPETA_CAPTURAS

log = logging.getLogger("app_destino")


def _captura(nombre: str) -> None:
    CARPETA_CAPTURAS.mkdir(exist_ok=True)
    try:
        pyautogui.screenshot(str(CARPETA_CAPTURAS / f"{time.strftime('%H%M%S')}_{nombre}.png"))
    except Exception:  # noqa: BLE001
        pass


def limpiar_capturas() -> None:
    """Borra las capturas .png de ejecuciones anteriores (solo dentro de CARPETA_CAPTURAS)."""
    if not CARPETA_CAPTURAS.is_dir():
        return
    borradas = 0
    for archivo in CARPETA_CAPTURAS.glob("*.png"):
        try:
            archivo.unlink()
            borradas += 1
        except OSError:
            log.warning("No se pudo borrar la captura %s", archivo.name)
    log.info("Capturas anteriores eliminadas: %d", borradas)
