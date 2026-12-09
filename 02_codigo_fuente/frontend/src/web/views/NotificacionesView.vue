<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import ItemNotificacion from '@/compartido/components/ItemNotificacion.vue'
import { notificacionesApi } from '@/compartido/api/notificaciones'
import { ApiError } from '@/compartido/api/http'
import { useNotificacionesStore } from '@/compartido/stores/notificaciones'
import { destinoDe } from '@/compartido/utils/destinoNotificacion'
import type { Notificacion } from '@/compartido/types/notificaciones'

const TAMANO_PAGINA = 20

const store = useNotificacionesStore()
const router = useRouter()

type Filtro = 'todas' | 'no-leidas'

const filtro = ref<Filtro>('todas')
const notificaciones = ref<Notificacion[]>([])
const hayMas = ref(false)
const cargando = ref(true)
const cargandoMas = ref(false)
const error = ref('')

const soloNoLeidas = computed(() => filtro.value === 'no-leidas')
const resumen = computed(() => (store.noLeidas === 0 ? 'Estás al día' : `${store.noLeidas} sin leer`))

function mensajeDe(e: unknown, porDefecto: string) {
  return e instanceof ApiError ? e.message : porDefecto
}

async function cargar() {
  cargando.value = true
  error.value = ''
  try {
    const pagina = await notificacionesApi.listar({ soloNoLeidas: soloNoLeidas.value, limite: TAMANO_PAGINA })
    notificaciones.value = pagina
    hayMas.value = pagina.length === TAMANO_PAGINA
  } catch (e) {
    error.value = mensajeDe(e, 'No se pudieron cargar las notificaciones')
  } finally {
    cargando.value = false
  }
}

async function cargarMas() {
  cargandoMas.value = true
  error.value = ''
  try {
    const pagina = await notificacionesApi.listar({
      soloNoLeidas: soloNoLeidas.value,
      limite: TAMANO_PAGINA,
      desplazamiento: notificaciones.value.length,
    })
    notificaciones.value.push(...pagina)
    hayMas.value = pagina.length === TAMANO_PAGINA
  } catch (e) {
    error.value = mensajeDe(e, 'No se pudieron cargar más notificaciones')
  } finally {
    cargandoMas.value = false
  }
}

function cambiarFiltro(nuevo: Filtro) {
  if (filtro.value === nuevo) return
  filtro.value = nuevo
  cargar()
}

async function abrir(notificacion: Notificacion) {
  try {
    const actualizada = await store.marcarLeida(notificacion)
    const posicion = notificaciones.value.findIndex((n) => n.id_notificacion === actualizada.id_notificacion)
    if (posicion >= 0) notificaciones.value[posicion] = actualizada
  } catch {
    // Si no se pudo marcar como leída, igual se lleva al usuario a lo que originó el aviso
  }
  const destino = destinoDe(notificacion)
  if (destino) router.push(destino)
}

async function marcarTodas() {
  error.value = ''
  try {
    await store.marcarTodasLeidas()
    if (soloNoLeidas.value) {
      notificaciones.value = []
      hayMas.value = false
    } else {
      notificaciones.value = notificaciones.value.map((n) => ({ ...n, leida: true }))
    }
  } catch (e) {
    error.value = mensajeDe(e, 'No se pudieron marcar como leídas')
  }
}

onMounted(() => {
  cargar()
  // El contador de la campana se alinea con lo que se ve aquí
  store.actualizarConteo().catch(() => {})
})
</script>

<template>
  <section class="notificaciones">
    <header class="section-header">
      <div>
        <h1>Notificaciones</h1>
        <p>{{ resumen }}</p>
      </div>
      <button type="button" class="btn btn-secondary" :disabled="store.noLeidas === 0" @click="marcarTodas">
        Marcar todas como leídas
      </button>
    </header>

    <div class="tabs" role="group" aria-label="Filtrar notificaciones">
      <button
        type="button"
        :class="{ active: filtro === 'todas' }"
        :aria-pressed="filtro === 'todas'"
        @click="cambiarFiltro('todas')"
      >
        Todas
      </button>
      <button
        type="button"
        :class="{ active: filtro === 'no-leidas' }"
        :aria-pressed="filtro === 'no-leidas'"
        @click="cambiarFiltro('no-leidas')"
      >
        No leídas
      </button>
    </div>

    <p v-if="error" class="alert-error">{{ error }}</p>

    <div class="bandeja">
      <p v-if="cargando" class="vacio">Cargando notificaciones…</p>
      <p v-else-if="notificaciones.length === 0" class="vacio">
        {{ soloNoLeidas ? 'No tienes notificaciones sin leer' : 'No tienes notificaciones' }}
      </p>
      <ul v-else class="lista">
        <li v-for="n in notificaciones" :key="n.id_notificacion">
          <ItemNotificacion :notificacion="n" @abrir="abrir(n)" />
        </li>
      </ul>

      <div v-if="hayMas && !cargando" class="mas">
        <button type="button" class="btn btn-secondary" :disabled="cargandoMas" @click="cargarMas">
          {{ cargandoMas ? 'Cargando…' : 'Cargar más' }}
        </button>
      </div>
    </div>
  </section>
</template>

<style scoped>
.notificaciones {
  max-width: 820px;
  margin: 0 auto;
}

.section-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 12px;
  margin-bottom: 16px;
}

.section-header h1 {
  font-size: 16px;
  font-weight: 700;
}

.section-header p {
  margin-top: 2px;
  font-size: 12px;
  color: var(--color-text-muted);
}

.tabs {
  display: inline-flex;
  gap: 4px;
  padding: 4px;
  margin-bottom: 16px;
  background: var(--color-surface);
  border: 1px solid var(--color-border);
  border-radius: var(--radius-md);
}

.tabs button {
  padding: 7px 14px;
  border: none;
  border-radius: var(--radius-sm);
  background: none;
  font-size: 12px;
  font-weight: 500;
}

.tabs button.active {
  background: var(--color-primary);
  color: #fff;
}

.alert-error {
  margin-bottom: 12px;
}

.bandeja {
  overflow: hidden;
  background: var(--color-surface);
  border: 1px solid var(--color-border);
  border-radius: var(--radius-lg);
}

.lista {
  padding: 0;
  margin: 0;
  list-style: none;
}

.lista li + li {
  border-top: 1px solid var(--color-border);
}

.vacio {
  padding: 48px 16px;
  color: var(--color-text-muted);
  text-align: center;
}

.mas {
  display: flex;
  justify-content: center;
  padding: 12px;
  border-top: 1px solid var(--color-border);
}
</style>
