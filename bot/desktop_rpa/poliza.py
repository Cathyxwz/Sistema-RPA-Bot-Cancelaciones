"""Procesamiento de un registro siguiendo la secuencia configurada de pantallas."""

import logging
import re
import time

import pyautogui

from .config import (
    CASILLA_SN,
    CAUSAL_CANCELACION,
    CODIGOS_MEDIA_ALTURA,
    CODIGOS_PASO,
    CODIGOS_X,
    CODIGOS_Y0,
    FILAS_CAUSALES,
    FLECHAS_CANALES,
    MAX_REINTENTOS_BLOQUE,
    PAUSA_CAMPO,
    PAUSA_PANTALLA,
    REF_PANTALLA,
    TEXTOS_BLOQUE_DESCRIPCION,
    TEXTOS_DIGITE_OPCION,
    TEXTOS_VENTANA_N_ENTER,
    TEXTO_DEBE_DIGITAR_S,
    TEXTOS_BARRA_ORDEN_PAGO,
    TEXTOS_ORDEN_PAGO,
    TIMEOUT_FACTURA,
)
from .errores import ControlTecnicoRechazado, Erroraplicacion
from .capturas import _captura
from .ventana import _clic_relativo, _enfocar, _ventana_app_destino
from .teclado import _campo, _combo, _escribir, _tecla, _tecla_fija, _verificar_foco
from .pantalla import (
    _barra_es_digite_opcion,
    _mensaje_barra,
    _ocr_imagen,
    _pantalla_actual,
    _validar_barra,
)

log = logging.getLogger("app_destino")


def _fecha(valor) -> str:
    """Normaliza una fecha DDMMAAAA (acepta separadores / - .)."""
    texto = "".join(c for c in str(valor or "") if c.isdigit())
    if texto and len(texto) != 8:
        raise Erroraplicacion("Fecha inválida (se espera DDMMAAAA)")
    return texto


def _fecha_anulacion(reg: dict) -> str:
    """FECHA ANULACION en DDMMAAAA para digitar en VIGENCIA (sin comparar con otras fechas)."""
    fecha = _fecha(reg.get("fecha_anulacion"))
    if not fecha:
        raise Erroraplicacion("Falta la fecha de anulación de la póliza")
    return fecha


def _rellenar_bloque_descripcion(reg: dict) -> None:
    """Vuelve a digitar DESCRIPCION, TEXTOS y COPIAS FRENTE (instructivo: puede repetirse)."""
    log.info("  Se repitió el bloque de descripción y se vuelve a digitar")
    _escribir(reg["descripcion"])                # DESCRIPCION → TAB
    _tecla("tab")
    _tecla("tab")                                 # TAB adicional (instructivo: "TAB, TAB")
    _tecla_fija(reg.get("textos") or "n")         # TEXTOS → TAB
    _tecla_fija(reg.get("copias_frente") or "1")  # CAN.COPIAS FRENTE → TAB
    time.sleep(PAUSA_PANTALLA * 2)


def _responder_s(con_clic: bool = False) -> None:
    """Borra la N de la casilla S/N, escribe S y ENTER.

    Sin clic el cursor ya está en la casilla (tras N + ENTER). Con con_clic=True se hace
    clic antes en la cajita S/N para asegurar el foco.
    """
    v = _ventana_app_destino()
    _enfocar(v)
    if con_clic:
        _verificar_foco()
        _clic_relativo(v, *CASILLA_SN)
        time.sleep(PAUSA_CAMPO)
    _verificar_foco()
    pyautogui.press("home")
    pyautogui.hotkey("shift", "end")         # selecciona lo que tenga la casilla (la N)
    pyautogui.press("backspace")             # lo borra
    pyautogui.press("delete")
    time.sleep(0.2)
    _captura("casilla_sn")
    _verificar_foco()
    pyautogui.hotkey("shift", "s")           # S mayúscula
    time.sleep(PAUSA_CAMPO)
    _tecla("enter")


def _cerrar_control_tecnico_rechazado() -> None:
    """Ventana de control técnico con 'DEBE DIGITAR S': clic en la casilla, borrar, S + ENTER.

    Se reintenta una vez si la barra sigue pidiendo S. Deja la ventana cerrada para que
    luego F4 funcione (con la ventana abierta F4 da 'TECLA INHABILITADA').
    """
    _captura("control_tecnico_rechazado")
    for intento in range(1, 4):
        con_clic = intento > 1                # 1.º solo teclado; luego clic en la cajita S/N
        log.warning("  Control técnico rechazado → borrar N, S + ENTER (intento %d%s)",
                    intento, ", con clic en la casilla" if con_clic else "")
        _responder_s(con_clic=con_clic)
        time.sleep(PAUSA_PANTALLA * 2)
        if TEXTO_DEBE_DIGITAR_S not in _mensaje_barra():
            _captura("despues_control_tecnico")
            return
    log.warning("  La barra sigue pidiendo S tras 3 intentos")


def _despues_copias_frente(reg: dict) -> None:
    """Bifurcación variable tras COPIAS FRENTE → TAB (instructivo, 3 caminos posibles):

      Rama A: sale ventana de confirmación corta → "N" + ENTER (instructivo).
      Rama B: sale un bloque nuevo → TAB, Alt+R, L (último registro), TAB. Vuelve a
              salir el bloque DESCRIPCION/TEXTOS/COPIAS: se repite el llenado. Después
              puede salir otra vez la ventana de la rama A (N + ENTER) o la rama C.
      Rama C: sale directo "DIGITE SU OPCION" sin pasar por A ni B.

    Se relee la pantalla por OCR en cada vuelta para decidir la rama, con un límite de
    reintentos para no quedar en loop si el texto no se reconoce.
    """
    _enfocar(_ventana_app_destino())
    time.sleep(PAUSA_CAMPO)
    _captura("pestana_nueva")

    for intento in range(1, MAX_REINTENTOS_BLOQUE + 1):
        mensaje = _validar_barra("copias_frente")
        pantalla = _pantalla_actual()

        if TEXTO_DEBE_DIGITAR_S in mensaje:
            # Control técnico RECHAZADO: N no sirve. Se borra la casilla, S + ENTER para
            # cerrar la ventana; la póliza no pasa de aquí → fallo, F4 y siguiente registro.
            _cerrar_control_tecnico_rechazado()
            raise ControlTecnicoRechazado("Control técnico rechazado (aplicacion exige S)")

        if _barra_es_digite_opcion(mensaje) or any(t in pantalla for t in TEXTOS_DIGITE_OPCION):
            log.info("  Salto directo a DIGITE SU OPCION (rama C)")
            return

        if any(t in pantalla for t in TEXTOS_VENTANA_N_ENTER):
            # Instructivo: en esta ventana se da "N" y ENTER (casilla ya seleccionada)
            log.info("  Ventana de confirmación (rama A): N + ENTER")
            _tecla_fija("n", siguiente="enter")
            time.sleep(PAUSA_PANTALLA * 2)
            continue

        if any(t in pantalla for t in TEXTOS_BLOQUE_DESCRIPCION):
            log.info("  Bloque nuevo (rama B): TAB, Alt+R, L (último registro), TAB")
            _tecla("tab")
            _combo("alt", "r")
            time.sleep(PAUSA_CAMPO)
            _tecla("l")
            _tecla("tab")
            time.sleep(PAUSA_PANTALLA)
            _captura(f"bloque_repetido_{intento}")
            barra2 = _validar_barra("bloque_repetido")
            if _barra_es_digite_opcion(barra2):
                log.info("  Después de Alt+R, L, TAB ya está en DIGITE SU OPCION")
                return
            _rellenar_bloque_descripcion(reg)    # punto 12
            continue

        # Pantalla no identificada: dar un TAB/ENTER por defecto como hace el instructivo
        # ("Me lleva a esta pantalla... Y ENTER O TAB") y reintentar la lectura.
        log.warning("  Pantalla no reconocida tras COPIAS FRENTE (intento %d)", intento)
        _tecla("enter")
        time.sleep(PAUSA_PANTALLA)

    raise Erroraplicacion("No se pudo identificar la pantalla tras COPIAS FRENTE "
                        f"(se agotaron {MAX_REINTENTOS_BLOQUE} intentos)")


def _leer_codigos_causales(pantalla) -> tuple[list[str], int]:
    """Lee la columna "Codigo" de una captura de pantalla completa.

    Devuelve (códigos leídos por OCR, casillas con texto contadas por píxeles).
    La casilla resaltada (fondo azul, letra blanca) se invierte antes del OCR.
    """
    from PIL import Image, ImageOps
    gris = pantalla.convert("L")
    fx, fy = gris.width / REF_PANTALLA[0], gris.height / REF_PANTALLA[1]
    x0, x1 = int(CODIGOS_X[0] * fx), int(CODIGOS_X[1] * fx)
    alto = int(2 * CODIGOS_MEDIA_ALTURA * fy)
    separacion = alto
    columna = Image.new("L", (x1 - x0 + 20, FILAS_CAUSALES * (alto + separacion) + 20), 255)
    con_texto = 0
    for i in range(FILAS_CAUSALES):
        cy = (CODIGOS_Y0 + i * CODIGOS_PASO) * fy
        celda = gris.crop((x0, int(cy - alto / 2), x1, int(cy + alto / 2)))
        pixeles = list(celda.getdata())
        if sum(pixeles) / len(pixeles) < 150:          # casilla resaltada
            celda = ImageOps.invert(celda)
            pixeles = list(celda.getdata())
        if sum(1 for p in pixeles if p < 100) > 5:     # tiene números
            con_texto += 1
        columna.paste(celda, (10, 10 + i * (alto + separacion)))
    columna = columna.resize((columna.width * 4, columna.height * 4), Image.LANCZOS)
    return re.findall(r"\d+", _ocr_imagen(columna)), con_texto


def _flechas_hasta_causal() -> int:
    """Flechas abajo desde la primera fila hasta el código configurado.

    Solo se confía en la lectura si el OCR leyó tantos códigos como casillas con texto
    hay y el código aparece una vez. Si no, se usa FLECHAS_CANALES.
    """
    _verificar_foco()
    if CAUSAL_CANCELACION:
        codigos, con_texto = _leer_codigos_causales(pyautogui.screenshot())
        log.info("  Lectura de códigos: %d valores en %d casillas", len(codigos), con_texto)
        if len(codigos) == con_texto and codigos.count(CAUSAL_CANCELACION) == 1:
            return codigos.index(CAUSAL_CANCELACION)
        log.warning("  No se ubicó el código configurado con certeza")
    if not FLECHAS_CANALES:
        raise Erroraplicacion("Configura CAUSAL_CANCELACION o FLECHAS_CANALES")
    return int(FLECHAS_CANALES)


def _salir_si_orden_de_pago(barra: str) -> bool:
    """Pantalla de orden de pago; se configura mediante los textos de estado.

    No se llena: F4, N + ENTER. Con eso el registro queda procesado y la aplicación
    deja el MENU DE MODIFICACIONES. Devuelve True si salió la pestaña.
    """
    if not any(t in barra for t in TEXTOS_BARRA_ORDEN_PAGO) \
            and not any(t in _pantalla_actual() for t in TEXTOS_ORDEN_PAGO):
        return False
    log.info("  Pantalla de orden de pago → F4, N + ENTER")
    _captura("orden_de_pago")
    _tecla("f4", pausa=PAUSA_PANTALLA)
    _tecla_fija("n", siguiente="enter")
    time.sleep(PAUSA_PANTALLA)
    _captura("despues_orden_de_pago")
    return True


def _esperar_fin_factura() -> None:
    """Espera a que desaparezca 'GENERANDO FACTURA' antes de responder IMPRESION INMEDIATA."""
    limite = time.time() + TIMEOUT_FACTURA
    while time.time() < limite:
        if "GENERANDO FACTURA" not in _pantalla_actual():
            return
        log.info("  Generando factura… esperando")
        time.sleep(PAUSA_PANTALLA)
    raise Erroraplicacion(f"'GENERANDO FACTURA' no terminó en {TIMEOUT_FACTURA} s")


def _valor_entero(valor) -> str:
    """VALOR de la plantilla → entero sin puntos, comas ni decimales (redondeo estándar).

    Acepta "2961166.98", "2.961.166,98", "2,961,166.98", "$ 2961166" → "2961167" / "2961166".
    """
    from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
    texto = "".join(c for c in str(valor or "") if c.isdigit() or c in ".,")
    if not any(c.isdigit() for c in texto):
        raise Erroraplicacion("Tipo de cobro EX sin VALOR válido")
    ult_punto, ult_coma = texto.rfind("."), texto.rfind(",")
    sep = max(ult_punto, ult_coma)
    decimales = texto[sep + 1:] if sep >= 0 else ""
    # Es separador decimal si es el último de los dos tipos, o si aparece una sola vez con 1-2 dígitos detrás
    if sep >= 0 and ((ult_punto >= 0 and ult_coma >= 0)
                     or (texto.count(texto[sep]) == 1 and 1 <= len(decimales) <= 2)):
        entero = "".join(c for c in texto[:sep] if c.isdigit()) or "0"
        numero = f"{entero}.{decimales}"
    else:
        numero = "".join(c for c in texto if c.isdigit())
    try:
        return str(Decimal(numero).quantize(Decimal("1"), rounding=ROUND_HALF_UP))
    except InvalidOperation as exc:
        raise Erroraplicacion("Tipo de cobro EX sin VALOR válido") from exc


def _pro_esc_ex(reg: dict) -> None:
    """PRO/ESC para tipo de cobro EX (instructivo ajustado):

      PRO/ESC          I          TAB
      IMPORTE A ANULAR VALOR      (sin ENTER, sin decimales) → SHIFT+TAB
      PRO/ESC          P          TAB  → sigue el flujo normal (punto 11 / DESCRIPCION)
    """
    importe = _valor_entero(reg.get("valor"))   # se valida antes de tocar aplicacion
    log.info("  PRO/ESC (cobro EX): I → importe → P")
    _tecla_fija("i")                             # PRO/ESC (I) → TAB
    time.sleep(PAUSA_PANTALLA)
    _captura("ex_despues_i")
    barra = _validar_barra("pro_esc_ex")
    if "DESCRIPCION DEL ENDOSO" in barra:
        raise Erroraplicacion("Cobro EX: tras I aplicacion pide DESCRIPCION, no el importe a anular")
    if "IMPORTE" not in barra:
        log.warning("  Cobro EX: la barra no menciona IMPORTE; se digita el valor igual")
    _escribir(importe)                           # IMPORTE A ANULAR (sin ENTER)
    _captura("ex_importe")
    _combo("shift", "tab")                       # vuelve a PRO/ESC
    time.sleep(PAUSA_CAMPO)
    # Se borra la I que quedó en PRO/ESC antes de poner P
    _tecla("end")
    _tecla("backspace", "backspace", pausa=PAUSA_CAMPO)
    _captura("ex_pro_esc_vacio")
    log.info("  PRO/ESC (cobro EX): P")
    _tecla_fija("p")                             # PRO/ESC (P) → TAB


def procesar_registro(reg: dict) -> None:
    """Paso 3: digita los datos de la póliza en el orden de la tabla del instructivo.

      CAMPO                     DATO                 COMANDO SIGUIENTE
      PRODUCTO                  archivo              TAB
      NRO.POLIZA                archivo              TAB
      COD.MODIF                 archivo              TAB
      SUB_CODIGO                archivo              TAB
      NRO.PER                   (ya lo trae el sistema) TAB
      ANULA POR REEMPLAZO       N                    TAB
      VIGENCIA                  fecha anulación      TAB
      PRO/ESC                   P (EX: I + importe)  TAB   (se omite si la barra pide DESCRIPCION)
      DESCRIPCION               archivo              TAB
      DE POLIZA                 archivo (opcional)   TAB
      TEXTOS                    archivo (def. N)     TAB
      COPIAS FRENTE             archivo (def. 1)     TAB
      [bifurcación variable: ver _despues_copias_frente — rama A/B/C]
      DIGITE SU OPCION          1                    TAB
      Canales por tipo de mov.  2 flechas abajo      Ctrl+S
      IMPRESION INMEDIATA ?     N                    ENTER  (tras "GENERANDO FACTURA")
      Pantalla final            —                    ENTER (vuelve al formulario)

    Al terminar aplicacion deja el formulario listo para la siguiente póliza.
    Si el sistema bloquea → Erroraplicacion (el caller hace F4 y sigue con la siguiente).
    """
    try:
        log.info("  Datos de póliza")
        _captura("inicio")
        _campo(reg["producto"])                      # PRODUCTO → TAB
        _campo(reg["nro_poliza"])                    # NRO.POLIZA → TAB
        _campo(reg["cod_modif"])                     # COD.MODIF → TAB
        _campo(reg["sub_codigo"])                    # SUB_CODIGO → TAB
        _tecla("tab")                                # NRO.PER (ya lo trae el sistema) → TAB
        _validar_barra("datos_poliza")               # ej. póliza inexistente → F4
        _tecla_fija("n")                             # ANULA POR REEMPLAZO (N) → TAB
        fecha = _fecha_anulacion(reg)
        log.info("  Fecha de vigencia ingresada")
        _campo(fecha)                                # VIGENCIA (fecha de anulación) → TAB
        time.sleep(PAUSA_PANTALLA)
        _captura("despues_vigencia")
        mensaje = _validar_barra("vigencia")         # ej. "* LA POLIZA YA ESTA ANULADA *"

        # PRO/ESC lo decide la pantalla: si aplicacion ya pide DESCRIPCION, no hay PRO/ESC.
        if "DESCRIPCION DEL ENDOSO" in mensaje:
            log.info("  aplicacion pide DESCRIPCION → sin PRO/ESC")
        else:
            if (reg.get("tipo_cobro") or "").upper() == "EX":
                _pro_esc_ex(reg)                     # I → TAB → importe → Shift+TAB → P → TAB
            else:
                log.info("  PRO/ESC: P")
                _tecla_fija("p")                     # PRO/ESC (P) → TAB
            time.sleep(PAUSA_PANTALLA)
            _captura("despues_pro_esc")
            barra_pro = _validar_barra("pro_esc")
            # Punto 11: se abre la pestaña "PRESIONE PROXIMO CAMPO PARA CONTINUAR"
            # → TAB, Alt+R, L (último registro), TAB → queda en DESCRIPCION (punto 12).
            if "PROXIMO CAMPO" in barra_pro or "PRESIONE" in barra_pro:
                log.info("  Punto 11 (pestaña nueva): TAB, Alt+R, L, TAB")
                _tecla("tab")
                _combo("alt", "r")
                time.sleep(PAUSA_CAMPO)
                _tecla("l")
                _tecla("tab")
                time.sleep(PAUSA_PANTALLA)
                _captura("despues_punto11")
                _validar_barra("punto11")

        log.info("  Descripción, de póliza, textos y copias")
        _escribir(reg["descripcion"])                # DESCRIPCION → TAB
        _tecla("tab")
        if reg.get("de_poliza"):                     # DE POLIZA → TAB
            _escribir(reg["de_poliza"])
        _tecla("tab")
        _tecla_fija(reg.get("textos") or "n")        # TEXTOS → TAB
        _tecla_fija(reg.get("copias_frente") or "1") # COPIAS FRENTE → TAB
        time.sleep(PAUSA_PANTALLA * 2)               # la pestaña nueva tarda en cargar

        _despues_copias_frente(reg)                  # bifurcación variable (rama A/B/C)

        _captura("digite_opcion")
        log.info("  Digite su opción: 1")
        _tecla_fija("1")                             # DIGITE SU OPCION → TAB
        time.sleep(PAUSA_PANTALLA * 2)

        _captura("canales")
        flechas = _flechas_hasta_causal()
        log.info("  Causales por tipo de movimiento: %d flecha(s) abajo hasta %s + Ctrl+S",
                 flechas, CAUSAL_CANCELACION)
        for _ in range(flechas):
            _tecla("down")
        _captura("antes_guardar")
        _combo("ctrl", "s")                          # Ctrl+S
        time.sleep(PAUSA_PANTALLA * 2)
        barra_guardar = _validar_barra("guardar")
        if _salir_si_orden_de_pago(barra_guardar):    # GENERA ORDEN DE PAGO → F4, N + ENTER
            return                                    # ya quedó cancelada (no hay IMPRESION INMEDIATA)

        _captura("finalizar")
        _esperar_fin_factura()                       # "GENERANDO FACTURA" debe terminar
        _captura("impresion_inmediata")
        log.info("  IMPRESION INMEDIATA: N + ENTER, luego ENTER (vuelve al formulario)")
        _tecla_fija("n", siguiente="enter")          # IMPRESION INMEDIATA ? (S/N) → N + ENTER
        time.sleep(PAUSA_PANTALLA)
        _captura("pantalla_final")
        _tecla("enter")                              # ENTER de nuevo → formulario para la siguiente
        time.sleep(PAUSA_PANTALLA * 2)
        _captura("fin_registro")

    except KeyError as exc:
        raise Erroraplicacion(f"Falta campo en el registro: {exc}") from exc
