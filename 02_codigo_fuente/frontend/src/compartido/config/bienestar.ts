import type { ConfianzaBienestar, DominioBienestar, EstadoBienestar } from '@/compartido/types/bienestar'

// Estados del índice (los mismos umbrales que servicio_bienestar)
export const ESTADOS_BIENESTAR: Record<EstadoBienestar, { label: string; rango: string; fondo: string; texto: string }> = {
  bueno: { label: 'Bueno', rango: '80 a 100', fondo: '#e2ebd6', texto: '#2e6b34' },
  aceptable: { label: 'Aceptable', rango: '60 a 79', fondo: '#f5e9c4', texto: '#74570f' },
  en_riesgo: { label: 'En riesgo', rango: '40 a 59', fondo: '#f6e0cc', texto: '#8a4513' },
  critico: { label: 'Crítico', rango: '0 a 39', fondo: '#f8e1df', texto: '#9e3b33' },
  sin_datos: { label: 'Sin datos', rango: '', fondo: '#ebe7da', texto: '#5f5d51' },
}

// Del peor al mejor: orden de los filtros y de la lista
export const ORDEN_ESTADOS: EstadoBienestar[] = ['critico', 'en_riesgo', 'aceptable', 'bueno', 'sin_datos']

export const DOMINIOS_BIENESTAR: { clave: DominioBienestar; label: string; descripcion: string }[] = [
  { clave: 'nutricion', label: 'Nutrición', descripcion: 'Condición corporal, tomas cumplidas y tendencia de peso' },
  { clave: 'ambiente', label: 'Ambiente físico', descripcion: 'Observaciones de recinto y limpiezas cumplidas' },
  {
    clave: 'salud',
    label: 'Salud',
    descripcion: 'Diagnósticos críticos, tratamientos, signos vitales y observaciones de estado físico',
  },
  { clave: 'comportamiento', label: 'Comportamiento', descripcion: 'Actitud, observaciones de comportamiento y enriquecimientos' },
]

export const CONFIANZA_LABEL: Record<ConfianzaBienestar, string> = { alta: 'alta', media: 'media', baja: 'baja' }

// Dominio por debajo de este puntaje: bandera roja (el estado no pasa de «en riesgo»)
export const UMBRAL_BANDERA_ROJA = 40

const ORIGENES: Record<string, string> = {
  consulta: 'primera consulta',
  programado: 'recálculo diario',
  ponderacion: 'cambio de ponderaciones',
  'evento:diagnostico.guardado': 'diagnóstico guardado',
  'evento:tratamiento.guardado': 'tratamiento guardado',
  'evento:actividad.completada': 'actividad completada',
  'evento:actividad.reabierta': 'actividad reabierta',
  'evento:observacion.registrada': 'observación registrada',
  'evento:animal.ingresado': 'ingreso del ejemplar',
}

export function textoOrigen(origen: string) {
  return ORIGENES[origen] ?? origen
}

const formatoEntero = new Intl.NumberFormat('es-EC', { maximumFractionDigits: 0 })
const formatoDecimal = new Intl.NumberFormat('es-EC', { minimumFractionDigits: 2, maximumFractionDigits: 2 })

// Índice redondeado como se usa para el estado: 72,31 → "72"
export function indiceRedondeado(valor: number | null) {
  return valor === null ? '—' : formatoEntero.format(Math.round(valor))
}

export function conDecimales(valor: number | null) {
  return valor === null ? '—' : formatoDecimal.format(valor)
}

// "08/12/2026 14:32"
export function fechaHora(fecha: string) {
  const d = new Date(fecha)
  return d.toLocaleString('es-EC', { day: '2-digit', month: '2-digit', year: 'numeric', hour: '2-digit', minute: '2-digit' })
}

export function fechaCorta(fecha: string) {
  return new Date(fecha).toLocaleDateString('es-EC', { day: '2-digit', month: '2-digit' })
}
