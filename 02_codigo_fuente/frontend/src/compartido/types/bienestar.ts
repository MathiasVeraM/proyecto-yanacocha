// Tipos que reflejan los esquemas del servicio de bienestar (HU-13)

export type EstadoBienestar = 'bueno' | 'aceptable' | 'en_riesgo' | 'critico' | 'sin_datos'
export type ConfianzaBienestar = 'alta' | 'media' | 'baja'
export type DominioBienestar = 'nutricion' | 'ambiente' | 'salud' | 'comportamiento'

export type PesosDominios = Record<DominioBienestar, number>

export interface ResumenBienestar {
  id_animal: number
  codigo_animal: string | null
  nombre: string | null
  nombre_comun: string | null
  especie: string | null
  nombre_recinto: string | null
  indice: number | null
  estado: EstadoBienestar
  bandera_roja: boolean
  confianza: ConfianzaBienestar
  fecha_calculo: string
}

export interface IndicadorBienestar {
  clave: string
  nombre: string
  // Sin datos: null (el indicador no cuenta en el cálculo)
  dato: string | null
  puntos: number | null
}

export interface DominioDetalle {
  dominio: DominioBienestar
  nombre: string
  peso: number
  puntaje: number | null
  indicadores: IndicadorBienestar[]
}

export interface CausaBienestar {
  dominio: DominioBienestar
  clave: string
  nombre: string
  dato: string | null
  puntos: number
}

export interface DetalleBienestar {
  id_animal: number
  id_calculo: number
  indice: number | null
  estado: EstadoBienestar
  bandera_roja: boolean
  confianza: ConfianzaBienestar
  indicadores_con_datos: number
  indicadores_total: number
  // Diferencia con el cálculo anterior que tuvo índice
  variacion: number | null
  version_ponderacion: number
  origen: string
  fecha_calculo: string
  dominios: DominioDetalle[]
  causas: CausaBienestar[]
}

export interface PuntoHistorialBienestar extends Record<DominioBienestar, number | null> {
  id_calculo: number
  fecha_calculo: string
  indice: number | null
  estado: EstadoBienestar
  bandera_roja: boolean
}

export interface Ponderacion extends PesosDominios {
  id_ponderacion: number
  version: number
  id_usuario: number | null
  nombre_usuario: string | null
  fecha_registro: string
  vigente: boolean
}
