<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import { useRouter } from 'vue-router'
import { ApiError } from '@/compartido/api/http'
import { notificacionesApi } from '@/compartido/api/notificaciones'
import ItemNotificacion from '@/compartido/components/ItemNotificacion.vue'
import { MODULO_PLANIFICACION } from '@/compartido/config/modulos'
import { useAuthStore } from '@/compartido/stores/auth'
import { useNotificacionesStore } from '@/compartido/stores/notificaciones'
import type { Notificacion } from '@/compartido/types/notificaciones'
import { useCerrarSesionMovil } from '../composables/useCerrarSesionMovil'

const TAMANO_PAGINA = 20

const store = useNotificacionesStore()
const auth = useAuthStore()
const router = useRouter()
const cerrarSesion = useCerrarSesionMovil()

type Filtro = 'todas' | 'no-leidas'

const filtro = ref<Filtro>('todas')
const notificaciones = ref<Notificacion[]>([])
const hayMas = ref(false)
const cargando = ref(true)
const cargandoMas = ref(false)
const error = ref('')

const soloNoLeidas = computed(() => filtro.value === 'no-leidas')
const conPlanificacion = computed(() => auth.tieneAcceso(MODULO_PLANIFICACION))
const resumen = computed(() => (store.noLeidas === 0 ? 'Estás al día' : `${store.noLeidas} sin leer`))

function mensajeDe(e: unknown, porDefecto: string) {
  return e instanceof ApiError ? e.message : porDefecto
}

// `silencioso`: recarga sin mostrar "Cargando…" (cuando llega una notificación nueva con la lista a la vista)
async function cargar(silencioso = false) {
  if (!silencioso) cargando.value = true
  error.value = ''
  try {
    const pagina = await notificacionesApi.listar({ soloNoLeidas: soloNoLeidas.value, limite: TAMANO_PAGINA })
    notificaciones.value = pagina
    hayMas.value = pagina.length === TAMANO_PAGINA
  } catch (e) {
    error.value = mensajeDe(e, 'No se pudieron cargar los avisos')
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
    error.value = mensajeDe(e, 'No se pudieron cargar más avisos')
  } finally {
    cargandoMas.value = false
  }
}

function cambiarFiltro(nuevo: Filtro) {
  if (filtro.value === nuevo) return
  filtro.value = nuevo
  void cargar()
}

async function abrir(notificacion: Notificacion) {
  try {
    const actualizada = await store.marcarLeida(notificacion)
    const posicion = notificaciones.value.findIndex((n) => n.id_notificacion === actualizada.id_notificacion)
    if (posicion >= 0) notificaciones.value[posicion] = actualizada
  } catch {
    // Sin señal: el aviso se marcará como leído cuando se pueda
  }
  // Las observaciones llevan a las actividades; el resto de avisos no tiene pantalla en el móvil
  if (conPlanificacion.value && notificacion.tipo.startsWith('observacion.')) {
    void router.push({ name: 'actividades' })
  }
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
    error.value = mensajeDe(e, 'No se pudieron marcar como leídos')
  }
}

onMounted(() => {
  void cargar()
  store.actualizarConteo().catch(() => {})
})

// Llegó un push o el sondeo detectó algo nuevo mientras esta pantalla está a la vista
watch(
  () => store.llegadas,
  () => void cargar(true),
)
</script>

<template>
  <div class="vista">
    <header class="cabecera">
      <div>
        <h1>Avisos</h1>
        <p class="sutil">{{ resumen }}</p>
      </div>
      <button type="button" class="m-btn m-btn-secundario" :disabled="store.noLeidas === 0" @click="marcarTodas">
        Marcar leídos
      </button>
    </header>

    <div class="filtros" role="group" aria-label="Filtrar avisos">
      <button type="button" class="m-chip" :aria-pressed="filtro === 'todas'" @click="cambiarFiltro('todas')">
        Todos
      </button>
      <button type="button" class="m-chip" :aria-pressed="filtro === 'no-leidas'" @click="cambiarFiltro('no-leidas')">
        No leídos
      </button>
    </div>

    <p v-if="error" class="alert-error">{{ error }}</p>

    <div class="bandeja">
      <p v-if="cargando" class="vacio">Cargando avisos…</p>
      <p v-else-if="notificaciones.length === 0" class="vacio">
        {{ soloNoLeidas ? 'No tienes avisos sin leer' : 'Todavía no tienes avisos' }}
      </p>
      <ul v-else class="lista">
        <li v-for="n in notificaciones" :key="n.id_notificacion">
          <ItemNotificacion :notificacion="n" @abrir="abrir(n)" />
        </li>
      </ul>

      <div v-if="hayMas && !cargando" class="mas">
        <button type="button" class="m-btn m-btn-secundario" :disabled="cargandoMas" @click="cargarMas">
          {{ cargandoMas ? 'Cargando…' : 'Cargar más' }}
        </button>
      </div>
    </div>

    <!-- Quien no usa Planificación no tiene la pestaña de Envío, donde está el cierre de sesión -->
    <section v-if="!conPlanificacion" class="cuenta">
      <p class="sutil">Sesión: {{ auth.payload?.sub }}</p>
      <button type="button" class="m-btn m-btn-secundario m-btn-bloque" @click="cerrarSesion">Cerrar sesión</button>
    </section>
  </div>
</template>

<style scoped>
.vista {
  display: flex;
  flex-direction: column;
  gap: 14px;
  padding: 16px;
}

.cabecera {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 12px;
}

h1 {
  font-family: var(--font-serif);
  font-size: 26px;
  font-weight: 600;
}

.sutil {
  font-size: 13px;
  color: var(--color-text-muted);
}

.cabecera .m-btn {
  min-height: 44px;
  padding: 0 14px;
  font-size: 14px;
}

.filtros {
  display: flex;
  gap: 8px;
}

.bandeja {
  overflow: hidden;
  background: var(--color-surface);
  border: 1px solid var(--color-border);
  border-radius: var(--radius-md);
}

.lista {
  padding: 0;
  margin: 0;
  list-style: none;
}

.lista li + li {
  border-top: 1px solid var(--color-border);
}

/* En el teléfono el texto va un poco más grande que en la web */
.lista :deep(.titulo) {
  font-size: 15px;
}

.lista :deep(.cuerpo) {
  font-size: 14px;
}

.lista :deep(.pie) {
  font-size: 12px;
}

.vacio {
  padding: 40px 16px;
  color: var(--color-text-muted);
  text-align: center;
}

.mas {
  display: flex;
  justify-content: center;
  padding: 12px;
  border-top: 1px solid var(--color-border);
}

.cuenta {
  display: flex;
  flex-direction: column;
  gap: 8px;
  margin-top: 8px;
}
</style>
