"""Ventanas de Windows: buscar, enfocar, hacer clic y cerrar aplicacion."""

import logging
import ctypes
import os
import subprocess
import time

import pyautogui
import pygetwindow as gw

from .config import RPA_APP_EXECUTABLE, TITULOS_EXCLUIDOS, TITULOS_FORMS
from .errores import Erroraplicacion, _verificar_detener

log = logging.getLogger("app_destino")


def _proceso_ventana_activa() -> str:
    """Nombre del ejecutable dueño de la ventana en primer plano (ej. 'jp2launcher.exe')."""
    user32 = ctypes.windll.user32
    kernel32 = ctypes.windll.kernel32
    pid = ctypes.c_ulong()
    user32.GetWindowThreadProcessId(user32.GetForegroundWindow(), ctypes.byref(pid))
    handle = kernel32.OpenProcess(0x1000, False, pid.value)  # PROCESS_QUERY_LIMITED_INFORMATION
    if not handle:
        return ""
    try:
        buf = ctypes.create_unicode_buffer(520)
        size = ctypes.c_ulong(len(buf))
        if not kernel32.QueryFullProcessImageNameW(handle, 0, buf, ctypes.byref(size)):
            return ""
        return os.path.basename(buf.value).lower()
    finally:
        kernel32.CloseHandle(handle)


def _es_ventana_forms(w, claves=TITULOS_FORMS) -> bool:
    t = w.title.strip().lower()
    if any(x in t for x in TITULOS_EXCLUIDOS):
        return False
    return any(p in t for p in claves) and w.width > 300


def _ventanas_visibles() -> list:
    return [w for w in gw.getAllWindows() if w.title.strip() and w.visible]


def _enfocar(ventana) -> None:
    user32 = ctypes.windll.user32
    hwnd = ventana._hWnd
    if user32.GetForegroundWindow() == hwnd:
        return
    try:
        if ventana.isMinimized:
            ventana.restore()
        hilo_actual = ctypes.windll.kernel32.GetCurrentThreadId()
        hilo_frente = user32.GetWindowThreadProcessId(user32.GetForegroundWindow(), None)
        user32.AttachThreadInput(hilo_actual, hilo_frente, True)
        try:
            user32.BringWindowToTop(hwnd)
            user32.SetForegroundWindow(hwnd)
        finally:
            user32.AttachThreadInput(hilo_actual, hilo_frente, False)
    except Exception:  # noqa: BLE001
        log.warning("No se pudo enfocar la ventana de destino")
    time.sleep(0.5)


def _clic_relativo(ventana, rx: float, ry: float) -> None:
    x = ventana.left + int(ventana.width * rx)
    y = ventana.top + int(ventana.height * ry)
    pyautogui.click(x, y)


def _ventana_app_destino() -> object:
    """Busca una ventana coincidente con RPA_WINDOW_TITLE_KEYWORDS."""
    for _ in range(30):
        _verificar_detener()
        for w in _ventanas_visibles():
            if _es_ventana_forms(w):
                return w
        time.sleep(1)
    raise Erroraplicacion("No se encontró una ventana con RPA_WINDOW_TITLE_KEYWORDS")


def cerrar_app_destino() -> None:
    subprocess.run(["taskkill", "/F", "/IM", "jp2launcher.exe"],
                   capture_output=True, check=False)


def cerrar_app_destino_completo() -> None:
    """Fin del lote: cierra los procesos del lanzador configurado."""
    procesos = {"jp2launcher.exe", "javaws.exe"}
    if RPA_APP_EXECUTABLE:
        procesos.add(os.path.basename(RPA_APP_EXECUTABLE))
    for proceso in procesos:
        subprocess.run(["taskkill", "/F", "/T", "/IM", proceso],
                       capture_output=True, check=False)
