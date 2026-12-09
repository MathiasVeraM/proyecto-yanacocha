import { ref } from 'vue'
import { defineStore } from 'pinia'
import { notificacionesApi } from '@/compartido/api/notificaciones'
import type { Notificacion } from '@/compartido/types/notificaciones'

// Cuántas notificaciones recientes se muestran en el panel de la campana
const TAMANO_RECIENTES = 8
// Cada cuánto se consulta si llegaron notificaciones nuevas (la web no recibe push)
const INTERVALO_SONDEO_MS = 30_000

// Estado compartido de la bandeja: el contador de la campana y sus notificaciones recientes.
// La pantalla completa de notificaciones maneja su propia lista, con filtros y páginas.
export const useNotificacionesStore = defineStore('notificaciones', () => {
  const recientes = ref<Notificacion[]>([])
  const noLeidas = ref(0)
  // Sube cada vez que se detecta una notificación nueva: las pantallas con su propia lista lo vigilan para recargarla
  const llegadas = ref(0)
  const cargandoRecientes = ref(false)
  const errorRecientes = ref('')

  let temporizador: ReturnType<typeof setInterval> | null = null

  async function cargarRecientes() {
    cargandoRecientes.value = true
    errorRecientes.value = ''
    try {
      recientes.value = await notificacionesApi.listar({ limite: TAMANO_RECIENTES })
    } catch {
      errorRecientes.value = 'No se pudieron cargar las notificaciones'
    } finally {
      cargandoRecientes.value = false
    }
  }

  async function actualizarConteo() {
    noLeidas.value = (await notificacionesApi.contarNoLeidas()).no_leidas
  }

  // Marca una notificación como leída y la devuelve actualizada
  async function marcarLeida(notificacion: Notificacion): Promise<Notificacion> {
    if (notificacion.leida) return notificacion
    const actualizada = await notificacionesApi.marcarLeida(notificacion.id_notificacion)
    const posicion = recientes.value.findIndex((n) => n.id_notificacion === actualizada.id_notificacion)
    if (posicion >= 0) recientes.value[posicion] = actualizada
    noLeidas.value = Math.max(0, noLeidas.value - 1)
    return actualizada
  }

  async function marcarTodasLeidas() {
    await notificacionesApi.marcarTodasLeidas()
    recientes.value = recientes.value.map((n) => ({ ...n, leida: true }))
    noLeidas.value = 0
  }

  // Un fallo de red no debe molestar al usuario: se reintenta en el siguiente ciclo
  async function revisarNuevas() {
    const antes = noLeidas.value
    try {
      await actualizarConteo()
      if (noLeidas.value > antes) llegadas.value++
      if (noLeidas.value !== antes) await cargarRecientes()
    } catch {
      // Sin conexión o servicio caído: se conserva lo que ya se mostraba
    }
  }

  // Llegó un push con la app abierta o se tocó una notificación: se actualiza lo que se ve
  async function alLlegarNotificacion() {
    llegadas.value++
    await Promise.allSettled([actualizarConteo(), cargarRecientes()])
  }

  function iniciarSondeo() {
    if (temporizador) return
    revisarNuevas()
    cargarRecientes()
    temporizador = setInterval(revisarNuevas, INTERVALO_SONDEO_MS)
  }

  function detenerSondeo() {
    if (temporizador) clearInterval(temporizador)
    temporizador = null
  }

  // Al cerrar sesión no debe quedar nada de la persona anterior
  function limpiar() {
    detenerSondeo()
    recientes.value = []
    noLeidas.value = 0
    llegadas.value = 0
    errorRecientes.value = ''
  }

  return {
    recientes,
    noLeidas,
    llegadas,
    cargandoRecientes,
    errorRecientes,
    cargarRecientes,
    actualizarConteo,
    marcarLeida,
    marcarTodasLeidas,
    revisarNuevas,
    alLlegarNotificacion,
    iniciarSondeo,
    detenerSondeo,
    limpiar,
  }
})
