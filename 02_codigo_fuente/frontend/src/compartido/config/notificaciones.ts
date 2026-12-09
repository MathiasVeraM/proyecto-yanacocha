// Cómo se muestran los tipos de evento de notificaciones. Los códigos deben coincidir con los del
// catálogo de worker_notificaciones (eventos/catalogo.py).

const ETIQUETAS_TIPO: Record<string, string> = {
  'animal.ingresado': 'Ingreso',
  'animal.fallecido': 'Deceso',
  'diagnostico.critico': 'Diagnóstico crítico',
  'observacion.registrada': 'Observación',
  'observacion.alerta': 'Alerta',
  'donacion.ingresada': 'Donación',
}

export function etiquetaDeTipo(tipo: string): string {
  return ETIQUETAS_TIPO[tipo] ?? 'Notificación'
}
