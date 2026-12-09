<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import { RouterLink, RouterView, useRoute, useRouter } from 'vue-router'
import { App } from '@capacitor/app'
import logoIcono from '@/compartido/assets/images/logo-yanacocha-icono.png'
import UserAvatar from '@/compartido/components/UserAvatar.vue'
import { ITEMS_NAVEGACION, MODULO_PLANIFICACION } from '@/compartido/config/modulos'
import { useAuthStore } from '@/compartido/stores/auth'
import { useNotificacionesStore } from '@/compartido/stores/notificaciones'
import { useRolesStore } from '@/compartido/stores/roles'
import MenuUsuarioMovil from '../components/MenuUsuarioMovil.vue'
import { ICONOS_MODULO } from '../config/navegacion'
import { iniciarPush, reintentarRegistroPush } from '../push/notificacionesPush'
import { useActividadesMovilStore } from '../stores/actividades'
import { useSincronizacionStore } from '../stores/sincronizacion'

const router = useRouter()
const route = useRoute()
const auth = useAuthStore()
const actividades = useActividadesMovilStore()
const sync = useSincronizacionStore()
const notificaciones = useNotificacionesStore()
const roles = useRolesStore()

// Mismas pestañas que la web: solo los módulos a los que el rol tiene acceso
const pestanas = computed(() => ITEMS_NAVEGACION.filter((item) => auth.tieneAcceso(item.codigoServicio)))
const conPlanificacion = computed(() => auth.tieneAcceso(MODULO_PLANIFICACION))

const titulo = computed(() => route.meta.titulo ?? 'Yanacocha')
const correo = computed(() => auth.payload?.sub ?? '')
const menuAbierto = ref(false)

let escucha: { remove: () => Promise<void> } | null = null

onMounted(async () => {
  roles.cargar().catch(() => {
    // Sin el catálogo de roles, el menú de usuario muestra "—"
  })
  notificaciones.iniciarSondeo()
  void iniciarPush(router)

  if (conPlanificacion.value) {
    // Al confirmar el servidor lo enviado, se deja como hecho y se trae lo último
    await sync.iniciar((confirmadas) => {
      actividades.confirmarCompletadas(confirmadas)
      void actividades.cargar()
    })
    void actividades.cargar()
  }

  // Al volver a la app (segundo plano → primer plano) se reintenta y se refresca
  try {
    escucha = await App.addListener('appStateChange', ({ isActive }) => {
      if (!isActive) return
      void notificaciones.revisarNuevas()
      void reintentarRegistroPush()
      if (!conPlanificacion.value) return
      void sync.sincronizar()
      void actividades.cargar()
    })
  } catch {
    // En el navegador no aplica
  }
})

onBeforeUnmount(() => {
  void escucha?.remove()
  notificaciones.detenerSondeo()
})
</script>

<template>
  <div class="app">
    <header class="barra">
      <img :src="logoIcono" alt="" class="logo" />
      <h1 class="titulo">{{ titulo }}</h1>

      <RouterLink
        :to="{ name: 'notificaciones' }"
        class="boton-barra"
        :aria-label="notificaciones.noLeidas > 0 ? `Notificaciones, ${notificaciones.noLeidas} sin leer` : 'Notificaciones'"
      >
        <svg viewBox="0 0 24 24" aria-hidden="true">
          <path d="M6 16v-5a6 6 0 1 1 12 0v5l1.5 2h-15L6 16ZM10 20.5a2.2 2.2 0 0 0 4 0" />
        </svg>
        <b v-if="notificaciones.noLeidas" class="contador" aria-hidden="true">
          {{ notificaciones.noLeidas > 99 ? '99+' : notificaciones.noLeidas }}
        </b>
      </RouterLink>

      <button type="button" class="boton-barra avatar" aria-label="Menú de usuario" @click="menuAbierto = true">
        <UserAvatar :nombre="correo" />
      </button>
    </header>

    <main class="contenido">
      <RouterView />
    </main>

    <nav v-if="pestanas.length" class="pestanas" aria-label="Módulos">
      <RouterLink
        v-for="item in pestanas"
        :key="item.ruta"
        :to="{ name: item.ruta }"
        class="pestana"
        :class="{ activa: route.meta.modulo === item.codigoServicio }"
      >
        <span class="icono">
          <svg viewBox="0 0 24 24" aria-hidden="true">
            <path :d="ICONOS_MODULO[item.ruta]?.icono ?? ''" />
          </svg>
        </span>
        {{ ICONOS_MODULO[item.ruta]?.corto ?? item.label }}
      </RouterLink>
    </nav>

    <MenuUsuarioMovil v-if="menuAbierto" @cerrar="menuAbierto = false" />
  </div>
</template>

<style scoped>
.app {
  display: flex;
  flex-direction: column;
  height: 100dvh;
  background: var(--color-bg);
}

/* Barra superior: clara, como la de la versión web */
.barra {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: calc(8px + env(safe-area-inset-top)) 14px 8px 16px;
  background: var(--color-surface);
  border-bottom: 1px solid var(--color-border);
}

.logo {
  width: 30px;
  height: 30px;
  object-fit: contain;
}

.titulo {
  flex: 1;
  min-width: 0;
  overflow: hidden;
  font-family: var(--font-serif);
  font-size: 19px;
  font-weight: 600;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.boton-barra {
  position: relative;
  display: grid;
  place-items: center;
  flex-shrink: 0;
  width: 44px;
  height: 44px;
  border: 1px solid var(--color-border-strong);
  border-radius: 14px;
  background: var(--color-surface);
  color: var(--color-text);
  box-shadow: 0 1px 3px rgba(35, 40, 31, 0.06);
}

.boton-barra:active {
  background: var(--color-surface-alt);
}

.boton-barra svg {
  width: 22px;
  height: 22px;
  fill: none;
  stroke: currentColor;
  stroke-width: 1.7;
  stroke-linecap: round;
  stroke-linejoin: round;
}

.boton-barra.avatar {
  padding: 0;
}

.boton-barra.avatar :deep(.avatar) {
  width: 34px;
  height: 34px;
  border-radius: 11px;
  font-size: 12px;
}

.contador {
  position: absolute;
  top: -6px;
  right: -6px;
  min-width: 19px;
  height: 19px;
  padding: 0 5px;
  border-radius: 999px;
  background: var(--color-danger);
  border: 2px solid var(--color-surface);
  color: #fff;
  font-size: 10px;
  line-height: 15px;
  text-align: center;
}

.contenido {
  flex: 1;
  min-height: 0;
  overflow-y: auto;
}

/* Barra inferior: una pestaña por módulo, igual que el menú lateral de la web */
.pestanas {
  display: flex;
  background: var(--color-surface);
  border-top: 1px solid var(--color-border);
  padding-bottom: env(safe-area-inset-bottom);
}

.pestana {
  flex: 1;
  min-width: 0;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 3px;
  min-height: 62px;
  font-size: 11.5px;
  font-weight: 600;
  color: var(--color-text-muted);
}

.icono {
  display: grid;
  place-items: center;
  width: 54px;
  height: 30px;
  border-radius: 999px;
  transition: background-color 0.15s;
}

.pestana.activa {
  color: var(--color-primary);
}

.pestana.activa .icono {
  background: var(--color-primary-soft);
}

.pestana svg {
  width: 23px;
  height: 23px;
  fill: none;
  stroke: currentColor;
  stroke-width: 1.8;
  stroke-linecap: round;
  stroke-linejoin: round;
}
</style>
