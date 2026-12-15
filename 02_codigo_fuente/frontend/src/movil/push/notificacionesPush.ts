// Push de la app móvil (Firebase Cloud Messaging, por el plugin de Capacitor).
//
// Flujo: al entrar con sesión se pide permiso, se crean los canales de Android, se obtiene el token
// FCM y se envía al servidor (el worker de notificaciones lo usa para entregar los push).
// Al cerrar sesión se da de baja el dispositivo. En el navegador (pnpm dev:movil) no hace nada.
import { Capacitor, type PluginListenerHandle } from '@capacitor/core'
import { Network } from '@capacitor/network'
import { PushNotifications } from '@capacitor/push-notifications'
import type { Router } from 'vue-router'
import { notificacionesApi } from '@/compartido/api/notificaciones'
import { useNotificacionesStore } from '@/compartido/stores/notificaciones'

// Deben coincidir con los id que envía el worker (worker_notificaciones/src/push/fcm.py) y con el
// canal predeterminado del AndroidManifest. Android no permite cambiar la importancia de un canal ya
// creado: si se modifica, hay que desinstalar la app.
const CANAL_ALTA = 'canal_critico'
const CANAL_NORMAL = 'canal_general'

let token: string | null = null
let registrado = false
let iniciado = false
let escuchas: PluginListenerHandle[] = []

async function crearCanales() {
  await PushNotifications.createChannel({
    id: CANAL_ALTA,
    name: 'Ingresos y decesos',
    description: 'Ingreso y deceso de ejemplares (prioridad alta)',
    importance: 4,
    visibility: 1,
    vibration: true,
    lights: true,
    lightColor: '#B2453C',
  })
  await PushNotifications.createChannel({
    id: CANAL_NORMAL,
    name: 'Avisos generales',
    description: 'Observaciones, alertas y diagnósticos críticos',
    importance: 3,
    visibility: 1,
  })
}

// Android 13 o superior pregunta al usuario; en versiones anteriores el permiso ya viene concedido
async function permisoConcedido(): Promise<boolean> {
  let estado = await PushNotifications.checkPermissions()
  if (estado.receive === 'prompt' || estado.receive === 'prompt-with-rationale') {
    estado = await PushNotifications.requestPermissions()
  }
  return estado.receive === 'granted'
}

// Si no hay conexión no pasa nada: se reintenta al volver la señal o al reabrir la app
async function registrarEnServidor() {
  if (!token || registrado) return
  try {
    await notificacionesApi.registrarDispositivo(token, 'android')
    registrado = true
  } catch {
    // Sin señal o servidor caído
  }
}

export const reintentarRegistroPush = registrarEnServidor

export async function iniciarPush(router: Router) {
  if (!Capacitor.isNativePlatform()) return
  if (iniciado) {
    // Ya estaba activo (la sesión anterior venció sin cerrar): el token se asocia al usuario actual
    registrado = false
    await registrarEnServidor()
    return
  }
  iniciado = true

  try {
    const notificaciones = useNotificacionesStore()
    escuchas = await Promise.all([
      PushNotifications.addListener('registration', ({ value }) => {
        token = value
        registrado = false
        void registrarEnServidor()
      }),
      PushNotifications.addListener('registrationError', (error) => {
        console.warn('No se pudo registrar el dispositivo para recibir push', error)
      }),
      // Con la app abierta Android no muestra el aviso: se actualiza la bandeja y el contador
      PushNotifications.addListener('pushNotificationReceived', () => {
        void notificaciones.alLlegarNotificacion()
      }),
      // El usuario tocó la notificación (con la app cerrada o en segundo plano)
      PushNotifications.addListener('pushNotificationActionPerformed', () => {
        void notificaciones.alLlegarNotificacion()
        void router.push({ name: 'notificaciones' })
      }),
      Network.addListener('networkStatusChange', ({ connected }) => {
        if (connected) void registrarEnServidor()
      }),
    ])

    await crearCanales()
    if (await permisoConcedido()) await PushNotifications.register()
  } catch (error) {
    iniciado = false
    console.warn('No se pudo iniciar el push', error)
  }
}

// Al cerrar sesión: debe llamarse ANTES de borrar el token de sesión, porque la baja del dispositivo lo necesita
export async function detenerPush() {
  if (!Capacitor.isNativePlatform()) return
  const tokenActual = token
  token = null
  registrado = false
  iniciado = false

  await Promise.allSettled(escuchas.map((escucha) => escucha.remove()))
  escuchas = []

  if (tokenActual) {
    // Si no hay señal, la baja falla; el unregister de abajo invalida el token y FCM lo rechazará después
    await notificacionesApi.desactivarDispositivo(tokenActual).catch(() => {})
  }
  // Invalida el token en Firebase: el siguiente usuario del teléfono recibe uno nuevo
  await PushNotifications.unregister().catch(() => {})
}
