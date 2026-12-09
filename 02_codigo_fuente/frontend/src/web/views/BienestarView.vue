<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import EditorPonderaciones from '@/web/components/bienestar/EditorPonderaciones.vue'
import ListaBienestar from '@/web/components/bienestar/ListaBienestar.vue'
import PanelDetalle from '@/web/components/bienestar/PanelDetalle.vue'
import { bienestarApi } from '@/compartido/api/bienestar'
import { ApiError } from '@/compartido/api/http'
import type { ResumenBienestar } from '@/compartido/types/bienestar'

// Bienestar animal (HU-13): lista de animales (el detalle se abre en toda la pestaña) y ponderaciones
type Pestana = 'animales' | 'ponderaciones'

const route = useRoute()
const router = useRouter()

const pestana = ref<Pestana>(route.query.tab === 'ponderaciones' ? 'ponderaciones' : 'animales')
const animales = ref<ResumenBienestar[]>([])
const cargando = ref(true)
const error = ref('')
// Clave del detalle: cambia tras guardar ponderaciones para volver a cargarlo
const version = ref(0)

// Animal abierto: viene en la URL (?animal=) para que el botón atrás del navegador y el enlace de la ficha funcionen
const seleccionado = computed<number | null>(() => {
  const id = Number(route.query.animal)
  return pestana.value === 'animales' && Number.isInteger(id) && id > 0 ? id : null
})

const resumenSeleccionado = computed(
  () => animales.value.find((a) => a.id_animal === seleccionado.value) ?? null,
)

const resumen = computed(() => {
  const total = animales.value.length
  const enRiesgo = animales.value.filter((a) => a.estado === 'critico' || a.estado === 'en_riesgo').length
  if (!total) return 'Índice de bienestar por animal (modelo de los Cinco Dominios)'
  return `${total} ${total === 1 ? 'animal' : 'animales'} en el centro · ${enRiesgo} en riesgo o crítico`
})

async function cargar() {
  cargando.value = true
  error.value = ''
  try {
    animales.value = await bienestarApi.listar()
  } catch (e) {
    error.value = e instanceof ApiError ? e.message : 'No se pudo cargar el índice de bienestar'
  } finally {
    cargando.value = false
  }
}

function seleccionar(idAnimal: number) {
  router.push({ query: { ...route.query, animal: idAnimal } })
}

function volverALaLista() {
  router.push({ query: { ...route.query, animal: undefined } })
}

function cambiarPestana(nueva: Pestana) {
  pestana.value = nueva
  router.replace({ query: { tab: nueva === 'animales' ? undefined : nueva } })
}

function alGuardarPonderaciones() {
  version.value++
  cargar()
}

// Al abrir o cerrar un detalle se empieza arriba
watch(seleccionado, () => window.scrollTo({ top: 0 }))

onMounted(cargar)
</script>

<template>
  <!-- Con un animal abierto, el regreso a la lista va en la cabecera de la app (como en la ficha) -->
  <Teleport v-if="seleccionado" defer to="#cabecera-navegacion">
    <button type="button" class="volver" @click="volverALaLista">‹ Volver a la lista</button>
  </Teleport>

  <section class="bienestar">
    <!-- ---- Detalle de un animal: ocupa toda la pestaña ---- -->
    <template v-if="seleccionado">
      <PanelDetalle
        :key="`${seleccionado}-${version}`"
        :id-animal="seleccionado"
        :resumen="resumenSeleccionado"
      />
    </template>

    <!-- La lista se oculta (no se desmonta) para conservar la búsqueda y el filtro al volver -->
    <div v-show="!seleccionado">
      <header class="section-header">
        <div>
          <h1>Bienestar animal</h1>
          <p>{{ resumen }}</p>
        </div>
      </header>

      <div class="tabs" role="group" aria-label="Secciones de bienestar">
        <button
          type="button"
          :class="{ active: pestana === 'animales' }"
          :aria-pressed="pestana === 'animales'"
          @click="cambiarPestana('animales')"
        >
          Animales
        </button>
        <button
          type="button"
          :class="{ active: pestana === 'ponderaciones' }"
          :aria-pressed="pestana === 'ponderaciones'"
          @click="cambiarPestana('ponderaciones')"
        >
          Ponderaciones
        </button>
      </div>

      <template v-if="pestana === 'animales'">
        <p v-if="error" class="alert-error">{{ error }}</p>
        <p v-else-if="cargando && !animales.length" class="vacio">Cargando…</p>
        <p v-else-if="!animales.length" class="vacio">No hay animales en el centro.</p>
        <ListaBienestar v-else :animales="animales" @seleccionar="seleccionar" />
      </template>

      <EditorPonderaciones v-else @guardado="alGuardarPonderaciones" />
    </div>
  </section>
</template>

<style scoped>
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

.volver {
  border: none;
  background: none;
  padding: 0;
  font-size: 13px;
  color: var(--color-text-muted);
}

.volver:hover {
  color: var(--color-text);
}

.vacio {
  padding: 48px 16px;
  color: var(--color-text-muted);
  text-align: center;
}
</style>
