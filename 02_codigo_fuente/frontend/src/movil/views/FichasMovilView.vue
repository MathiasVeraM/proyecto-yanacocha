<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, reactive, ref, watch } from 'vue'
import { consultas } from '@/compartido/api/consultas'
import { ApiError } from '@/compartido/api/http'
import { CLASES, ESTADOS_ANIMAL } from '@/compartido/config/animales'
import { useAuthStore } from '@/compartido/stores/auth'
import type { Animal, EstadoAnimal, Taxonomia } from '@/compartido/types/animales'
import TarjetaAnimalMovil from '../components/TarjetaAnimalMovil.vue'

const auth = useAuthStore()

const animales = ref<Animal[]>([])
const especies = ref<Taxonomia[]>([])
const cargando = ref(true)
const error = ref('')

const filtros = reactive({
  buscar: '',
  estado: '' as EstadoAnimal | '',
  clase: '',
})

const ESTADOS = Object.entries(ESTADOS_ANIMAL) as [EstadoAnimal, { label: string }][]

// Un botón por cada clase que tenga especies en el catálogo (Mamíferos, Aves, Reptiles…), en el mismo orden que la web
const clases = computed(() => {
  const presentes = new Set(especies.value.map((t) => t.clase).filter((c): c is string => !!c))
  const orden = Object.keys(CLASES)
  const posicion = (c: string) => (orden.includes(c) ? orden.indexOf(c) : orden.length)
  return [...presentes].sort((a, b) => posicion(a) - posicion(b) || a.localeCompare(b))
})

const hayFiltros = computed(() => !!(filtros.buscar.trim() || filtros.estado || filtros.clase))

// Evita que una respuesta lenta reemplace a la de filtros más recientes
let consultaActual = 0

async function cargarAnimales() {
  const id = ++consultaActual
  cargando.value = true
  error.value = ''
  try {
    // Si ya se vio esta lista, se muestra al instante y se confirma con la API por detrás
    const resultado = await consultas.animales(
      {
        buscar: filtros.buscar.trim() || undefined,
        estado: filtros.estado || undefined,
        clase: filtros.clase || undefined,
      },
      { alActualizar: (lista) => id === consultaActual && (animales.value = lista) },
    )
    if (id === consultaActual) animales.value = resultado
  } catch (e) {
    if (id === consultaActual) {
      error.value = e instanceof ApiError ? e.message : 'No se pudieron cargar los ejemplares'
    }
  } finally {
    if (id === consultaActual) cargando.value = false
  }
}

function limpiarFiltros() {
  filtros.buscar = ''
  filtros.estado = ''
  filtros.clase = ''
}

// El texto espera a que el usuario deje de escribir; los demás filtros se aplican al instante
let temporizador: ReturnType<typeof setTimeout> | undefined
watch(
  () => filtros.buscar,
  () => {
    clearTimeout(temporizador)
    temporizador = setTimeout(cargarAnimales, 300)
  },
)
watch(() => [filtros.estado, filtros.clase], cargarAnimales)

onMounted(() => {
  void cargarAnimales()
  // Sin el catálogo de especies solo se pierden los botones de clase
  consultas
    .especies()
    .then((lista) => (especies.value = lista))
    .catch(() => {})
})
onBeforeUnmount(() => clearTimeout(temporizador))
</script>

<template>
  <div class="vista">
    <div class="busqueda">
      <svg viewBox="0 0 24 24" aria-hidden="true"><path d="M11 4.5a6.5 6.5 0 1 0 0 13 6.5 6.5 0 0 0 0-13ZM16 16l4.5 4.5" /></svg>
      <input
        v-model="filtros.buscar"
        type="search"
        class="m-input"
        placeholder="Buscar por nombre, especie o código"
        aria-label="Buscar ejemplares"
        autocomplete="off"
      />
    </div>

    <div v-if="clases.length" class="chips" role="group" aria-label="Clase de animal">
      <button type="button" class="m-chip" :aria-pressed="filtros.clase === ''" @click="filtros.clase = ''">Todos</button>
      <button
        v-for="clase in clases"
        :key="clase"
        type="button"
        class="m-chip"
        :aria-pressed="filtros.clase === clase"
        @click="filtros.clase = filtros.clase === clase ? '' : clase"
      >
        {{ CLASES[clase] ?? clase }}
      </button>
    </div>

    <div class="fila">
      <select v-model="filtros.estado" class="m-input estado" aria-label="Estado del ejemplar">
        <option value="">Todos los estados</option>
        <option v-for="[valor, { label }] in ESTADOS" :key="valor" :value="valor">{{ label }}</option>
      </select>
      <p class="cuenta">{{ animales.length }} {{ animales.length === 1 ? 'ejemplar' : 'ejemplares' }}</p>
    </div>

    <p v-if="error" class="alert-error">{{ error }}</p>

    <p v-if="cargando && !animales.length" class="vacio">Cargando ejemplares…</p>
    <div v-else-if="!animales.length && !error" class="vacio">
      <p>{{ hayFiltros ? 'Ningún ejemplar coincide con los filtros.' : 'Todavía no hay ejemplares registrados.' }}</p>
      <button v-if="hayFiltros" type="button" class="m-btn m-btn-secundario" @click="limpiarFiltros">Quitar filtros</button>
    </div>
    <ul v-else class="lista">
      <li v-for="animal in animales" :key="animal.id_animal">
        <TarjetaAnimalMovil :animal="animal" />
      </li>
    </ul>

    <p v-if="auth.permisos.gestionarFichas" class="nota">
      Para registrar un ingreso o editar una ficha, usa la versión web.
    </p>
  </div>
</template>

<style scoped>
.vista {
  display: flex;
  flex-direction: column;
  gap: 12px;
  padding: 14px 16px 20px;
}

.busqueda {
  position: relative;
}

.busqueda svg {
  position: absolute;
  top: 50%;
  left: 14px;
  width: 20px;
  height: 20px;
  transform: translateY(-50%);
  fill: none;
  stroke: var(--color-text-muted);
  stroke-width: 1.8;
  stroke-linecap: round;
  stroke-linejoin: round;
  pointer-events: none;
}

.busqueda .m-input {
  padding-left: 44px;
}

/* Fila de botones que se desliza hacia los lados, sin ocupar varias líneas */
.chips {
  display: flex;
  gap: 8px;
  padding-bottom: 2px;
  margin: 0 -16px;
  padding-inline: 16px;
  overflow-x: auto;
  scrollbar-width: none;
}

.chips::-webkit-scrollbar {
  display: none;
}

.chips .m-chip {
  flex-shrink: 0;
}

.fila {
  display: flex;
  align-items: center;
  gap: 12px;
}

.estado {
  flex: 1;
  min-height: 46px;
}

.cuenta {
  flex-shrink: 0;
  color: var(--color-text-muted);
  font-size: 13px;
}

.lista {
  display: grid;
  gap: 10px;
  padding: 0;
  margin: 0;
  list-style: none;
}

.vacio {
  display: grid;
  justify-items: center;
  gap: 12px;
  padding: 36px 16px;
  color: var(--color-text-muted);
  text-align: center;
}

.nota {
  color: var(--color-text-muted);
  font-size: 12.5px;
  text-align: center;
}
</style>
