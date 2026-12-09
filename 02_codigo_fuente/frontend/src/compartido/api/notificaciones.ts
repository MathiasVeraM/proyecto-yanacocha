import { request } from './http'
import type { ConteoNoLeidas, Notificacion, ResultadoMarcadoMasivo } from '@/compartido/types/notificaciones'

export interface FiltroNotificaciones {
  soloNoLeidas?: boolean
  limite?: number
  desplazamiento?: number
}

export const notificacionesApi = {
  listar: ({ soloNoLeidas = false, limite = 20, desplazamiento = 0 }: FiltroNotificaciones = {}) => {
    const consulta = new URLSearchParams({
      solo_no_leidas: String(soloNoLeidas),
      limite: String(limite),
      desplazamiento: String(desplazamiento),
    })
    return request<Notificacion[]>('GET', `/api/notificaciones?${consulta}`)
  },

  contarNoLeidas: () => request<ConteoNoLeidas>('GET', '/api/notificaciones/no-leidas/conteo'),

  marcarLeida: (id: number) => request<Notificacion>('PATCH', `/api/notificaciones/${id}/leida`),

  marcarTodasLeidas: () => request<ResultadoMarcadoMasivo>('PATCH', '/api/notificaciones/leidas'),
}
