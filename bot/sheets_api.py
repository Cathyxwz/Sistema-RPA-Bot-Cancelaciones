"""Cliente del API de Apps Script (hoja "Bot cancelaciones" de Google Sheets)."""
import logging
import time

import requests

log = logging.getLogger("sheets")

TIMEOUT_SEGUNDOS = 180          # leer 8000 filas puede tardar
REINTENTOS = 3
LOTE_MAXIMO = 8000
URL_PERMITIDA = "https://script.google.com/"


class SheetsApi:
    def __init__(self, url: str, api_key: str):
        if not url.startswith(URL_PERMITIDA):
            raise ValueError(f"APPSCRIPT_URL debe empezar por {URL_PERMITIDA}")
        self._url = url
        self._api_key = api_key

    def _post(self, payload: dict) -> dict:
        """POST con la clave en el cuerpo. Reintenta ante fallas de red o del servidor."""
        cuerpo = {**payload, "api_key": self._api_key}
        for intento in range(1, REINTENTOS + 1):
            try:
                resp = requests.post(self._url, json=cuerpo, timeout=TIMEOUT_SEGUNDOS)
                resp.raise_for_status()
                data = resp.json()
                break
            except (requests.RequestException, ValueError) as exc:
                if intento == REINTENTOS:
                    raise RuntimeError(f"No se pudo conectar con el API de Sheets: {exc}") from exc
                log.warning("API de Sheets falló (intento %d/%d): %s", intento, REINTENTOS, exc)
                time.sleep(5 * intento)
        if not isinstance(data, dict) or not data.get("ok"):
            error = data.get("error", "desconocido") if isinstance(data, dict) else "respuesta inválida"
            raise RuntimeError(f"Error del API de Sheets: {error}")
        return data

    def pendientes(self, columnas: list[str], desde_fila: int = 2,
                   limite: int = LOTE_MAXIMO) -> tuple[list[dict], int | None]:
        """Filas con Estado "Pendiente cancelar" desde `desde_fila`, hasta `limite`.

        Devuelve (registros, siguiente_fila). Cada registro trae "fila" y una clave por
        columna pedida (nombre del encabezado). siguiente_fila es None si no quedan más.
        """
        data = self._post({"action": "pendientes", "columnas": columnas,
                           "desde_fila": desde_fila, "limite": limite})
        filas = data.get("registros")
        if not isinstance(filas, list):
            raise RuntimeError("Respuesta del API sin 'registros'")
        registros = []
        for fila in filas:
            if not isinstance(fila, list) or len(fila) != len(columnas) + 1:
                raise RuntimeError("Respuesta del API con filas incompletas")
            registro = {"fila": int(fila[0])}
            registro.update({c: str(v if v is not None else "").strip()
                             for c, v in zip(columnas, fila[1:])})
            registros.append(registro)
        siguiente = data.get("siguiente_fila")
        return registros, int(siguiente) if siguiente else None

    def marcar_canceladas(self, items: list[dict]) -> dict:
        """items: [{"fila", "poliza", "fecha"}] → Estado "Cancelada" y Fecha de cancelación."""
        return self._actualizar("cancelar", items)

    def marcar_fallidas(self, items: list[dict]) -> dict:
        """items: [{"fila", "poliza", "observacion"}] → Estado "Intento fallido" + Observación bot."""
        return self._actualizar("fallido", items)

    def _actualizar(self, accion: str, items: list[dict]) -> dict:
        data = self._post({"action": accion, "items": items})
        return {"actualizadas": data.get("actualizadas", []),
                "no_encontradas": data.get("no_encontradas", [])}
