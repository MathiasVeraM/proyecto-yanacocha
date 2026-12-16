<script setup lang="ts">
import { computed, ref } from 'vue'
import { ESTADOS_BIENESTAR, ORDEN_ESTADOS, indiceRedondeado } from '@/compartido/config/bienestar'
import { tiempoRelativo } from '@/compartido/utils/tiempoRelativo'
import type { EstadoBienestar, ResumenBienestar } from '@/compartido/types/bienestar'

// Animales del centro con su último índice, del más bajo al más alto. Al elegir uno se abre su detalle.
const props = defineProps<{ animales: ResumenBienestar[] }>()
const emit = defineEmits<{ seleccionar: [idAnimal: number] }>()

const busqueda = ref('')
const filtro = ref<EstadoBienestar | null>(null)

const normalizar = (texto: string) =>
  texto
    .normalize('NFD')
    .replace(/[̀-ͯ]/g, '')
    .toLowerCase()

const conteo = computed(() => {
  const totales = Object.fromEntries(ORDEN_ESTADOS.map((e) => [e, 0])) as Record<EstadoBienestar, number>
  for (const a of props.animales) totales[a.estado]++
  return totales
})

const filtrados = computed(() => {
  const texto = normalizar(busqueda.value.trim())
  return props.animales
    .filter((a) => !filtro.value || a.estado === filtro.value)
    .filter(
      (a) =>
        !texto ||
        [a.nombre, a.codigo_animal, a.nombre_comun, a.especie, a.nombre_recinto].some(
          (campo) => campo && normalizar(campo).includes(texto),
        ),
    )
    .sort(compararPorIndice)
})

// Del índice más bajo al más alto; los que no tienen índice van al final; empate: por nombre
function compararPorIndice(a: ResumenBienestar, b: ResumenBienestar) {
  if (a.indice !== null && b.indice !== null) {
    return a.indice - b.indice || (a.nombre ?? '').localeCompare(b.nombre ?? '')
  }
  if (a.indice === b.indice) return 0
  return a.indice === null ? 1 : -1
}

function alternarFiltro(estado: EstadoBienestar) {
  filtro.value = filtro.value === estado ? null : estado
}
</script>

<template>
  <section class="lista-bienestar">
    <div class="controles">
      <label for="buscar-bienestar" class="solo-lector">Buscar animal</label>
      <input
        id="buscar-bienestar"
        v-model="busqueda"
        type="search"
        class="input buscador"
        placeholder="Buscar por nombre, código, especie o recinto"
      />
      <fieldset class="filtros">
        <legend class="solo-lector">Filtrar por estado</legend>
        <button
          v-for="estado in ORDEN_ESTADOS"
          :key="estado"
          type="button"
          class="chip"
          :class="{ activo: filtro === estado }"
          :aria-pressed="filtro === estado"
          :disabled="conteo[estado] === 0 && filtro !== estado"
          @click="alternarFiltro(estado)"
        >
          <span class="punto" :style="{ background: ESTADOS_BIENESTAR[estado].texto }" />
          {{ ESTADOS_BIENESTAR[estado].label }} · {{ conteo[estado] }}
        </button>
      </fieldset>
    </div>

    <div class="tabla">
      <div class="fila cabecera" aria-hidden="true">
        <span>Animal</span>
        <span>Especie</span>
        <span>Recinto</span>
        <span>Confianza</span>
        <span>Actualizado</span>
        <span class="der">Índice</span>
        <span />
      </div>

      <p v-if="!filtrados.length" class="vacio">No hay animales que coincidan.</p>
      <ul v-else>
        <li v-for="a in filtrados" :key="a.id_animal">
          <button type="button" class="fila animal" @click="emit('seleccionar', a.id_animal)">
            <span class="nombre">
              <strong>
                {{ a.nombre ?? a.nombre_comun ?? 'Sin nombre' }}
                <span v-if="a.bandera_roja" class="bandera" title="Un dominio está por debajo de 40">⚑</span>
              </strong>
              <span class="mono">{{ a.codigo_animal }}</span>
            </span>
            <span class="texto">
              {{ a.nombre_comun ?? '—' }}
              <em v-if="a.especie">{{ a.especie }}</em>
            </span>
            <span class="texto">{{ a.nombre_recinto ?? '—' }}</span>
            <span class="texto">{{ a.estado === 'sin_datos' ? '—' : a.confianza }}</span>
            <span class="texto">{{ tiempoRelativo(a.fecha_calculo) }}</span>
            <span class="indice">
              <strong>{{ indiceRedondeado(a.indice) }}</strong>
              <span
                class="estado"
                :style="{ background: ESTADOS_BIENESTAR[a.estado].fondo, color: ESTADOS_BIENESTAR[a.estado].texto }"
              >
                {{ ESTADOS_BIENESTAR[a.estado].label }}
              </span>
            </span>
            <span class="flecha" aria-hidden="true">›</span>
          </button>
        </li>
      </ul>
    </div>

    <p class="nota">
      <span class="bandera">⚑</span> Bandera roja: algún dominio está por debajo de 40. El estado no pasa de «En riesgo»
      aunque el promedio sea alto. La lista se ordena del índice más bajo al más alto.
    </p>
  </section>
</template>

<style scoped>
.lista-bienestar {
  display: grid;
  gap: 14px;
}

.controles {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 12px;
}

.buscador {
  flex: 1 1 280px;
  max-width: 420px;
}

.filtros {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
  min-width: 0;
  padding: 0;
  border: none;
}

.solo-lector {
  position: absolute;
  width: 1px;
  height: 1px;
  overflow: hidden;
  clip: rect(0 0 0 0);
  white-space: nowrap;
}

.chip {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  padding: 6px 12px;
  border: 1px solid var(--color-border);
  border-radius: 999px;
  background: var(--color-surface);
  font-size: 12px;
}

.chip.activo {
  border-color: var(--color-text);
  background: var(--color-surface-alt);
  font-weight: 600;
}

.chip:disabled {
  opacity: 0.5;
}

.punto {
  width: 8px;
  height: 8px;
  border-radius: 50%;
}

.tabla {
  overflow: hidden;
  background: var(--color-surface);
  border: 1px solid var(--color-border);
  border-radius: var(--radius-lg);
}

.tabla ul {
  padding: 0;
  margin: 0;
  list-style: none;
}

.tabla li + li {
  border-top: 1px solid var(--color-border);
}

.fila {
  display: grid;
  grid-template-columns: minmax(160px, 1.3fr) minmax(150px, 1.3fr) minmax(120px, 1fr) 90px 120px 170px 20px;
  align-items: center;
  gap: 16px;
  width: 100%;
  padding: 12px 20px;
}

.cabecera {
  border-bottom: 1px solid var(--color-border);
  font-size: 12px;
  font-weight: 600;
  color: var(--color-text-muted);
}

.animal {
  border: none;
  background: none;
  text-align: left;
}

.animal:hover,
.animal:focus-visible {
  background: var(--color-surface-alt);
}

.animal:hover .flecha {
  color: var(--color-text);
}

.nombre {
  display: grid;
  gap: 2px;
  min-width: 0;
}

.nombre strong {
  font-size: 14px;
}

.mono {
  font-family: ui-monospace, monospace;
  font-size: 12px;
  color: var(--color-text-muted);
}

.texto {
  display: grid;
  min-width: 0;
  overflow: hidden;
  font-size: 13px;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.texto em {
  font-size: 12px;
  color: var(--color-text-muted);
}

.indice,
.der {
  justify-self: end;
}

.indice {
  display: flex;
  align-items: center;
  gap: 10px;
}

.indice strong {
  font-family: var(--font-serif);
  font-size: 22px;
}

.estado {
  min-width: 78px;
  padding: 2px 10px;
  border-radius: 999px;
  font-size: 11px;
  font-weight: 700;
  text-align: center;
  white-space: nowrap;
}

.flecha {
  font-size: 20px;
  color: var(--color-text-subtle);
}

.bandera {
  color: var(--color-danger);
}

.vacio {
  padding: 40px 16px;
  font-size: 13px;
  color: var(--color-text-muted);
  text-align: center;
}

.nota {
  font-size: 12px;
  color: var(--color-text-muted);
  line-height: 1.5;
}

@media (max-width: 1000px) {
  .fila {
    grid-template-columns: minmax(0, 1fr) auto 20px;
  }

  .fila > :nth-child(2),
  .fila > :nth-child(3),
  .fila > :nth-child(4),
  .fila > :nth-child(5) {
    display: none;
  }
}
</style>
