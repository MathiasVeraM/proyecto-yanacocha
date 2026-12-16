import { request } from './http'
import type {
  DetalleBienestar,
  PesosDominios,
  Ponderacion,
  PuntoHistorialBienestar,
  ResumenBienestar,
} from '@/compartido/types/bienestar'

const URL = '/api/bienestar'

// Sin caché: el índice lo recalcula el servidor cuando cambian datos de otros servicios
export const bienestarApi = {
  listar: () => request<ResumenBienestar[]>('GET', `${URL}/animales`),

  detalle: (idAnimal: number) => request<DetalleBienestar>('GET', `${URL}/animales/${idAnimal}`),

  historial: (idAnimal: number, dias: number) =>
    request<PuntoHistorialBienestar[]>('GET', `${URL}/animales/${idAnimal}/historial?dias=${dias}`),

  listarPonderaciones: () => request<Ponderacion[]>('GET', `${URL}/ponderaciones`),

  // Solo el administrador (lo revisan el gateway y el servicio)
  guardarPonderaciones: (pesos: PesosDominios) => request<Ponderacion>('POST', `${URL}/ponderaciones`, pesos),
}
