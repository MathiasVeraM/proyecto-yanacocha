<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { RouterLink } from 'vue-router'
import GraficoTendencia from './GraficoTendencia.vue'
import { colorPuntaje } from './colores'
import { bienestarApi } from '@/compartido/api/bienestar'
import { ApiError } from '@/compartido/api/http'
import {
  ESTADOS_BIENESTAR,
  conDecimales,
  fechaHora,
  indiceRedondeado,
  textoOrigen,
} from '@/compartido/config/bienestar'
import { MODULO_FICHAS_EJEMPLARES } from '@/compartido/config/modulos'
import { useAuthStore } from '@/compartido/stores/auth'
import type { DetalleBienestar, PuntoHistorialBienestar, ResumenBienestar } from '@/compartido/types/bienestar'

// Detalle del último cálculo de un animal: índice, tendencia y cómo se calculó. Solo lectura.
const props = defineProps<{ idAnimal: number; resumen: ResumenBienestar | null }>()

const auth = useAuthStore()
const puedeVerFicha = computed(() => auth.tieneAcceso(MODULO_FICHAS_EJEMPLARES))

const PERIODOS = [
  { dias: 30, label: '30 días' },
  { dias: 60, label: '60 días' },
  { dias: 365, label: 'Todo' },
]

const detalle = ref<DetalleBienestar | null>(null)
const historial = ref<PuntoHistorialBienestar[]>([])
const dias = ref(30)
const cargando = ref(false)
const cargandoHistorial = ref(false)
const error = ref('')

const mensajeDe = (e: unknown, porDefecto: string) => (e instanceof ApiError ? e.message : porDefecto)

async function cargarDetalle() {
  const id = props.idAnimal
  cargando.value = true
  error.value = ''
  try {
    const respuesta = await bienestarApi.detalle(id)
    if (id === props.idAnimal) detalle.value = respuesta
  } catch (e) {
    if (id === props.idAnimal) {
      detalle.value = null
      error.value = mensajeDe(e, 'No se pudo cargar el detalle del índice')
    }
  } finally {
    if (id === props.idAnimal) cargando.value = false
  }
}

async function cargarHistorial() {
  const id = props.idAnimal
  const periodo = dias.value
  cargandoHistorial.value = true
  try {
    const respuesta = await bienestarApi.historial(id, periodo)
    if (id === props.idAnimal && periodo === dias.value) historial.value = respuesta
  } catch {
    if (id === props.idAnimal) historial.value = []
  } finally {
    if (id === props.idAnimal && periodo === dias.value) cargandoHistorial.value = false
  }
}

watch(
  () => props.idAnimal,
  () => {
    detalle.value = null
    historial.value = []
    cargarDetalle()
    cargarHistorial()
  },
  { immediate: true },
)
watch(dias, cargarHistorial)

const estado = computed(() => (detalle.value ? ESTADOS_BIENESTAR[detalle.value.estado] : null))

const titulo = computed(() => {
  const r = props.resumen
  return r?.nombre ?? r?.nombre_comun ?? `Ejemplar ${props.idAnimal}`
})

const variacion = computed(() => {
  const v = detalle.value?.variacion
  if (v == null) return ''
  const puntos = Math.round(Math.abs(v))
  if (puntos === 0) return 'Sin cambios frente al cálculo anterior'
  return `${v > 0 ? '↑' : '↓'} ${puntos} ${puntos === 1 ? 'punto' : 'puntos'} frente al cálculo anterior`
})

// Fórmula con los números reales: solo cuentan los dominios con datos y peso
const formula = computed(() => {
  const d = detalle.value
  if (!d || d.indice === null) return ''
  const usados = d.dominios.filter((x) => x.puntaje !== null && x.peso > 0)
  const suma = usados.map((x) => `${conDecimales(x.puntaje)} × ${x.peso}`).join(' + ')
  const pesos = usados.reduce((total, x) => total + x.peso, 0)
  return `(${suma}) ÷ ${pesos} = ${conDecimales(d.indice)} → ${indiceRedondeado(d.indice)}`
})
</script>

<template>
  <section class="detalle">
    <p v-if="cargando && !detalle" class="vacio">Cargando…</p>
    <p v-else-if="error" class="alert-error">{{ error }}</p>

    <template v-else-if="detalle">
      <header class="cabecera">
        <div>
          <h2>{{ titulo }}</h2>
          <p class="meta">
            <template v-if="resumen?.codigo_animal">
              <span class="mono">{{ resumen.codigo_animal }}</span> ·
            </template>
            Cálculo n.º {{ detalle.id_calculo }} · {{ fechaHora(detalle.fecha_calculo) }} · por
            {{ textoOrigen(detalle.origen) }} · ponderaciones v{{ detalle.version_ponderacion }}
          </p>
        </div>
        <RouterLink
          v-if="puedeVerFicha"
          :to="{ name: 'ficha-animal', params: { id: idAnimal } }" class="enlace">Ver ficha ›</RouterLink>
      </header>

      <div class="principal">
        <div class="valor">
          <span class="numero">{{ indiceRedondeado(detalle.indice) }}</span>
          <span v-if="detalle.indice !== null" class="de">/100</span>
        </div>
        <div class="resumen">
          <span class="estado" :style="{ background: estado!.fondo, color: estado!.texto }">
            {{ estado!.label }}
          </span>
          <span v-if="variacion" class="sub">{{ variacion }}</span>
          <span class="sub">
            Confianza {{ detalle.confianza }} ({{ detalle.indicadores_con_datos }} de
            {{ detalle.indicadores_total }} indicadores con datos)
          </span>
        </div>
      </div>

      <p v-if="detalle.bandera_roja" class="aviso peligro">
        ⚑ Bandera roja: un dominio está por debajo de 40, por eso el estado no pasa de «En riesgo».
      </p>

      <p v-if="detalle.causas.length" class="aviso">
        Lo que más baja el índice:
        <template v-for="(causa, i) in detalle.causas" :key="causa.clave">
          <template v-if="i > 0">{{ i === detalle.causas.length - 1 ? ' y ' : ', ' }}</template>
          <strong>{{ causa.nombre.toLowerCase() }}</strong>
          <template v-if="causa.dato"> ({{ causa.dato }})</template>
        </template>.
      </p>

      <!-- ---- Tendencia ---- -->
      <section class="bloque">
        <div class="bloque-cabecera">
          <h3>Tendencia</h3>
          <div class="periodos" role="group" aria-label="Periodo">
            <button
              v-for="p in PERIODOS"
              :key="p.dias"
              type="button"
              :class="{ active: dias === p.dias }"
              :aria-pressed="dias === p.dias"
              @click="dias = p.dias"
            >
              {{ p.label }}
            </button>
          </div>
        </div>
        <p v-if="cargandoHistorial && !historial.length" class="vacio">Cargando…</p>
        <p v-else-if="!historial.length" class="vacio">Sin cálculos en este periodo.</p>
        <GraficoTendencia v-else :puntos="historial" />
      </section>

      <!-- ---- Desglose ---- -->
      <section class="bloque">
        <h3>Cómo se calculó</h3>
        <p class="explicacion">
          Cada indicador da de 0 a 100 puntos; el puntaje de un dominio es el promedio de sus indicadores con datos. El
          índice es el promedio de los dominios ponderado por su peso (los dominios sin datos no cuentan y su peso se
          reparte entre los demás).
        </p>
        <p v-if="formula" class="formula">{{ formula }}</p>

        <div class="dominios">
          <article v-for="dominio in detalle.dominios" :key="dominio.dominio" class="dominio">
            <header>
              <h4>{{ dominio.nombre }}</h4>
              <span class="sub">peso {{ dominio.peso }} %</span>
              <strong :style="{ color: dominio.puntaje !== null && dominio.puntaje < 60 ? '#8a4513' : undefined }">
                {{ conDecimales(dominio.puntaje) }}
              </strong>
            </header>
            <div class="barra" aria-hidden="true">
              <div :style="{ width: `${dominio.puntaje ?? 0}%`, background: colorPuntaje(dominio.puntaje) }" />
            </div>
            <table>
              <thead>
                <tr>
                  <th>Indicador</th>
                  <th>Dato</th>
                  <th class="num">Puntos</th>
                </tr>
              </thead>
              <tbody>
                <tr v-for="ind in dominio.indicadores" :key="ind.clave" :class="{ apagado: ind.puntos === null }">
                  <td>{{ ind.nombre }}</td>
                  <td>{{ ind.dato ?? 'Sin datos' }}</td>
                  <td class="num">{{ ind.puntos ?? '—' }}</td>
                </tr>
              </tbody>
            </table>
          </article>
        </div>

        <p class="candado">
          🔒 Este cálculo se guarda tal cual y no se puede editar. Si cambian los datos o las ponderaciones se crea un
          cálculo nuevo.
        </p>
      </section>
    </template>
  </section>
</template>

<style scoped>
.detalle {
  display: grid;
  align-content: start;
  gap: 18px;
  padding: 24px 26px;
  background: var(--color-surface);
  border: 1px solid var(--color-border);
  border-radius: var(--radius-lg);
}

.cabecera {
  display: flex;
  justify-content: space-between;
  align-items: baseline;
  gap: 12px;
}

.cabecera h2 {
  font-size: 20px;
  font-weight: 700;
}

.meta,
.sub {
  font-size: 12px;
  color: var(--color-text-muted);
}

.meta {
  margin-top: 4px;
}

.mono {
  font-family: ui-monospace, monospace;
}

.enlace {
  font-size: 14px;
  font-weight: 500;
  color: var(--color-primary);
  white-space: nowrap;
}

.enlace:hover {
  text-decoration: underline;
}

.principal {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 18px;
}

.valor {
  display: flex;
  align-items: baseline;
  gap: 4px;
}

.numero {
  font-family: var(--font-serif);
  font-size: 64px;
  font-weight: 600;
  line-height: 1;
}

.de {
  font-size: 16px;
  color: var(--color-text-muted);
}

.resumen {
  display: grid;
  justify-items: start;
  gap: 6px;
}

.estado {
  padding: 4px 12px;
  border-radius: 999px;
  font-size: 13px;
  font-weight: 700;
}

.aviso {
  padding: 10px 12px;
  border-radius: var(--radius-md);
  background: var(--color-surface-alt);
  font-size: 13px;
  line-height: 1.5;
}

.aviso.peligro {
  background: var(--color-danger-soft);
  color: #9e3b33;
}

.bloque {
  display: grid;
  gap: 12px;
  padding-top: 18px;
  border-top: 1px solid var(--color-border);
}

.bloque h3 {
  font-size: 15px;
  font-weight: 700;
}

.bloque-cabecera {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 12px;
}

.periodos {
  display: inline-flex;
  gap: 4px;
  padding: 3px;
  border: 1px solid var(--color-border);
  border-radius: var(--radius-md);
}

.periodos button {
  padding: 5px 10px;
  border: none;
  border-radius: var(--radius-sm);
  background: none;
  font-size: 12px;
}

.periodos button.active {
  background: var(--color-primary);
  color: #fff;
}

.explicacion {
  font-size: 13px;
  color: var(--color-text-muted);
  line-height: 1.5;
}

.formula {
  padding: 10px 12px;
  border-radius: var(--radius-md);
  background: var(--color-surface-alt);
  font-family: ui-monospace, monospace;
  font-size: 12px;
  overflow-x: auto;
}

.dominios {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 12px;
}

.dominio {
  display: grid;
  align-content: start;
  gap: 8px;
  padding: 12px 14px;
  border: 1px solid var(--color-border);
  border-radius: var(--radius-md);
}

.dominio header {
  display: flex;
  align-items: baseline;
  gap: 8px;
}

.dominio h4 {
  font-size: 14px;
  font-weight: 700;
}

.dominio header strong {
  margin-left: auto;
  font-size: 15px;
}

.barra {
  height: 6px;
  border-radius: 999px;
  background: var(--color-border);
  overflow: hidden;
}

.barra div {
  height: 100%;
  border-radius: 999px;
}

table {
  width: 100%;
  border-collapse: collapse;
  font-size: 12px;
}

th {
  padding: 4px 0;
  border-bottom: 1px solid var(--color-border);
  font-weight: 600;
  color: var(--color-text-muted);
  text-align: left;
}

td {
  padding: 5px 6px 5px 0;
  vertical-align: top;
}

.num {
  text-align: right;
  padding-right: 0;
}

tr.apagado td {
  color: var(--color-text-subtle);
}

.candado {
  font-size: 12px;
  color: var(--color-text-muted);
}

.vacio {
  padding: 24px 0;
  font-size: 13px;
  color: var(--color-text-muted);
  text-align: center;
}

@media (max-width: 900px) {
  .dominios {
    grid-template-columns: minmax(0, 1fr);
  }
}
</style>
