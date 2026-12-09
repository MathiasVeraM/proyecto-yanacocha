import type { RouteLocationRaw } from 'vue-router'
import type { Notificacion } from '@/compartido/types/notificaciones'

// Pantalla a la que lleva una notificación (los nombres de ruta son los mismos en la web y en el móvil);
// null si no hay a dónde ir
export function destinoDe(notificacion: Notificacion): RouteLocationRaw | null {
  const { tipo, datos } = notificacion
  const idAnimal = datos.id_animal
  if (typeof idAnimal === 'number' && (tipo.startsWith('animal.') || tipo.startsWith('diagnostico.'))) {
    return { name: 'ficha-animal', params: { id: String(idAnimal) } }
  }
  if (tipo.startsWith('observacion.')) return { name: 'planificacion' }
  return null
}
