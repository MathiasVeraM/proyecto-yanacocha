import { useAuthStore } from '@/compartido/stores/auth'
import { invalidar } from './cache'

// Qué hacer cuando el servidor rechaza el token. Cada app (web o móvil) registra su propia
// redirección al login, así este módulo no depende de ningún router.
let alVencerSesion: () => void = () => {}
export function registrarAlVencerSesion(fn: () => void) {
  alVencerSesion = fn
}

export const API_URL = import.meta.env.VITE_API_URL ?? 'http://localhost:8000'

export class ApiError extends Error {
  constructor(
    public status: number,
    message: string,
    // El "detail" tal como lo envió la API (por ejemplo, la lista de cruces de horario)
    public detalle?: unknown,
  ) {
    super(message)
  }
}

type Method = 'GET' | 'POST' | 'PUT' | 'PATCH' | 'DELETE'

export interface OpcionesPeticion {
  // false: la petición modifica datos pero no debe invalidar la caché de su servicio
  // (por ejemplo, la renovación de tomas, que después refresca solo lo que se ve)
  invalidaCache?: boolean
}

// "/api/animales/5/diagnosticos" → "animales": es el prefijo de las claves de la caché
export function servicioDeRuta(path: string) {
  return path.split('?', 1)[0]!.split('/')[2] ?? ''
}

// FastAPI devuelve `detail` como texto o como lista de errores de validación
function extraerMensaje(data: unknown, status: number): string {
  const detail = (data as { detail?: unknown } | null)?.detail
  if (typeof detail === 'string') return detail
  // Errores con más datos, por ejemplo { codigo: 'cruce_horario', mensaje, cruces }
  const mensaje = (detail as { mensaje?: unknown } | null)?.mensaje
  if (typeof mensaje === 'string') return mensaje
  if (Array.isArray(detail) && detail.length > 0) {
    return detail.map((e: { msg?: string }) => e.msg).join('. ')
  }
  if (status === 503) return 'El servicio no está disponible'
  return 'Ocurrió un error inesperado'
}

export async function request<T>(
  method: Method,
  path: string,
  body?: unknown,
  { invalidaCache = true }: OpcionesPeticion = {},
): Promise<T> {
  const auth = useAuthStore()
  const headers: Record<string, string> = { 'Content-Type': 'application/json' }
  if (auth.token) headers.Authorization = `Bearer ${auth.token}`

  let response: Response
  try {
    response = await fetch(`${API_URL}${path}`, {
      method,
      headers,
      body: body !== undefined ? JSON.stringify(body) : undefined,
    })
  } catch {
    throw new ApiError(0, 'No se pudo conectar con el servidor')
  }

  const data = await response.json().catch(() => null)

  if (!response.ok) {
    // Token vencido o inválido: cerramos sesión y volvemos al login
    if (response.status === 401 && auth.token) {
      auth.logout()
      alVencerSesion()
    }
    throw new ApiError(response.status, extraerMensaje(data, response.status), (data as { detail?: unknown } | null)?.detail)
  }

  // Algo cambió en el servidor: lo guardado de ese servicio deja de ser válido
  if (method !== 'GET' && invalidaCache) invalidar(servicioDeRuta(path))

  return data as T
}
