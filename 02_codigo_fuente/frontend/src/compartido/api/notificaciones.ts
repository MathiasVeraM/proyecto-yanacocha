import { request } from './http'
import type {
  ConteoNoLeidas,
  Notificacion,
  PlataformaDispositivo,
  ResultadoMarcadoMasivo,
} from '@/compartido/types/notificaciones'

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

  // Guarda el token FCM del dispositivo para que el worker le envíe los push
  registrarDispositivo: (token: string, plataforma: PlataformaDispositivo) =>
    request<unknown>('POST', '/api/notificaciones/dispositivos', { token, plataforma }),

  // Es un POST y no un DELETE con el token en la URL: así el token no queda en los registros de acceso
  desactivarDispositivo: (token: string) => request<null>('POST', '/api/notificaciones/dispositivos/desactivar', { token }),
}
