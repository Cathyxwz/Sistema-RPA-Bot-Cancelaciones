"""RPA de escritorio para procesar registros de cancelación.

Modos:
  Google Sheets (si APPSCRIPT_URL está configurada):
      python -m bot.main --dry-run       # lista pendientes sin abrir la aplicación
      python -m bot.main --limite 5      # lotes de 5 pólizas (por defecto 8000)
      python -m bot.main                 # procesa todo, lote por lote

  Plantilla CSV (EJECUTAR_BOT_API.bat la usa si no hay APPSCRIPT_URL):
      python -m bot.main --prueba-csv "plantilla/PLANTILLA_CANCELACIONES_BOT.csv"
"""
import argparse
import csv
import logging
import os
import re
import sys
import time
import unicodedata
from datetime import datetime
from pathlib import Path

import pyautogui
from dotenv import load_dotenv

load_dotenv(override=True)

from bot import desktop_rpa as app_destino

log = logging.getLogger("main")


def _requerido(nombre: str) -> str:
    valor = os.getenv(nombre)
    if not valor:
        sys.exit(f"Falta '{nombre}' en el .env")
    return valor


def _configurar_log() -> None:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)-7s %(name)s %(message)s",
        handlers=[
            logging.StreamHandler(),
            logging.FileHandler("bot.log", encoding="utf-8"),
        ],
    )


# ------------------------------------------------------------------ plantilla CSV
# Encabezados de la plantilla (separador ";"). Se comparan sin tildes, mayúsculas,
# puntos ni espacios de más: "NRO POLIZA" = "NRO.POLIZA", "COD.MODIF" = "COD MODIF".
# campo del bot: (obligatoria, nombres aceptados)
COLUMNAS_CSV = {
    "compania":            (True,  ("CIA",)),
    "producto":            (True,  ("PRODUCTO",)),
    "nro_poliza":          (True,  ("NRO POLIZA",)),
    "cod_modif":           (True,  ("COD MODIF",)),
    "sub_codigo":          (True,  ("SUB CODIGO",)),
    "descripcion":         (True,  ("DESCRIPCION",)),
    "fecha_anulacion":     (True,  ("FECHA ANULACION",)),   # también es la fecha de factura
    "tipo_cobro":          (True,  ("TIPO COBRO FINAL", "TIPO DE COBRO FINAL",
                                    "TIPO DE COBRO", "TIPO COBRO")),
    "valor":               (True,  ("VALOR",)),
    "fecha_inicio_poliza": (False, ("FECHA INICIO POLIZA", "FECHA INICIO DE VIGENCIA")),
    "de_poliza":           (False, ("DE POLIZA",)),
    "textos":              (False, ("TEXTOS",)),
    "copias_frente":       (False, ("COPIAS FRENTE",)),
}
# Columnas que escribe el bot (si no están en la plantilla se agregan al final)
COLUMNAS_RESULTADO_CSV = {
    "estado":            ("ESTADO",),
    "observacion":       ("OBSERVACION BOT", "OBSERVACIONES BOT"),
    "fecha_cancelacion": ("FECHA DE CANCELACION", "FECHA CANCELACION"),
}
# Filas con estos estados ya se procesaron: no se vuelven a intentar
ESTADOS_TERMINADOS = {"CANCELADA", "INTENTO FALLIDO"}


def _clave_columna(texto: str | None) -> str:
    """'Nro.Póliza ' → 'NRO POLIZA' (para comparar encabezados y estados)."""
    t = unicodedata.normalize("NFKD", (texto or "").replace("\ufeff", ""))
    t = "".join(c for c in t if not unicodedata.combining(c))
    return " ".join(t.upper().replace(".", " ").replace("_", " ").split())


class PlantillaCsv:
    """Plantilla CSV: lee las pólizas y escribe en el mismo archivo el ESTADO,
    la OBSERVACION BOT y la FECHA DE CANCELACION de cada una."""

    def __init__(self, ruta: str):
        self.ruta = Path(ruta)
        with open(self.ruta, encoding="utf-8-sig", newline="") as f:   # acepta CSV UTF-8 de Excel
            lector = csv.DictReader(f, delimiter=";")
            self.columnas = [c for c in (lector.fieldnames or []) if c is not None]
            self.filas = list(lector)
        if not self.columnas:
            raise ValueError("la plantilla está vacía (falta la fila de encabezados)")
        self._origen = {campo: self._buscar(nombres)
                        for campo, (_, nombres) in COLUMNAS_CSV.items()}
        faltan = [nombres[0] for campo, (obligatoria, nombres) in COLUMNAS_CSV.items()
                  if obligatoria and not self._origen[campo]]
        if faltan:
            raise ValueError("faltan las columnas " + ", ".join(faltan)
                             + " (revise que el separador sea ';')")
        self._salida = {}
        for campo, nombres in COLUMNAS_RESULTADO_CSV.items():
            existentes = self._buscar(nombres)
            if not existentes:
                self.columnas.append(nombres[0])
            self._salida[campo] = existentes[0] if existentes else nombres[0]

    def _buscar(self, nombres) -> list[str]:
        claves = {_clave_columna(n) for n in nombres}
        return [c for c in self.columnas if _clave_columna(c) in claves]

    def registros(self) -> tuple[list[dict], list[tuple[int, str]]]:
        """(pólizas a procesar, [(fila, estado)] de las que ya estaban terminadas)."""
        registros, terminadas = [], []
        for i, fila in enumerate(self.filas):
            if not any((v or "").strip() for k, v in fila.items() if isinstance(v, str)):
                continue                                     # fila vacía
            numero = i + 2                                   # fila 1 = encabezados
            estado = (fila.get(self._salida["estado"]) or "").strip()
            if _clave_columna(estado) in ESTADOS_TERMINADOS:
                terminadas.append((numero, estado))
                continue
            reg = {"fila": numero}
            for campo, columnas in self._origen.items():
                reg[campo] = next((fila[c].strip() for c in columnas if (fila.get(c) or "").strip()), "")
            reg["fecha_inicio_vigencia"] = reg["fecha_inicio_poliza"]   # son la misma fecha
            reg["fecha_vigencia_factura"] = reg["fecha_anulacion"]      # son la misma fecha
            reg["tipo_cobro"] = reg["tipo_cobro"].upper()
            registros.append(reg)
        return registros, terminadas

    def marcar(self, numero_fila: int, estado: str, observacion: str = "", fecha: str = "") -> None:
        """Escribe el resultado de una póliza y guarda el archivo enseguida."""
        fila = self.filas[numero_fila - 2]
        fila[self._salida["estado"]] = estado
        fila[self._salida["observacion"]] = observacion
        fila[self._salida["fecha_cancelacion"]] = fecha
        self.guardar()

    def guardar(self) -> bool:
        """Reescribe la plantilla (vía archivo temporal). False si no se pudo, ej. abierta en Excel."""
        temporal = self.ruta.with_name(self.ruta.name + ".tmp")
        try:
            with open(temporal, "w", encoding="utf-8-sig", newline="") as f:
                escritor = csv.DictWriter(f, fieldnames=self.columnas, delimiter=";",
                                          extrasaction="ignore")
                escritor.writeheader()
                escritor.writerows(self.filas)
            os.replace(temporal, self.ruta)
            return True
        except OSError as exc:
            log.error("No se pudo guardar la plantilla %s (%s). ¿Está abierta en Excel? "
                      "Se reintenta al final", self.ruta.name, exc)
            try:
                temporal.unlink(missing_ok=True)
            except OSError:
                pass
            return False


# Columnas de la hoja "Bot cancelaciones" (por nombre del encabezado) → campos del bot.
# Son los mismos campos que salen de la plantilla CSV.
COLUMNAS_SHEETS = {
    "Cia":                  ("compania",),
    "Producto principal":   ("producto",),
    "Número de póliza":     ("nro_poliza",),
    "Cod. Modif":           ("cod_modif",),
    "Sub Código":           ("sub_codigo",),
    "Fecha inicio Póliza":  ("fecha_inicio_poliza", "fecha_inicio_vigencia"),
    "Pro/Esc":              ("pro_esc",),
    "Deuda total Póliza":   ("valor",),
    "Descripción":          ("descripcion",),
    "Fecha Anulación":      ("fecha_anulacion", "fecha_vigencia_factura"),
    "Tipo cobro final":     ("tipo_cobro",),
}
CAMPOS_FECHA = {"fecha_inicio_poliza", "fecha_inicio_vigencia",
                "fecha_anulacion", "fecha_vigencia_factura"}
FECHA_TEXTO = re.compile(r"^(\d{1,2})[/\-.](\d{1,2})[/\-.](\d{4})$")


def _fecha_ddmmaaaa(texto: str) -> str:
    """'8/10/2023' → '08102023'. Las celdas de fecha ya llegan como ddMMyyyy desde el API."""
    m = FECHA_TEXTO.match(texto)
    return f"{int(m[1]):02d}{int(m[2]):02d}{m[3]}" if m else texto


def _registro_desde_sheets(fila: dict) -> dict:
    """Fila del API → registro con las mismas claves que PlantillaCsv.registros."""
    reg = {"fila": fila["fila"], "de_poliza": "", "textos": "", "copias_frente": ""}
    for columna, campos in COLUMNAS_SHEETS.items():
        for campo in campos:
            valor = fila.get(columna, "").strip()
            reg[campo] = _fecha_ddmmaaaa(valor) if campo in CAMPOS_FECHA else valor
    reg["tipo_cobro"] = reg["tipo_cobro"].upper()
    return reg


def _iniciar_sesion(reiniciar: bool) -> None:
    """Abre aplicacion e inicia sesión. Si reiniciar=True cierra antes la instancia actual
    (la compañía solo se elige justo después del login)."""
    if reiniciar:
        log.info("Cambio de compañía → cerrando aplicacion para iniciar sesión de nuevo")
        app_destino.cerrar_app_destino()
        time.sleep(5)
    ventana = app_destino.abrir_aplicacion()
    app_destino.login(ventana, _requerido("RPA_USERNAME"),
                      _requerido("RPA_PASSWORD"), _requerido("RPA_DATABASE"))


# Razón legible para el log según el texto del error (el primero que coincida)
RAZONES_ERROR = (
    ("YA ESTA ANULADA", "Registro ya procesado"),
    ("ENDOSOS FUTUROS", "El registro requiere un flujo alternativo"),
    ("DEBE HACER ANULACION POR", "El registro requiere un flujo alternativo"),
    ("SINIESTRO", "Registro bloqueado por una condición de negocio"),
    ("DEBE SER MENOR", "Fecha de vigencia fuera de rango"),
    ("DEBE SER MAYOR", "Fecha de vigencia fuera de rango"),
    ("NO EXISTE", "El registro no existe"),
    ("SIENDO ACTUALIZADA", "El registro está siendo actualizado por otro usuario"),
    ("FINALIZO INCORRECTAMENTE", "El registro finalizó incorrectamente"),
    ("INCORRECT", "El registro finalizó incorrectamente"),
    ("Control técnico rechazado", "Control técnico rechazado"),
    ("MULTICOMPANIA", "Registro bloqueado por una condición de negocio"),
    ("EXCLUIR EL ANEXO", "Registro bloqueado por una condición de negocio"),
    ("NO PUEDE", "La aplicación no permite la acción"),
    ("NO PERMITE", "La aplicación no permite la acción"),
    ("NO SE PERMITE", "La aplicación no permite la acción"),
    ("INVALID", "Dato inválido para la aplicación"),
    ("Fecha inválida", "Fecha inválida en la plantilla"),
    ("Falta la fecha de anulación", "Falta la fecha de anulación en la plantilla"),
    ("sin VALOR", "Cobro EX sin VALOR en la plantilla"),
    ("Falta campo", "Falta un campo en la plantilla"),
    ("GENERANDO FACTURA", "La factura no terminó de generarse"),
    ("COPIAS FRENTE", "Pantalla no reconocida después de COPIAS FRENTE"),
    ("pide DESCRIPCION", "La aplicación no pidió el importe"),
    ("No se encontró la ventana", "No se encontró la ventana de la aplicación"),
    ("no apareció a tiempo", "La aplicación no abrió a tiempo"),
    ("No se pudo volver al formulario", "No se pudo volver al formulario tras el control técnico"),
    ("ERROR", "Error mostrado por la aplicación"),
)


def _razon_error(detalle: str) -> str:
    return next((r for clave, r in RAZONES_ERROR if clave in detalle), "Error de la aplicación")


def _log_resumen(sesion: dict) -> None:
    """Resumen final en el log sin identificadores de los registros."""
    resultados = sesion.get("resultados", [])
    if not resultados:
        return
    log.info("Resumen por registro:")
    for reg, estado, razon in resultados:
        log.info("  Fila %s → %s%s", reg["fila"], estado, f": {razon}" if razon else "")


def _procesar_lote(registros: list[dict], cia_override: str | None,
                   sesion: dict, al_anular=None, al_fallar=None) -> tuple[int, int]:
    """Procesa una lista de registros. Abre aplicacion e inicia sesión cuando hace falta.

    `sesion["compania"]` guarda la compañía activa entre lotes (None = sin sesión).
    Devuelve (total_ok, total_error).
    """
    compania_actual = sesion.get("compania")
    reabrir_modulo = False
    sesion_rota = False
    en_menu_modif = False        # tras error, 1 F4 dejó el MENU DE MODIFICACIONES
    total_ok = total_error = 0
    resultados = sesion.setdefault("resultados", [])   # solo para el resumen del log

    for reg in registros:
        cia = cia_override or reg["compania"]
        try:
            # Abrir/reabrir módulo si cambia la compañía o hubo un error anterior
            if sesion_rota or cia != compania_actual:
                # Otra compañía con sesión viva → F4 hasta "Seleccione la compania".
                # Si no se llega (o la sesión se rompió) → cerrar e iniciar sesión de nuevo.
                por_f4 = (not sesion_rota and compania_actual is not None
                          and app_destino.volver_a_seleccion_compania())
                if not por_f4:
                    _iniciar_sesion(reiniciar=sesion_rota or compania_actual is not None)
                sesion_rota = False
                app_destino.seleccionar_compania(cia, desde_f4=por_f4)
                app_destino.abrir_modulo_cancelaciones()
                compania_actual = cia
            elif en_menu_modif:
                # Misma compañía y el F4 dejó el MENU DE MODIFICACIONES → ENTER al formulario
                app_destino.entrar_desde_menu_modificaciones()
            elif reabrir_modulo:
                # Tras finalizar o F4 aplicacion reinicia el formulario; si no, se reabre
                app_destino.preparar_siguiente()
            reabrir_modulo = False
            en_menu_modif = False

            log.info("Procesando fila %s", reg["fila"])
            try:
                app_destino.procesar_registro(reg)
            except app_destino.ControlTecnicoRechazado:
                # Se respondió S: se vuelve a digitar la misma póliza una vez. Si sale otra
                # vez el control técnico, no se puede cancelar → F4 y siguiente registro.
                log.warning("Fila %s → control técnico: se vuelve a digitar la póliza", reg["fila"])
                app_destino.volver_al_formulario(cia)
                try:
                    app_destino.procesar_registro(reg)
                except app_destino.ControlTecnicoRechazado as exc:
                    raise app_destino.Erroraplicacion(
                        "Control técnico rechazado otra vez: la póliza no se puede cancelar"
                    ) from exc
            total_ok += 1
            log.info("Fila %s procesada", reg["fila"])
            resultados.append((reg, "ANULADA", ""))
            if al_anular:
                al_anular(reg)               # ej. marcar "Cancelada" en Sheets (no lanza errores)
            reabrir_modulo = True            # verificar formulario antes de la siguiente

        except app_destino.DetenidoPorUsuario as exc:
            log.error("Bot detenido en fila %s: %s", reg["fila"], exc)
            resultados.append((reg, "DETENIDO", str(exc)))
            total_error += 1
            sesion["detenido"] = True
            break

        except pyautogui.FailSafeException:
            log.warning("FailSafe activado (mouse en esquina) — bot detenido en fila %s", reg["fila"])
            resultados.append((reg, "DETENIDO", "Mouse en la esquina (FailSafe)"))
            total_error += 1
            sesion["detenido"] = True
            break

        except (app_destino.Erroraplicacion, Exception) as exc:  # noqa: BLE001
            total_error += 1
            if isinstance(exc, app_destino.Erroraplicacion):
                razon = _razon_error(str(exc))
                log.error("Fila %s no procesada: %s", reg["fila"], razon)
            else:
                razon = "Error inesperado del bot"
                log.error("Fila %s no procesada (%s)", reg["fila"], type(exc).__name__)
            resultados.append((reg, "NO ANULADA", razon))
            if al_fallar:                    # ej. "Intento fallido" en Sheets (no lanza errores)
                detalle = str(exc) if isinstance(exc, app_destino.Erroraplicacion) else ""
                al_fallar(reg, f"{razon} | {detalle}" if detalle else razon)
            # Instructivo: F4 y continuar con el siguiente registro
            try:
                salida = app_destino.abortar_registro()
                if salida == app_destino.SALIDA_REINICIAR:
                    sesion_rota = True       # aplicacion se cerró o no respondió: login de nuevo
                en_menu_modif = salida == app_destino.SALIDA_MENU_MODIFICACIONES
            except app_destino.DetenidoPorUsuario as stop:
                log.error("BOT DETENIDO: %s", stop)
                sesion["detenido"] = True
                break
            # Reabrir el módulo (paso 2) en la siguiente iteración
            reabrir_modulo = True

    sesion["compania"] = compania_actual
    return total_ok, total_error


# ------------------------------------------------------------------ prueba CSV
def flujo_prueba_csv(ruta_csv: str, cia_override: str | None) -> None:
    load_dotenv(override=True)  # el .env manda sobre variables viejas de la terminal
    _configurar_log()

    try:
        plantilla = PlantillaCsv(ruta_csv)
    except (OSError, ValueError, csv.Error) as exc:
        log.error("Plantilla %s no válida: %s", ruta_csv, exc)
        sys.exit(f"Plantilla no válida: {exc}")
    registros, terminadas = plantilla.registros()
    log.info("Plantilla %s: %d registro(s) por procesar", plantilla.ruta.name, len(registros))
    for numero, estado in terminadas:
        log.info("  Fila %s ya está '%s' → se omite", numero, estado)
    if not registros:
        log.info("No hay pólizas sin estado en la plantilla.")
        return
    for r in registros:
        log.info("  Fila %s lista para procesar", r["fila"])

    def marcar(reg: dict, estado: str, observacion: str = "", fecha: str = "") -> None:
        """Resultado de la póliza en la plantilla (nunca interrumpe el lote)."""
        try:
            plantilla.marcar(reg["fila"], estado, observacion, fecha)
            log.info("Plantilla: fila %s → %s", reg["fila"], estado)
        except Exception:  # noqa: BLE001
            log.exception("Plantilla: no se pudo marcar la fila %s", reg["fila"])

    app_destino.limpiar_capturas()
    log.info("Iniciando en 3 segundos…")
    time.sleep(3)

    sesion: dict = {}
    ok, err = _procesar_lote(
        registros, cia_override, sesion,
        al_anular=lambda reg: marcar(reg, "Cancelada", fecha=time.strftime("%d/%m/%Y")),
        al_fallar=lambda reg, observacion: marcar(reg, "Intento fallido", observacion))

    if not plantilla.guardar():                  # reintento final (ej. estaba abierta en Excel)
        plantilla.ruta = plantilla.ruta.with_name(
            f"{plantilla.ruta.stem}_resultado_{time.strftime('%Y%m%d_%H%M')}.csv")
        if plantilla.guardar():
            log.warning("La plantilla original estaba bloqueada: resultados en %s",
                        plantilla.ruta.name)
    _log_resumen(sesion)
    log.info("Finalizado. Anuladas: %d | No anuladas: %d", ok, err)
    _cerrar_al_terminar(sesion)


def _cerrar_al_terminar(sesion: dict) -> None:
    """Sin más pólizas → cierra aplicacion. Si el bot se detuvo, se deja abierto para revisar."""
    if sesion.get("detenido"):
        log.info("Bot detenido antes de terminar → aplicacion queda abierto para revisar")
        return
    log.info("No hay más pólizas para cancelar → cerrando aplicacion")
    app_destino.cerrar_app_destino_completo()


# ------------------------------------------------------------------ producción
def flujo_con_api(dry_run: bool, limite: int, una_sola: bool) -> None:
    from bot.sheets_api import SheetsApi

    load_dotenv(override=True)  # el .env manda sobre variables viejas de la terminal
    _configurar_log()

    api = SheetsApi(_requerido("APPSCRIPT_URL"), _requerido("API_KEY"))
    columnas = list(COLUMNAS_SHEETS)
    sesion: dict = {}
    sin_reportar: list[tuple[str, dict]] = []   # (estado, item) que no se pudo escribir en Sheets
    total_ok = total_error = 0
    desde_fila, numero_lote = 2, 0

    def reportar(estado: str, item: dict) -> None:
        """Escribe en Sheets el resultado de una póliza. Si falla, se reintenta al final."""
        try:
            r = (api.marcar_canceladas if estado == "Cancelada" else api.marcar_fallidas)([item])
            if r["no_encontradas"]:
                log.error("Sheets: no se encontró la fila %s para marcarla %s",
                          item["fila"], estado)
            else:
                log.info("Sheets: fila %s → %s", item["fila"], estado)
        except Exception as exc:  # noqa: BLE001
            log.error("Sheets: no se pudo marcar la fila %s (%s); se reintenta al final",
                      item["fila"], exc)
            sin_reportar.append((estado, item))

    def marcar_cancelada(reg: dict) -> None:
        """Registra el resultado y la fecha tras completar la acción."""
        reportar("Cancelada", {"fila": reg["fila"], "poliza": reg["nro_poliza"],
                               "fecha": datetime.now().astimezone().isoformat(timespec="seconds")})

    def marcar_fallida(reg: dict, observacion: str) -> None:
        """Registra el error para su revisión."""
        reportar("Intento fallido", {"fila": reg["fila"], "poliza": reg["nro_poliza"],
                                     "observacion": observacion})

    while desde_fila:
        filas, siguiente = api.pendientes(columnas, desde_fila, limite)
        numero_lote += 1
        registros = [_registro_desde_sheets(f) for f in filas]
        log.info("Lote %d: %d póliza(s) 'Pendiente cancelar' desde la fila %d",
                 numero_lote, len(registros), desde_fila)
        if not registros:
            break

        if dry_run:
            for r in registros:
                log.info("  Fila %s lista para procesar", r["fila"])
        else:
            if numero_lote == 1:
                app_destino.limpiar_capturas()
                log.info("Iniciando en 3 segundos…")
                time.sleep(3)
            ok, err = _procesar_lote(registros, None, sesion,
                                     al_anular=marcar_cancelada, al_fallar=marcar_fallida)
            total_ok += ok
            total_error += err
            if sesion.get("detenido"):
                break

        if una_sola:
            break
        desde_fila = siguiente           # None → no quedan más pendientes

    for estado, item in sin_reportar:            # reintento de lo que no se pudo escribir
        try:
            r = (api.marcar_canceladas if estado == "Cancelada" else api.marcar_fallidas)([item])
            if not r["no_encontradas"]:
                log.info("Sheets: fila %s → %s (reintento)", item["fila"], estado)
                continue
        except Exception as exc:  # noqa: BLE001
            log.error("Sheets: falló el reintento de la fila %s (%s)", item["fila"], exc)
        log.error("Revisar manualmente en Sheets la fila %s (%s)", item["fila"], estado)
    _log_resumen(sesion)
    log.info("Fin. Anuladas: %d | No anuladas: %d", total_ok, total_error)
    if sesion.get("compania") is not None:      # solo si se llegó a abrir aplicacion
        _cerrar_al_terminar(sesion)


# ------------------------------------------------------------------ entrada
def main() -> None:
    parser = argparse.ArgumentParser(prog="bot.main", description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--prueba-csv", metavar="ARCHIVO.csv",
                        help="procesa las filas del CSV automáticamente")
    parser.add_argument("--cia", default=None,
                        help="forzar el código de organización configurado en RPA_COMPANIES")
    parser.add_argument("--dry-run", action="store_true",
                        help="lista pendientes sin abrir aplicacion")
    parser.add_argument("--limite", type=int, default=8000,
                        help="pólizas por lote leídas de Sheets (máx. 8000)")
    parser.add_argument("--una-sola", action="store_true",
                        help="procesa solo el primer lote de Sheets")
    args = parser.parse_args()
    if not 1 <= args.limite <= 8000:
        parser.error("--limite debe estar entre 1 y 8000")

    if args.prueba_csv:
        cia_override = args.cia if "--cia" in sys.argv else None
        flujo_prueba_csv(args.prueba_csv, cia_override)
    else:
        flujo_con_api(args.dry_run, args.limite, args.una_sola)


if __name__ == "__main__":
    main()
