<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import { ESTADOS_BIENESTAR, fechaCorta, fechaHora, indiceRedondeado } from '@/compartido/config/bienestar'
import type { EstadoBienestar, PuntoHistorialBienestar } from '@/compartido/types/bienestar'

// Tendencia del índice (0 a 100) con las franjas de cada estado de fondo. Una sola serie: sin leyenda.
const props = defineProps<{ puntos: PuntoHistorialBienestar[] }>()

const ALTO = 220
const M = { arriba: 10, derecha: 78, abajo: 26, izquierda: 30 }

// El SVG usa el ancho real del contenedor: así el texto no se agranda ni se achica con la pantalla
const contenedor = ref<HTMLDivElement | null>(null)
const ANCHO = ref(640)
const PLOT_ANCHO = computed(() => ANCHO.value - M.izquierda - M.derecha)
let observador: ResizeObserver | null = null
onMounted(() => {
  if (!contenedor.value) return
  observador = new ResizeObserver(([entrada]) => {
    if (entrada) ANCHO.value = Math.max(320, Math.round(entrada.contentRect.width))
  })
  observador.observe(contenedor.value)
})
onBeforeUnmount(() => observador?.disconnect())
const PLOT_ALTO = ALTO - M.arriba - M.abajo
const UN_DIA = 86_400_000

const FRANJAS: { estado: EstadoBienestar; desde: number; hasta: number }[] = [
  { estado: 'bueno', desde: 80, hasta: 100 },
  { estado: 'aceptable', desde: 60, hasta: 80 },
  { estado: 'en_riesgo', desde: 40, hasta: 60 },
  { estado: 'critico', desde: 0, hasta: 40 },
]

const y = (valor: number) => M.arriba + PLOT_ALTO * (1 - valor / 100)

const tiempos = computed(() => props.puntos.map((p) => new Date(p.fecha_calculo).getTime()))

const dominio = computed(() => {
  const lista = tiempos.value
  if (!lista.length) return { min: 0, max: 1 }
  const min = Math.min(...lista)
  const max = Math.max(...lista)
  // Un solo cálculo: se centra en un margen de un día a cada lado
  return min === max ? { min: min - UN_DIA, max: max + UN_DIA } : { min, max }
})

function x(tiempo: number) {
  const { min, max } = dominio.value
  return M.izquierda + ((tiempo - min) / (max - min)) * PLOT_ANCHO.value
}

const marcas = computed(() =>
  props.puntos.map((p) => ({ punto: p, x: x(new Date(p.fecha_calculo).getTime()), y: p.indice === null ? null : y(p.indice) })),
)

// Los cálculos sin índice (sin datos) cortan la línea
const trazo = computed(() => {
  let d = ''
  let abierto = false
  for (const m of marcas.value) {
    if (m.y === null) {
      abierto = false
      continue
    }
    d += `${abierto ? 'L' : 'M'}${m.x.toFixed(1)},${m.y.toFixed(1)}`
    abierto = true
  }
  return d
})

const etiquetasX = computed(() => {
  const { min, max } = dominio.value
  const medio = (min + max) / 2
  return [min, medio, max].map((t) => ({ x: x(t), texto: fechaCorta(new Date(t).toISOString()) }))
})

// ---- Capa de hover: el punto más cercano al cursor ----
const svg = ref<SVGSVGElement | null>(null)
const activo = ref<number | null>(null)

function mover(evento: PointerEvent) {
  if (!svg.value || !marcas.value.length) return
  const caja = svg.value.getBoundingClientRect()
  const cursor = ((evento.clientX - caja.left) / caja.width) * ANCHO.value
  let mejor = 0
  let distancia = Infinity
  marcas.value.forEach((m, i) => {
    if (Math.abs(m.x - cursor) < distancia) {
      distancia = Math.abs(m.x - cursor)
      mejor = i
    }
  })
  activo.value = mejor
}

const marcaActiva = computed(() => (activo.value === null ? null : (marcas.value[activo.value] ?? null)))

// Un solo cálculo: sin línea, se dibuja el marcador
const unico = computed(() => (marcas.value.length === 1 ? (marcas.value[0] ?? null) : null))

const tooltip = computed(() => {
  const m = marcaActiva.value
  if (!m) return null
  const izquierda = (m.x / ANCHO.value) * 100
  return {
    estilo: {
      left: `${izquierda}%`,
      top: `${((m.y ?? y(50)) / ALTO) * 100}%`,
      transform: `translate(${izquierda > 60 ? 'calc(-100% - 12px)' : '12px'}, -50%)`,
    },
    fecha: fechaHora(m.punto.fecha_calculo),
    valor: m.punto.indice === null ? 'Sin datos' : `${indiceRedondeado(m.punto.indice)} / 100`,
    estado: ESTADOS_BIENESTAR[m.punto.estado].label,
  }
})
</script>

<template>
  <div ref="contenedor" class="grafico">
    <svg
      ref="svg"
      :viewBox="`0 0 ${ANCHO} ${ALTO}`"
      role="img"
      aria-label="Tendencia del índice de bienestar"
      @pointermove="mover"
      @pointerleave="activo = null"
    >
      <!-- Franjas de estado -->
      <g v-for="franja in FRANJAS" :key="franja.estado">
        <rect
          :x="M.izquierda"
          :y="y(franja.hasta)"
          :width="PLOT_ANCHO"
          :height="y(franja.desde) - y(franja.hasta)"
          :fill="ESTADOS_BIENESTAR[franja.estado].fondo"
          opacity="0.55"
        />
        <text
          class="franja"
          :x="M.izquierda + PLOT_ANCHO + 8"
          :y="(y(franja.desde) + y(franja.hasta)) / 2"
          dominant-baseline="middle"
        >
          {{ ESTADOS_BIENESTAR[franja.estado].label }}
        </text>
      </g>

      <!-- Eje Y en los límites de estado -->
      <g v-for="valor in [0, 40, 60, 80, 100]" :key="valor">
        <line class="guia" :x1="M.izquierda" :x2="M.izquierda + PLOT_ANCHO" :y1="y(valor)" :y2="y(valor)" />
        <text class="eje" :x="M.izquierda - 6" :y="y(valor)" text-anchor="end" dominant-baseline="middle">
          {{ valor }}
        </text>
      </g>

      <!-- Eje X -->
      <text
        v-for="(etiqueta, i) in etiquetasX"
        :key="i"
        class="eje"
        :x="etiqueta.x"
        :y="ALTO - 6"
        :text-anchor="i === 0 ? 'start' : i === 2 ? 'end' : 'middle'"
      >
        {{ etiqueta.texto }}
      </text>

      <path :d="trazo" class="linea" />

      <!-- Punto único: sin línea, se muestra el marcador -->
      <circle
        v-if="unico && unico.y !== null"
        :cx="unico.x"
        :cy="unico.y"
        r="4"
        class="marcador"
      />

      <g v-if="marcaActiva">
        <line
          class="cursor"
          :x1="marcaActiva.x"
          :x2="marcaActiva.x"
          :y1="M.arriba"
          :y2="M.arriba + PLOT_ALTO"
        />
        <circle v-if="marcaActiva.y !== null" :cx="marcaActiva.x" :cy="marcaActiva.y" r="5" class="marcador activo" />
      </g>
    </svg>

    <div v-if="tooltip" class="tooltip" :style="tooltip.estilo" role="status">
      <strong>{{ tooltip.valor }}</strong>
      <span>{{ tooltip.estado }}</span>
      <span class="fecha">{{ tooltip.fecha }}</span>
    </div>

    <!-- Misma información en tabla para lectores de pantalla -->
    <table class="solo-lector">
      <caption>Historial del índice de bienestar</caption>
      <thead>
        <tr><th>Fecha</th><th>Índice</th><th>Estado</th></tr>
      </thead>
      <tbody>
        <tr v-for="p in puntos" :key="p.id_calculo">
          <td>{{ fechaHora(p.fecha_calculo) }}</td>
          <td>{{ indiceRedondeado(p.indice) }}</td>
          <td>{{ ESTADOS_BIENESTAR[p.estado].label }}</td>
        </tr>
      </tbody>
    </table>
  </div>
</template>

<style scoped>
.grafico {
  position: relative;
}

svg {
  display: block;
  width: 100%;
  height: auto;
  touch-action: pan-y;
}

.franja,
.eje {
  font-size: 11px;
  fill: var(--color-text-muted);
}

.guia {
  stroke: var(--color-surface);
  stroke-width: 1;
}

.linea {
  fill: none;
  stroke: var(--color-text);
  stroke-width: 2;
  stroke-linejoin: round;
  stroke-linecap: round;
}

.marcador {
  fill: var(--color-text);
  stroke: var(--color-surface);
  stroke-width: 2;
}

.cursor {
  stroke: var(--color-text-muted);
  stroke-width: 1;
  stroke-dasharray: 3 3;
}

.tooltip {
  position: absolute;
  display: grid;
  gap: 2px;
  padding: 8px 10px;
  border: 1px solid var(--color-border);
  border-radius: var(--radius-sm);
  background: var(--color-surface);
  box-shadow: var(--shadow-card);
  font-size: 12px;
  white-space: nowrap;
  pointer-events: none;
}

.tooltip .fecha {
  color: var(--color-text-muted);
}

.solo-lector {
  position: absolute;
  width: 1px;
  height: 1px;
  overflow: hidden;
  clip: rect(0 0 0 0);
  white-space: nowrap;
}
</style>
