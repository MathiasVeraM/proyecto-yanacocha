// Tipos que reflejan los esquemas de notificaciones del servicio de accesos

export type PrioridadNotificacion = 'normal' | 'alta'
export type PlataformaDispositivo = 'android' | 'web'

export interface Notificacion {
  id_notificacion: number
  // Tipo del evento: animal.ingresado, animal.fallecido, diagnostico.critico, observacion.alerta…
  tipo: string
  titulo: string
  cuerpo: string
  prioridad: PrioridadNotificacion
  // Identificadores para navegar a lo que originó la notificación (id_animal, id_actividad…)
  datos: Record<string, unknown>
  leida: boolean
  // Hora del centro, sin zona (igual que el resto de fechas del sistema)
  fecha_creacion: string
}

export interface ConteoNoLeidas {
  no_leidas: number
}

export interface ResultadoMarcadoMasivo {
  actualizadas: number
}
