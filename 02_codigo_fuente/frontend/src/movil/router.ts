import { createRouter, createWebHashHistory } from 'vue-router'
import { MODULO_PLANIFICACION } from '@/compartido/config/modulos'
import { useAuthStore } from '@/compartido/stores/auth'

// Pantalla de inicio según el rol: quien no usa Planificación (por ejemplo, Veterinaria) solo ve sus avisos
export function inicioMovil() {
  return { name: useAuthStore().tieneAcceso(MODULO_PLANIFICACION) ? 'actividades' : 'notificaciones' }
}

// Rutas de la app móvil: pocas pantallas y planas (todo a máximo unos toques de la principal).
// Hash en vez de historial HTML5: el WebView de Android no tiene servidor que resuelva rutas.
export function crearRouterMovil() {
  const router = createRouter({
    history: createWebHashHistory(),
    routes: [
      {
        path: '/login',
        name: 'login',
        component: () => import('./views/LoginMovilView.vue'),
        meta: { public: true },
      },
      {
        path: '/',
        component: () => import('./layouts/LayoutMovil.vue'),
        children: [
          {
            path: '',
            name: 'actividades',
            component: () => import('./views/HoyMovilView.vue'),
            meta: { modulo: MODULO_PLANIFICACION },
          },
          {
            path: 'calendario',
            name: 'calendario',
            component: () => import('./views/CalendarioMovilView.vue'),
            meta: { modulo: MODULO_PLANIFICACION },
          },
          {
            path: 'envio',
            name: 'envio',
            component: () => import('./views/EnvioMovilView.vue'),
            meta: { modulo: MODULO_PLANIFICACION },
          },
          {
            // Todos los roles tienen sus avisos: no depende de ningún módulo
            path: 'avisos',
            name: 'notificaciones',
            component: () => import('./views/NotificacionesMovilView.vue'),
          },
        ],
      },
      { path: '/:pathMatch(.*)*', redirect: '/' },
    ],
  })

  router.beforeEach((to) => {
    const auth = useAuthStore()
    if (!to.meta.public && !auth.isAuthenticated) {
      auth.logout()
      return { name: 'login' }
    }
    if (to.name === 'login' && auth.isAuthenticated) {
      return inicioMovil()
    }
    // Pantalla de un módulo sin permiso: se lleva al usuario a la que sí tiene
    if (to.meta.modulo && !auth.tieneAcceso(to.meta.modulo)) {
      return inicioMovil()
    }
  })

  return router
}
