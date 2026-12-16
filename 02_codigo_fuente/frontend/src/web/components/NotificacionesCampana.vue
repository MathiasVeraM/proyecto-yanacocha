<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import { RouterLink, useRouter } from 'vue-router'
import ItemNotificacion from '@/compartido/components/ItemNotificacion.vue'
import { useNotificacionesStore } from '@/compartido/stores/notificaciones'
import { destinoDe } from '@/compartido/utils/destinoNotificacion'
import type { Notificacion } from '@/compartido/types/notificaciones'

const store = useNotificacionesStore()
const router = useRouter()

const raiz = ref<HTMLElement | null>(null)
const abierto = ref(false)

const textoContador = computed(() => (store.noLeidas > 99 ? '99+' : String(store.noLeidas)))

function alternar() {
  abierto.value = !abierto.value
  // Al abrir se pide lo último: puede haber llegado algo desde la última revisión
  if (abierto.value) store.cargarRecientes()
}

function cerrar() {
  abierto.value = false
}

async function abrir(notificacion: Notificacion) {
  try {
    await store.marcarLeida(notificacion)
  } catch {
    // Si no se pudo marcar como leída, igual se lleva al usuario a lo que originó el aviso
  }
  cerrar()
  const destino = destinoDe(notificacion)
  if (destino) router.push(destino)
}

async function marcarTodas() {
  try {
    await store.marcarTodasLeidas()
  } catch {
    store.errorRecientes = 'No se pudieron marcar como leídas'
  }
}

function alPulsarFuera(evento: PointerEvent) {
  if (abierto.value && raiz.value && !raiz.value.contains(evento.target as Node)) cerrar()
}

function alPulsarTecla(evento: KeyboardEvent) {
  if (evento.key === 'Escape') cerrar()
}

onMounted(() => {
  document.addEventListener('pointerdown', alPulsarFuera)
  document.addEventListener('keydown', alPulsarTecla)
})

onBeforeUnmount(() => {
  document.removeEventListener('pointerdown', alPulsarFuera)
  document.removeEventListener('keydown', alPulsarTecla)
})
</script>

<template>
  <div ref="raiz" class="campana">
    <button
      type="button"
      class="bell"
      :aria-label="store.noLeidas > 0 ? `Notificaciones, ${store.noLeidas} sin leer` : 'Notificaciones'"
      :aria-expanded="abierto"
      aria-haspopup="dialog"
      @click="alternar"
    >
      <svg viewBox="0 0 24 24" width="17" height="17" aria-hidden="true">
        <path d="M6 16v-5a6 6 0 1 1 12 0v5l1.5 2h-15L6 16Z" />
        <path d="M10 20.5a2.2 2.2 0 0 0 4 0" />
      </svg>
      <span v-if="store.noLeidas > 0" class="bell-badge" aria-hidden="true">{{ textoContador }}</span>
    </button>

    <div v-if="abierto" class="panel" role="dialog" aria-label="Notificaciones">
      <header class="panel-cabecera">
        <strong>Notificaciones</strong>
        <button type="button" class="enlace" :disabled="store.noLeidas === 0" @click="marcarTodas">
          Marcar todas como leídas
        </button>
      </header>

      <p v-if="store.errorRecientes" class="alert-error panel-error">{{ store.errorRecientes }}</p>

      <p v-if="store.cargandoRecientes && store.recientes.length === 0" class="vacio">Cargando…</p>
      <p v-else-if="store.recientes.length === 0 && !store.errorRecientes" class="vacio">
        No tienes notificaciones
      </p>
      <ul v-else class="lista">
        <li v-for="n in store.recientes" :key="n.id_notificacion">
          <ItemNotificacion :notificacion="n" compacta @abrir="abrir(n)" />
        </li>
      </ul>

      <footer class="panel-pie">
        <RouterLink :to="{ name: 'notificaciones' }" @click="cerrar">Ver todas las notificaciones</RouterLink>
      </footer>
    </div>
  </div>
</template>

<style scoped>
.campana {
  position: relative;
}

/* Campana: botón claro, bien redondeado y con sombra suave */
.bell {
  position: relative;
  display: grid;
  place-items: center;
  width: 38px;
  height: 38px;
  background: var(--color-surface);
  border: 1px solid var(--color-border-strong);
  border-radius: 12px;
  color: var(--color-text);
  box-shadow: 0 1px 3px rgba(35, 40, 31, 0.06);
}

.bell:hover,
.bell[aria-expanded='true'] {
  background: var(--color-surface-alt);
}

.bell svg {
  fill: none;
  stroke: currentColor;
  stroke-width: 1.7;
  stroke-linecap: round;
  stroke-linejoin: round;
}

.bell-badge {
  position: absolute;
  top: -5px;
  right: -5px;
  min-width: 17px;
  height: 17px;
  padding: 0 4px;
  border-radius: 9px;
  background: var(--color-danger);
  color: #fff;
  font-size: 10px;
  font-weight: 700;
  line-height: 17px;
  text-align: center;
}

.panel {
  position: absolute;
  z-index: 30;
  top: calc(100% + 6px);
  right: 0;
  display: flex;
  flex-direction: column;
  width: 380px;
  max-width: calc(100vw - 24px);
  max-height: min(560px, calc(100dvh - 90px));
  overflow: hidden;
  border: 1px solid var(--color-border);
  border-radius: var(--radius-md);
  background: var(--color-surface);
  box-shadow: var(--shadow-card);
}

.panel-cabecera {
  display: flex;
  flex-shrink: 0;
  justify-content: space-between;
  align-items: center;
  gap: 12px;
  padding: 12px 14px;
  border-bottom: 1px solid var(--color-border);
  font-size: 13px;
}

.enlace {
  padding: 0;
  border: 0;
  background: none;
  color: var(--color-primary);
  font-size: 12px;
  font-weight: 500;
}

.enlace:hover:not(:disabled) {
  text-decoration: underline;
}

.panel-error {
  margin: 8px 14px 0;
}

.lista {
  flex: 1;
  min-height: 0;
  padding: 0;
  margin: 0;
  overflow-y: auto;
  list-style: none;
}

.lista li + li {
  border-top: 1px solid var(--color-border);
}

.vacio {
  padding: 28px 14px;
  color: var(--color-text-muted);
  font-size: 13px;
  text-align: center;
}

.panel-pie {
  flex-shrink: 0;
  padding: 10px 14px;
  border-top: 1px solid var(--color-border);
  font-size: 12px;
  font-weight: 500;
  text-align: center;
}

.panel-pie a {
  color: var(--color-primary);
}

.panel-pie a:hover {
  text-decoration: underline;
}
</style>
