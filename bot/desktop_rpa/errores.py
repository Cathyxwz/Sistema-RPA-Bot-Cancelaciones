"""Excepciones del bot y señal de detención."""

import threading


class Erroraplicacion(Exception):
    """El sistema no permitió avanzar; hacer F4 y pasar al siguiente registro."""


class ControlTecnicoRechazado(Erroraplicacion):
    """Salió control técnico rechazado y se respondió S: se reintenta la póliza una vez."""


class DetenidoPorUsuario(Exception):
    """El operario movió el mouse a la esquina (FailSafe) o pidió detener."""


class FocoIncorrecto(DetenidoPorUsuario):
    """La ventana activa no es aplicacion; se detiene el lote completo."""


detener = threading.Event()


def _verificar_detener() -> None:
    if detener.is_set():
        raise DetenidoPorUsuario("Detenido por el usuario")
