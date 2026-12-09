"""Navegación en aplicacion: abrir, login, compañía, módulo, menús y salida con F4."""

import logging
import os
import subprocess
import time

import pygetwindow as gw

from .config import (
    COMPANIAS,
    DIALOGOS_JAVA,
    ENTERS_ENDOSOS_FUTUROS,
    MAX_F4_COMPANIA,
    PAUSA_PANTALLA,
    RPA_APP_EXECUTABLE,
    RPA_APP_LAUNCH_URL,
    RPA_MODULE_CODE,
    SALIDA_MENU_GENERAL,
    SALIDA_MENU_MODIFICACIONES,
    SALIDA_REINICIAR,
    TEXTOS_ALERTA_OK,
    TEXTO_ENDOSOS_FUTUROS,
    TIMEOUT_APERTURA,
)
from .errores import Erroraplicacion, _verificar_detener
from .capturas import _captura
from .ventana import (
    _clic_relativo,
    _enfocar,
    _es_ventana_forms,
    _ventana_app_destino,
    _ventanas_visibles,
)
from .teclado import _campo, _combo, _escribir, _tecla
from .pantalla import (
    _hay_texto,
    _mensaje_barra,
    _pantalla_actual,
    en_formulario_cancelacion,
    en_menu_modificaciones,
    en_seleccion_compania,
)
from .poliza import _cerrar_control_tecnico_rechazado

log = logging.getLogger("app_destino")


def abrir_aplicacion() -> object:
    """Paso 1a: abre aplicacion (si no está abierto) y espera la pantalla de login."""
    # Si ya hay una ventana de aplicacion, devolverla sin abrir otra
    for w in _ventanas_visibles():
        if _es_ventana_forms(w):
            log.info("La aplicación ya está abierta; se reutiliza la sesión")
            _enfocar(w)
            return w

    # Abrir desde cero
    if RPA_APP_EXECUTABLE and os.path.isfile(RPA_APP_EXECUTABLE):
        log.info("Abriendo el ejecutable configurado")
        subprocess.Popen([RPA_APP_EXECUTABLE])
    elif RPA_APP_LAUNCH_URL:
        log.info("Abriendo el enlace configurado")
        os.startfile(RPA_APP_LAUNCH_URL)
    else:
        raise Erroraplicacion(
            "Configura RPA_APP_EXECUTABLE o RPA_APP_LAUNCH_URL antes de iniciar"
        )

    previas = {w._hWnd for w in gw.getAllWindows()}
    inicio = time.time()
    atendidas: dict[int, int] = {}

    while time.time() - inicio < TIMEOUT_APERTURA:
        _verificar_detener()
        for w in _ventanas_visibles():
            if w._hWnd in previas:
                continue
            titulo = w.title.strip().lower()
            boton = next((p for k, p in DIALOGOS_JAVA.items() if k in titulo), None)
            if boton:
                if atendidas.get(w._hWnd, 0) >= 3:
                    continue
                atendidas[w._hWnd] = atendidas.get(w._hWnd, 0) + 1
                log.info("Aceptando el diálogo de inicio")
                try:
                    _enfocar(w)
                    _captura("dialogo")
                    _clic_relativo(w, *boton)
                except gw.PyGetWindowException:
                    # El diálogo se cerró antes del clic: se sigue esperando
                    log.info("El diálogo ya se cerró")
                time.sleep(2)
            elif _es_ventana_forms(w):
                log.info("Pantalla de inicio detectada")
                time.sleep(PAUSA_PANTALLA * 3)
                _enfocar(w)
                _captura("login")
                return w
            elif w._hWnd not in atendidas:
                atendidas[w._hWnd] = 0
                log.info("Ventana nueva no reconocida")
                _captura("desconocida")
        time.sleep(1)

    _captura("timeout")
    raise Erroraplicacion("La aplicación no apareció a tiempo")


def login(ventana, usuario: str, clave: str, base_datos: str) -> None:
    """Paso 1b: USERNAME → TAB, PASSWORD → TAB, DATABASE → CONNECT (Enter)."""
    log.info("Iniciando sesión")
    _enfocar(ventana)
    _clic_relativo(ventana, 0.5, 0.5)
    time.sleep(1)
    _campo(usuario)
    _campo(clave)
    _escribir(base_datos)
    _tecla("enter", pausa=PAUSA_PANTALLA * 3)
    _captura("despues_login")


def seleccionar_compania(cia: str, desde_f4: bool = False) -> None:
    """Paso 1c: flecha abajo N veces + Enter para seleccionar la compañía."""
    if not COMPANIAS:
        raise ValueError("Configura RPA_COMPANIES con los códigos y posiciones de selección")
    if cia not in COMPANIAS:
        raise ValueError(f"Código no configurado en RPA_COMPANIES: {cia}")
    log.info("Seleccionando el código de organización configurado")
    _enfocar(_ventana_app_destino())
    if desde_f4:
        # Al volver con F4 la lista puede quedar en la compañía anterior:
        # se sube al inicio de la lista antes de bajar N posiciones.
        for _ in range(max(COMPANIAS.values()) + 2):
            _tecla("up", pausa=0.2)
    for _ in range(COMPANIAS[cia]):
        _tecla("down")
    _captura(f"compania_{cia}")
    _tecla("enter", pausa=PAUSA_PANTALLA * 2)
    _captura("menu_principal")


def volver_a_seleccion_compania() -> bool:
    """Cambio de compañía: F4 hasta volver a la pantalla 'Seleccione la compania'.

    Devuelve False si no se llegó tras MAX_F4_COMPANIA intentos.
    """
    log.info("Cambio de compañía → F4 hasta volver a 'Seleccione la compania'")
    _enfocar(_ventana_app_destino())
    for intento in range(1, MAX_F4_COMPANIA + 1):
        _tecla("f4", pausa=PAUSA_PANTALLA * 2)
        _captura(f"f4_compania_{intento}")
        if en_seleccion_compania():
            log.info("  Pantalla de selección de compañía tras %d F4", intento)
            return True
    log.warning("  No se llegó a 'Seleccione la compania' con %d F4", MAX_F4_COMPANIA)
    return False


def abrir_modulo_cancelaciones() -> None:
    """Paso 2: abre el módulo configurado en la aplicación."""
    if not RPA_MODULE_CODE:
        raise ValueError("Configura RPA_MODULE_CODE antes de iniciar")
    log.info("Abriendo el módulo configurado")
    _enfocar(_ventana_app_destino())
    _combo("shift", "ctrl", "f3")
    time.sleep(PAUSA_PANTALLA)
    _captura("dialogo_programa")
    _escribir(RPA_MODULE_CODE)
    _tecla("enter", pausa=PAUSA_PANTALLA * 3)
    _captura("modulo")


def abortar_registro() -> str:
    """Instructivo: si no avanza → F4 y seguir con el siguiente registro.

    Primer F4: si sale el MENU DE MODIFICACIONES (opción 2 ANULACION / REHABILITACION
    ya seleccionada) se queda ahí; con ENTER se vuelve al formulario si la siguiente
    póliza es de la misma compañía. Si no sale ese menú, F4 hasta el MENU GENERAL.
    Devuelve una de las constantes SALIDA_*.
    """
    log.warning("  Abortando con F4 — se sigue con el siguiente registro")
    try:
        _enfocar(_ventana_app_destino())
    except Erroraplicacion:
        log.warning("  La aplicación no está abierta: se reiniciará la sesión")
        return SALIDA_REINICIAR
    # Con la ventana de control técnico abierta F4 da "TECLA INHABILITADA": cerrarla antes.
    if "DESEA ELIMINAR LAS OBSERVACIONES" in _pantalla_actual():
        _cerrar_control_tecnico_rechazado()
    # Ventana "Forms" de ENDOSOS FUTUROS: sale 2 veces seguidas y F4 no la cierra → ENTER, ENTER.
    if TEXTO_ENDOSOS_FUTUROS in _mensaje_barra():
        log.info("  Ventana 'ENDOSOS FUTUROS' → ENTER x%d antes del F4", ENTERS_ENDOSOS_FUTUROS)
        for _ in range(ENTERS_ENDOSOS_FUTUROS):
            _tecla("enter", pausa=PAUSA_PANTALLA)
        _captura("despues_endosos_futuros")
    for intento in range(1, MAX_F4_COMPANIA + 1):
        _cerrar_alertas_ok()                    # ventana "Forms" con OK → ENTER antes del F4
        _tecla("f4", pausa=PAUSA_PANTALLA * 2)  # si el foco no es aplicacion, lanza FocoIncorrecto
        _captura(f"despues_f4_{intento}")
        if intento == 1 and en_menu_modificaciones():
            log.info("  MENU DE MODIFICACIONES tras 1 F4")
            return SALIDA_MENU_MODIFICACIONES
        if _hay_texto("MENU GENERAL DEL SISTEMA"):
            log.info("  En el MENU GENERAL tras %d F4", intento)
            return SALIDA_MENU_GENERAL
        if en_seleccion_compania():
            log.warning("  F4 llegó hasta 'Seleccione la compania' → se reinicia la sesión")
            return SALIDA_REINICIAR
    log.warning("  No se llegó al MENU GENERAL con %d F4 → se reinicia la sesión", MAX_F4_COMPANIA)
    return SALIDA_REINICIAR


def _cerrar_alertas_ok(max_alertas: int = 3) -> None:
    """Cierra con ENTER las ventanas "Forms" con botón OK (ej. 'ATENCION - LA POLIZA
    INDICADA FINALIZO INCORRECTAMENTE...', 'LA POLIZA ESTA SIENDO ACTUALIZADA POR...').
    Pueden salir varias seguidas."""
    for _ in range(max_alertas):
        mensaje = _mensaje_barra()
        if not any(t in mensaje for t in TEXTOS_ALERTA_OK):
            return
        log.info("  Ventana de aviso con OK → ENTER")
        _tecla("enter", pausa=PAUSA_PANTALLA)
        _captura("despues_alerta_ok")


def volver_al_formulario(cia: str) -> None:
    """Tras la confirmación técnica: volver al formulario de cancelación,
    esté en la pantalla que esté, para volver a digitar la misma póliza."""
    _enfocar(_ventana_app_destino())
    time.sleep(PAUSA_PANTALLA)
    if en_formulario_cancelacion():
        log.info("  Tras el S quedó en el formulario de cancelación")
        return
    if en_menu_modificaciones():
        entrar_desde_menu_modificaciones()
        return
    if en_seleccion_compania():
        log.info("  Tras el S quedó en 'Seleccione la compania'")
        seleccionar_compania(cia, desde_f4=True)
        abrir_modulo_cancelaciones()
        return
    log.info("  No se ve el formulario → se abre el módulo configurado")
    abrir_modulo_cancelaciones()
    if not en_formulario_cancelacion():
        raise Erroraplicacion("No se pudo volver al formulario tras el control técnico")


def entrar_desde_menu_modificaciones() -> None:
    """El menú de modificaciones abre el formulario al pulsar ENTER.

    Si tras el ENTER no se ve el formulario, se abre el módulo como en la guía.
    """
    log.info("  ENTER en MENU DE MODIFICACIONES (opción 2) → formulario de cancelación")
    _enfocar(_ventana_app_destino())
    _tecla("enter", pausa=PAUSA_PANTALLA * 3)
    _captura("formulario_desde_menu_modif")
    if en_formulario_cancelacion():
        log.info("  Formulario de cancelación listo para la siguiente póliza")
        return
    log.warning("  ENTER no abrió el formulario → se abre el módulo configurado")
    abrir_modulo_cancelaciones()


def preparar_siguiente() -> None:
    """Deja el formulario de cancelación listo para el siguiente registro.

    Tras finalizar (N + TAB) o F4, aplicacion reinicia el formulario. Si en cambio quedó
    en otra pantalla (menú), se vuelve a abrir el módulo.
    """
    _enfocar(_ventana_app_destino())
    if en_formulario_cancelacion():
        log.info("  Formulario de cancelación listo para la siguiente póliza")
        return
    if en_menu_modificaciones():
        # Misma compañía y quedó el MENU DE MODIFICACIONES (opción 2) → ENTER al formulario
        entrar_desde_menu_modificaciones()
        return
    log.warning("  No se ve el formulario de cancelación → se abre de nuevo el módulo")
    abrir_modulo_cancelaciones()
