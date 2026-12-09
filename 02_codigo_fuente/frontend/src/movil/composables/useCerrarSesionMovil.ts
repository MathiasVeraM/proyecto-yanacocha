import { useRouter } from 'vue-router'
import { useAuthStore } from '@/compartido/stores/auth'
import { useNotificacionesStore } from '@/compartido/stores/notificaciones'
import { detenerPush } from '../push/notificacionesPush'
import { useActividadesMovilStore } from '../stores/actividades'
import { useSincronizacionStore } from '../stores/sincronizacion'

// Cierra la sesión de la app móvil. Lo que quedó sin enviar se conserva en el teléfono y se envía al volver a entrar.
export function useCerrarSesionMovil() {
  const router = useRouter()
  const auth = useAuthStore()
  const actividades = useActividadesMovilStore()
  const sync = useSincronizacionStore()
  const notificaciones = useNotificacionesStore()

  return async function cerrarSesion() {
    // Primero el push, con la sesión todavía vigente: así el teléfono deja de recibir los avisos de este usuario
    await detenerPush()
    await sync.detener()
    actividades.limpiar()
    notificaciones.limpiar()
    auth.logout()
    router.push({ name: 'login' })
  }
}
