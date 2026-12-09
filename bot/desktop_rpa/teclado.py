"""Teclado: solo escribe si la ventana activa es aplicacion."""

import time

import pyautogui

from .config import PAUSA_CAMPO, PROCESOS_RPA_APP
from .errores import FocoIncorrecto, _verificar_detener
from .capturas import _captura
from .ventana import _proceso_ventana_activa


def _verificar_foco() -> None:
    """Nunca teclear fuera de aplicacion: si la ventana activa no es Java, se detiene todo."""
    _verificar_detener()
    proceso = _proceso_ventana_activa()
    if proceso not in PROCESOS_RPA_APP:
        _captura("foco_incorrecto")
        raise FocoIncorrecto(
            f"La ventana activa no es aplicacion (proceso {proceso or 'desconocido'!r}). "
            "Bot detenido para no escribir en otra aplicación."
        )


def _combo(*teclas) -> None:
    _verificar_foco()
    pyautogui.hotkey(*teclas)


def _tecla(*teclas, pausa: float = PAUSA_CAMPO) -> None:
    for t in teclas:
        _verificar_foco()
        pyautogui.press(t)
    time.sleep(pausa)


def _escribir(texto: str, pausa: float = PAUSA_CAMPO) -> None:
    """Pega texto via portapapeles (evita que Oracle Forms interprete letras como atajos)."""
    import pyperclip
    _verificar_foco()
    pyperclip.copy(str(texto))
    pyautogui.hotkey("ctrl", "v")
    time.sleep(pausa)


def _campo(valor, siguiente: str = "tab") -> None:
    """Escribe valor y avanza con la tecla indicada."""
    _escribir(valor)
    _tecla(siguiente)


def _tecla_fija(caracter: str, siguiente: str = "tab") -> None:
    """Envía un carácter como pulsación física (para campos que rechazan Ctrl+V)."""
    _verificar_foco()
    pyautogui.press(caracter.lower())
    time.sleep(PAUSA_CAMPO)
    _tecla(siguiente)
