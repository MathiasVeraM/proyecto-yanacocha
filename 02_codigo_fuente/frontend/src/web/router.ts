import { createRouter, createWebHistory } from 'vue-router'
import {
  ITEMS_NAVEGACION,
  MODULO_ACCESOS,
  MODULO_ESTADISTICAS,
  MODULO_FICHAS_EJEMPLARES,
  MODULO_PLANIFICACION,
} from '@/compartido/config/modulos'
import { useAuthStore } from '@/compartido/stores/auth'

declare module 'vue-router' {
  interface RouteMeta {
    public?: boolean
    // Código de servicio que el usuario debe tener para entrar a la pantalla
    modulo?: string
  }
}

// Primera pantalla a la que el usuario tiene acceso; si no tiene ninguna, la de "sin acceso"
function rutaInicial() {
  const auth = useAuthStore()
  const item = ITEMS_NAVEGACION.find((i) => auth.tieneAcceso(i.codigoServicio))
  return { name: item?.ruta ?? 'sin-acceso' }
}

export function crearRouterWeb() {
  const router = createRouter({
    history: createWebHistory(import.meta.env.BASE_URL),
    routes: [
      {
        path: '/login',
        name: 'login',
        component: () => import('@/web/views/LoginView.vue'),
        meta: { public: true },
      },
      {
        path: '/',
        component: () => import('@/web/layouts/AppLayout.vue'),
        redirect: rutaInicial,
        children: [
          {
            // Catálogo y ficha anidados: así el menú marca "Fichas de ejemplares" también dentro de una ficha
            path: 'fichas',
            meta: { modulo: MODULO_FICHAS_EJEMPLARES },
            children: [
              {
                path: '',
                name: 'fichas',
                component: () => import('@/web/views/FichasView.vue'),
              },
              {
                path: ':id(\\d+)',
                name: 'ficha-animal',
                component: () => import('@/web/views/AnimalDetalleView.vue'),
                props: true,
              },
            ],
          },
          {
            path: 'planificacion',
            name: 'planificacion',
            component: () => import('@/web/views/PlanificacionView.vue'),
            meta: { modulo: MODULO_PLANIFICACION },
          },
          {
            path: 'bienestar',
            name: 'bienestar',
            component: () => import('@/web/views/BienestarView.vue'),
            meta: { modulo: MODULO_ESTADISTICAS },
          },
          {
            path: 'usuarios',
            name: 'usuarios',
            component: () => import('@/web/views/UsuariosView.vue'),
            meta: { modulo: MODULO_ACCESOS },
          },
          {
            // Todos los roles tienen su bandeja: no depende de ningún módulo
            path: 'notificaciones',
            name: 'notificaciones',
            component: () => import('@/web/views/NotificacionesView.vue'),
          },
          {
            path: 'sin-acceso',
            name: 'sin-acceso',
            component: () => import('@/web/views/SinAccesoView.vue'),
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
      return rutaInicial()
    }
    // Pantalla de un módulo sin permiso: se redirige a una a la que sí tenga acceso
    if (to.meta.modulo && !auth.tieneAcceso(to.meta.modulo)) {
      return rutaInicial()
    }
  })

  return router
}
