/**
 * Configuración de la hoja y del endpoint. Completa el ID y los encabezados
 * para que coincidan con el archivo y la plantilla que usarás.
 */
const CONFIG_BASE = {
  ID_LIBRO: 'REEMPLAZAR_CON_ID_DE_TU_HOJA',
  BOT: {
    HOJA: 'Registros',
    PROPIEDAD_API_KEY: 'API_KEY',
    COL_ESTADO: 'Estado',
    COL_POLIZA: 'Número de póliza',
    COL_FECHA_CANCELACION: 'Fecha de cancelación',
    COL_OBSERVACION: ['Observación', 'Observaciones'],
    ALIAS_COLUMNAS: {
      'Fecha Anulación': ['Fecha de anulación'],
    },
    ESTADOS_PENDIENTE: ['Pendiente', 'Pendiente de cancelar'],
    ESTADO_CANCELADA: 'Cancelada',
    ESTADO_FALLIDO: 'Intento fallido',
    MAX_LARGO_OBSERVACION: 500,
    FORMATO_FECHA_BOT: 'ddMMyyyy',
    FORMATO_FECHA_CANCELACION: 'dd/MM/yyyy',
    LOTE_MAXIMO: 8000,
    FILAS_POR_LECTURA: 10000,
    MAX_COLUMNAS_PEDIDAS: 50,
  },
};
