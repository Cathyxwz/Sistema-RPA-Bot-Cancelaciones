/**
 * Endpoint de lectura y actualización de registros (Google Apps Script).
 *
 * Acciones (POST con cuerpo JSON, la clave va en el cuerpo, nunca en la URL):
 *   pendientes → devuelve hasta 8000 filas cuyo estado está configurado como pendiente.
 *                { action, api_key, columnas: [...], desde_fila, limite }
 *   cancelar   → marca filas como canceladas, escribe la fecha y limpia la observación.
 *                { action, api_key, items: [{ fila, poliza, fecha }] }
 *   fallido    → marca filas como fallidas y escribe la observación.
 *                { action, api_key, items: [{ fila, poliza, observacion }] }
 *
 * Las columnas se buscan por NOMBRE del encabezado (fila 1), sin importar su posición,
 * mayúsculas, tildes ni espacios de más.
 *
 * Configuración en Globales.gs (sección BOT). Propiedad del script requerida: API_KEY.
 *
 * El doPost del proyecto está en Enrutador.gs: las peticiones que traen "action" llegan aquí,
 * a doPostBot_.
 */

// La configuración está en Globales.gs (CONFIG_BASE.ID_LIBRO y CONFIG_BASE.BOT).


function doPostBot_(e) {
  try {
    const cuerpo = JSON.parse((e && e.postData && e.postData.contents) || '{}');
    if (!claveValida_(cuerpo.api_key)) {
      return responder_({ ok: false, error: 'No autorizado' });
    }
    if (cuerpo.action === 'pendientes') return responder_(pendientes_(cuerpo));
    if (cuerpo.action === 'cancelar') return responder_(actualizar_(cuerpo, true));
    if (cuerpo.action === 'fallido') return responder_(actualizar_(cuerpo, false));
    return responder_({ ok: false, error: 'Acción no válida' });
  } catch (err) {
    console.error(err);
    return responder_({ ok: false, error: String((err && err.message) || err) });
  }
}


// ---------------------------------------------------------------- pendientes
function pendientes_(cuerpo) {
  const columnas = cuerpo.columnas;
  if (!Array.isArray(columnas) || !columnas.length || columnas.length > CONFIG_BASE.BOT.MAX_COLUMNAS_PEDIDAS
      || columnas.some(function (c) { return typeof c !== 'string' || !c.trim(); })) {
    throw new Error('Parámetro "columnas" inválido');
  }
  const limite = entero_(cuerpo.limite, CONFIG_BASE.BOT.LOTE_MAXIMO, 1, CONFIG_BASE.BOT.LOTE_MAXIMO);
  const hoja = hoja_();
  const ultimaFila = hoja.getLastRow();
  const ultimaCol = hoja.getLastColumn();
  const desde = entero_(cuerpo.desde_fila, 2, 2, Math.max(ultimaFila + 1, 2));
  const encabezados = hoja.getRange(1, 1, 1, ultimaCol).getValues()[0];
  const indices = indices_(encabezados, columnas);
  const iEstado = indices_(encabezados, [CONFIG_BASE.BOT.COL_ESTADO])[0];
  const pendientes = CONFIG_BASE.BOT.ESTADOS_PENDIENTE.map(normalizar_);
  const zona = Session.getScriptTimeZone();

  const registros = [];
  let siguiente = null;
  for (let inicio = desde; inicio <= ultimaFila && siguiente === null; inicio += CONFIG_BASE.BOT.FILAS_POR_LECTURA) {
    const n = Math.min(CONFIG_BASE.BOT.FILAS_POR_LECTURA, ultimaFila - inicio + 1);
    const valores = hoja.getRange(inicio, 1, n, ultimaCol).getValues();
    for (let i = 0; i < n; i++) {
      if (pendientes.indexOf(normalizar_(valores[i][iEstado])) < 0) continue;
      if (registros.length === limite) { siguiente = inicio + i; break; }
      const fila = [inicio + i];
      for (let c = 0; c < indices.length; c++) fila.push(celda_(valores[i][indices[c]], zona));
      registros.push(fila);
    }
  }
  // registros: [[nro_fila, valor_col_1, valor_col_2, ...], ...] en el orden de "columnas"
  return { ok: true, registros: registros, siguiente_fila: siguiente };
}


// ---------------------------------------------------------------- cancelar / fallido
/** cancelada=true → "Cancelada" + fecha; cancelada=false → "Intento fallido" + observación. */
function actualizar_(cuerpo, cancelada) {
  const items = cuerpo.items;
  if (!Array.isArray(items) || !items.length || items.length > CONFIG_BASE.BOT.LOTE_MAXIMO) {
    throw new Error('Parámetro "items" inválido');
  }
  const candado = LockService.getScriptLock();
  candado.waitLock(30000);
  try {
    const hoja = hoja_();
    const ultimaFila = hoja.getLastRow();
    const encabezados = hoja.getRange(1, 1, 1, hoja.getLastColumn()).getValues()[0];
    const idx = indices_(encabezados,
      [CONFIG_BASE.BOT.COL_POLIZA, CONFIG_BASE.BOT.COL_ESTADO, CONFIG_BASE.BOT.COL_FECHA_CANCELACION]);
    const iPoliza = idx[0], iEstado = idx[1], iFecha = idx[2];
    const iObs = indiceAlguno_(encabezados, CONFIG_BASE.BOT.COL_OBSERVACION);
    const filas = ultimaFila - 1;
    const polizas = filas > 0 ? hoja.getRange(2, iPoliza + 1, filas, 1).getValues() : [];
    const estados = filas > 0 ? hoja.getRange(2, iEstado + 1, filas, 1).getValues() : [];
    const zona = Session.getScriptTimeZone();
    const pendientes = CONFIG_BASE.BOT.ESTADOS_PENDIENTE.map(normalizar_);

    const actualizadas = [];
    const no_encontradas = [];
    items.forEach(function (item) {
      const poliza = String((item && item.poliza) || '').trim();
      const filaPedida = parseInt(item && item.fila, 10);
      let fila = null;
      // 1) La fila indicada, si sigue siendo la misma póliza (la hoja pudo reordenarse)
      if (poliza && filaPedida >= 2 && filaPedida <= ultimaFila
          && celda_(polizas[filaPedida - 2][0], zona) === poliza) {
        fila = filaPedida;
      } else if (poliza) {
        // 2) Si no, la fila de esa póliza que siga pendiente de cancelar
        for (let i = 0; i < polizas.length; i++) {
          if (celda_(polizas[i][0], zona) === poliza && pendientes.indexOf(normalizar_(estados[i][0])) >= 0) {
            fila = i + 2;
            break;
          }
        }
      }
      if (fila === null) {
        no_encontradas.push(poliza);
        return;
      }
      if (cancelada) {
        hoja.getRange(fila, iEstado + 1).setValue(CONFIG_BASE.BOT.ESTADO_CANCELADA);
        hoja.getRange(fila, iFecha + 1).setValue(fechaValida_(item.fecha))
          .setNumberFormat(CONFIG_BASE.BOT.FORMATO_FECHA_CANCELACION);
        hoja.getRange(fila, iObs + 1).setValue('');
      } else {
        hoja.getRange(fila, iEstado + 1).setValue(CONFIG_BASE.BOT.ESTADO_FALLIDO);
        hoja.getRange(fila, iObs + 1).setValue(observacion_(item.observacion));
      }
      estados[fila - 2][0] = cancelada ? CONFIG_BASE.BOT.ESTADO_CANCELADA : CONFIG_BASE.BOT.ESTADO_FALLIDO;
      actualizadas.push(fila);
    });
    SpreadsheetApp.flush();
    return { ok: true, actualizadas: actualizadas, no_encontradas: no_encontradas };
  } finally {
    candado.releaseLock();
  }
}


// ---------------------------------------------------------------- utilidades
function claveValida_(clave) {
  const esperada = PropertiesService.getScriptProperties().getProperty(CONFIG_BASE.BOT.PROPIEDAD_API_KEY);
  return Boolean(esperada) && typeof clave === 'string' && clave === esperada;
}

function hoja_() {
  const hoja = SpreadsheetApp.openById(CONFIG_BASE.ID_LIBRO).getSheetByName(CONFIG_BASE.BOT.HOJA);
  if (!hoja) throw new Error('No existe la hoja "' + CONFIG_BASE.BOT.HOJA + '"');
  return hoja;
}

/** Posición (base 0) de la primera columna que exista entre varios nombres posibles. */
function indiceAlguno_(encabezados, nombres) {
  const claves = encabezados.map(normalizar_);
  for (let i = 0; i < nombres.length; i++) {
    const pos = claves.indexOf(normalizar_(nombres[i]));
    if (pos >= 0) return pos;
  }
  throw new Error('Falta la columna en la hoja: ' + nombres[0]);
}

/** Texto del error para la celda: largo máximo y sin que Sheets lo tome como fórmula. */
function observacion_(texto) {
  let t = String(texto || '').replace(/\s+/g, ' ').trim().slice(0, CONFIG_BASE.BOT.MAX_LARGO_OBSERVACION);
  if (/^[=+\-@]/.test(t)) t = "'" + t;
  return t;
}

/** Posición (base 0) de cada columna pedida, buscada por nombre normalizado. */
function indices_(encabezados, nombres) {
  const mapa = {};
  encabezados.forEach(function (e, i) {
    const clave = normalizar_(e);
    if (clave && !(clave in mapa)) mapa[clave] = i;
  });
  const alias = CONFIG_BASE.BOT.ALIAS_COLUMNAS || {};
  const faltan = [];
  const indices = nombres.map(function (n) {
    const opciones = [n].concat(alias[n] || []);   // nombre pedido y sus alternativos
    for (let k = 0; k < opciones.length; k++) {
      const i = mapa[normalizar_(opciones[k])];
      if (i !== undefined) return i;
    }
    faltan.push(n);
    return undefined;
  });
  if (faltan.length) throw new Error('Faltan columnas en la hoja: ' + faltan.join(', '));
  return indices;
}

/** Minúsculas, sin tildes y con espacios simples (para comparar encabezados y estados). */
function normalizar_(texto) {
  return String(texto === null || texto === undefined ? '' : texto)
    .normalize('NFD').replace(/[\u0300-\u036f]/g, '')
    .toLowerCase().replace(/\s+/g, ' ').trim();
}

/** Valor de celda como texto: fechas en ddMMyyyy, números sin formato. */
function celda_(valor, zona) {
  if (Object.prototype.toString.call(valor) === '[object Date]') {
    return Utilities.formatDate(valor, zona, CONFIG_BASE.BOT.FORMATO_FECHA_BOT);
  }
  if (valor === null || valor === undefined) return '';
  return String(valor).trim();
}

function fechaValida_(texto) {
  const fecha = new Date(String(texto || ''));
  return isNaN(fecha.getTime()) ? new Date() : fecha;
}

function entero_(valor, porDefecto, minimo, maximo) {
  const n = parseInt(valor, 10);
  if (isNaN(n)) return porDefecto;
  return Math.min(Math.max(n, minimo), maximo);
}

function responder_(datos) {
  return ContentService.createTextOutput(JSON.stringify(datos))
    .setMimeType(ContentService.MimeType.JSON);
}
