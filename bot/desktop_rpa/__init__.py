"""Adaptador de automatización de escritorio basado en Oracle Forms.

Reglas del instructivo:
- Si el sistema no permite avanzar en algún campo → F4 y continuar con el siguiente registro.
- El flujo de cada póliza sigue exactamente la tabla de campos del instructivo.

Módulos:
  config      constantes y ajustes (pausas, textos de pantalla, coordenadas)
  errores     excepciones del bot
  capturas    capturas de pantalla de cada paso
  ventana     buscar, enfocar y cerrar la ventana objetivo
  teclado     teclas y texto (solo si la ventana activa coincide con el objetivo)
  pantalla    lectura de pantalla con OCR (barra de mensajes, textos visibles)
  poliza      procesamiento de registros de cancelación
  navegacion  abrir, login, compañía, módulo, menús y salida con F4
"""
from .config import SALIDA_MENU_GENERAL, SALIDA_MENU_MODIFICACIONES, SALIDA_REINICIAR
from .errores import ControlTecnicoRechazado, DetenidoPorUsuario, Erroraplicacion, FocoIncorrecto
from .capturas import limpiar_capturas
from .ventana import cerrar_app_destino, cerrar_app_destino_completo
from .poliza import procesar_registro
from .navegacion import (
    abortar_registro,
    abrir_aplicacion,
    abrir_modulo_cancelaciones,
    entrar_desde_menu_modificaciones,
    login,
    preparar_siguiente,
    seleccionar_compania,
    volver_a_seleccion_compania,
    volver_al_formulario,
)
