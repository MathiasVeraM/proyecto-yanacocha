import { createRouter, createWebHashHistory } from 'vue-router'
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
    // Título que se muestra en la barra superior
    titulo?: string
  }
}

// Primera pantalla a la que el usuario tiene acceso, igual que en la web; si no tiene ningún módulo, sus avisos.
// Los nombres de ruta de los módulos son los de ITEMS_NAVEGACION (los mismos que usa la web).
export function inicioMovil() {
  const auth = useAuthStore()
  const item = ITEMS_NAVEGACION.find((i) => auth.tieneAcceso(i.codigoServicio))
  return { name: item?.ruta ?? 'notificaciones' }
}

// Rutas de la app móvil: las mismas pestañas que la web, según los módulos del rol.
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
        redirect: inicioMovil,
        children: [
          {
            path: 'fichas',
            name: 'fichas',
            component: () => import('./views/FichasMovilView.vue'),
            meta: { modulo: MODULO_FICHAS_EJEMPLARES, titulo: 'Fichas de ejemplares' },
          },
          {
            path: 'fichas/:id(\\d+)',
            name: 'ficha-animal',
            component: () => import('./views/AnimalDetalleMovilView.vue'),
            props: true,
            meta: { modulo: MODULO_FICHAS_EJEMPLARES, titulo: 'Ficha del ejemplar' },
          },
          {
            // Hoy y Calendario son dos vistas de Planificación, con el estado del envío arriba
            path: 'planificacion',
            component: () => import('./views/PlanificacionMovilView.vue'),
            meta: { modulo: MODULO_PLANIFICACION, titulo: 'Planificación' },
            children: [
              {
                path: '',
                name: 'planificacion',
                component: () => import('./views/HoyMovilView.vue'),
              },
              {
                path: 'calendario',
                name: 'calendario',
                component: () => import('./views/CalendarioMovilView.vue'),
              },
            ],
          },
          {
            path: 'bienestar',
            name: 'bienestar',
            component: () => import('./views/BienestarMovilView.vue'),
            meta: { modulo: MODULO_ESTADISTICAS, titulo: 'Bienestar animal' },
          },
          {
            path: 'usuarios',
            name: 'usuarios',
            component: () => import('./views/UsuariosMovilView.vue'),
            meta: { modulo: MODULO_ACCESOS, titulo: 'Seguridad & usuarios' },
          },
          {
            // Todos los roles tienen sus avisos: no depende de ningún módulo
            path: 'avisos',
            name: 'notificaciones',
            component: () => import('./views/NotificacionesMovilView.vue'),
            meta: { titulo: 'Notificaciones' },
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
