<script setup lang="ts">
import { computed, onMounted, reactive, ref } from 'vue'
import { bienestarApi } from '@/compartido/api/bienestar'
import { ApiError } from '@/compartido/api/http'
import { DOMINIOS_BIENESTAR, ESTADOS_BIENESTAR, ORDEN_ESTADOS, fechaHora } from '@/compartido/config/bienestar'
import { useAuthStore } from '@/compartido/stores/auth'
import type { DominioBienestar, PesosDominios, Ponderacion } from '@/compartido/types/bienestar'

// Pesos de los dominios (HU-13). Solo el administrador crea versiones nuevas; el resto las consulta.
const emit = defineEmits<{ guardado: [] }>()

const auth = useAuthStore()
const puedeEditar = computed(() => auth.permisos.cambiarPonderaciones)

const versiones = ref<Ponderacion[]>([])
const pesos = reactive<PesosDominios>({ nutricion: 0, ambiente: 0, salud: 0, comportamiento: 0 })
const cargando = ref(true)
const guardando = ref(false)
const error = ref('')
const exito = ref('')

const vigente = computed(() => versiones.value.find((v) => v.vigente) ?? null)
const siguienteVersion = computed(() => Math.max(0, ...versiones.value.map((v) => v.version)) + 1)
const total = computed(() => DOMINIOS_BIENESTAR.reduce((suma, d) => suma + (Number(pesos[d.clave]) || 0), 0))
const valido = computed(() =>
  DOMINIOS_BIENESTAR.every((d) => Number.isInteger(pesos[d.clave]) && pesos[d.clave] >= 0 && pesos[d.clave] <= 100),
)
const cambiado = computed(
  () => !!vigente.value && DOMINIOS_BIENESTAR.some((d) => pesos[d.clave] !== vigente.value![d.clave]),
)
const puedeGuardar = computed(() => puedeEditar.value && cambiado.value && valido.value && total.value === 100)

const mensajeDe = (e: unknown, porDefecto: string) => (e instanceof ApiError ? e.message : porDefecto)

function descartar() {
  const v = vigente.value
  if (!v) return
  for (const d of DOMINIOS_BIENESTAR) pesos[d.clave] = v[d.clave]
}

async function cargar() {
  cargando.value = true
  error.value = ''
  try {
    versiones.value = await bienestarApi.listarPonderaciones()
    descartar()
  } catch (e) {
    error.value = mensajeDe(e, 'No se pudieron cargar las ponderaciones')
  } finally {
    cargando.value = false
  }
}

async function guardar() {
  if (!puedeGuardar.value) return
  guardando.value = true
  error.value = ''
  exito.value = ''
  try {
    const nueva = await bienestarApi.guardarPonderaciones({ ...pesos })
    await cargar()
    exito.value = `Se guardó la versión ${nueva.version}. Los índices de todos los animales se recalcularon.`
    emit('guardado')
  } catch (e) {
    error.value = mensajeDe(e, 'No se pudieron guardar las ponderaciones')
  } finally {
    guardando.value = false
  }
}

function alCambiar(dominio: DominioBienestar, evento: Event) {
  const valor = (evento.target as HTMLInputElement).valueAsNumber
  pesos[dominio] = Number.isNaN(valor) ? 0 : valor
  exito.value = ''
}

onMounted(cargar)
</script>

<template>
  <div class="ponderaciones">
    <section class="editor">
      <header>
        <h2>Peso de cada dominio</h2>
        <p class="sub">
          <template v-if="vigente">Versión vigente: v{{ vigente.version }} · </template>
          Los pesos deben sumar 100. Al guardar se crea una versión nueva y se recalculan todos los animales.
        </p>
      </header>

      <p v-if="!puedeEditar" class="aviso">Solo el administrador puede cambiar las ponderaciones.</p>
      <p v-if="error" class="alert-error">{{ error }}</p>
      <p v-if="exito" class="exito" role="status">{{ exito }}</p>

      <p v-if="cargando" class="vacio">Cargando…</p>
      <template v-else-if="vigente">
        <div v-for="d in DOMINIOS_BIENESTAR" :key="d.clave" class="dominio">
          <label :for="`peso-${d.clave}`">
            <strong>{{ d.label }}</strong>
            <span class="sub">{{ d.descripcion }}</span>
          </label>
          <div class="barra" aria-hidden="true">
            <div :style="{ width: `${Math.min(100, Math.max(0, pesos[d.clave] || 0))}%` }" />
          </div>
          <div class="campo-peso">
            <input
              :id="`peso-${d.clave}`"
              type="number"
              class="input"
              min="0"
              max="100"
              step="1"
              :value="pesos[d.clave]"
              :disabled="!puedeEditar || guardando"
              @input="alCambiar(d.clave, $event)"
            />
            <span>%</span>
          </div>
        </div>

        <div class="total" :class="{ error: total !== 100 }">
          <span>Total</span>
          <strong>{{ total }} %</strong>
        </div>
        <p v-if="total !== 100" class="alert-error">
          Los pesos suman {{ total }}: {{ total > 100 ? 'sobran' : 'faltan' }} {{ Math.abs(100 - total) }} puntos.
        </p>
        <p v-else-if="!valido" class="alert-error">Cada peso debe ser un número entero entre 0 y 100.</p>

        <div v-if="puedeEditar" class="acciones">
          <button type="button" class="btn btn-secondary" :disabled="!cambiado || guardando" @click="descartar">
            Descartar cambios
          </button>
          <button type="button" class="btn btn-primary" :disabled="!puedeGuardar || guardando" @click="guardar">
            {{ guardando ? 'Guardando…' : `Guardar como versión ${siguienteVersion}` }}
          </button>
        </div>
      </template>

      <section v-if="versiones.length" class="historial">
        <h3>Historial de versiones</h3>
        <table>
          <thead>
            <tr>
              <th>Versión</th>
              <th class="num" title="Nutrición">N</th>
              <th class="num" title="Ambiente físico">A</th>
              <th class="num" title="Salud">S</th>
              <th class="num" title="Comportamiento">C</th>
              <th>Por</th>
              <th>Fecha</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="v in versiones" :key="v.id_ponderacion">
              <td>
                v{{ v.version }}
                <span v-if="v.vigente" class="vigente">vigente</span>
              </td>
              <td class="num">{{ v.nutricion }}</td>
              <td class="num">{{ v.ambiente }}</td>
              <td class="num">{{ v.salud }}</td>
              <td class="num">{{ v.comportamiento }}</td>
              <td>{{ v.nombre_usuario ?? 'Sistema' }}</td>
              <td>{{ fechaHora(v.fecha_registro) }}</td>
            </tr>
          </tbody>
        </table>
      </section>
    </section>

    <aside class="leyenda">
      <h3>Estados del índice</h3>
      <ul>
        <li v-for="estado in ORDEN_ESTADOS.filter((e) => e !== 'sin_datos')" :key="estado">
          <span
            class="estado"
            :style="{ background: ESTADOS_BIENESTAR[estado].fondo, color: ESTADOS_BIENESTAR[estado].texto }"
          >
            {{ ESTADOS_BIENESTAR[estado].label }}
          </span>
          <span>{{ ESTADOS_BIENESTAR[estado].rango }}</span>
        </li>
      </ul>
      <p class="aviso peligro">
        ⚑ Bandera roja: si un dominio queda por debajo de 40, el estado no pasa de «En riesgo» aunque el promedio sea
        alto.
      </p>
      <p class="sub">Cambiar los pesos no modifica los cálculos anteriores: quedan guardados con su versión.</p>
    </aside>
  </div>
</template>

<style scoped>
.ponderaciones {
  display: grid;
  grid-template-columns: minmax(0, 1fr) 280px;
  gap: 22px;
  align-items: start;
}

.editor,
.leyenda {
  display: grid;
  gap: 16px;
  padding: 24px 26px;
  background: var(--color-surface);
  border: 1px solid var(--color-border);
  border-radius: var(--radius-lg);
}

h2 {
  font-size: 18px;
  font-weight: 700;
}

h3 {
  font-size: 15px;
  font-weight: 700;
}

.sub {
  font-size: 12px;
  color: var(--color-text-muted);
  line-height: 1.5;
}

header .sub {
  margin-top: 4px;
}

.dominio {
  display: grid;
  grid-template-columns: minmax(0, 1.2fr) minmax(0, 1fr) 96px;
  align-items: center;
  gap: 14px;
}

.dominio label {
  display: grid;
  gap: 2px;
}

.barra {
  height: 8px;
  border-radius: 999px;
  background: var(--color-border);
  overflow: hidden;
}

.barra div {
  height: 100%;
  border-radius: 999px;
  background: var(--color-primary);
  transition: width 0.15s;
}

.campo-peso {
  display: flex;
  align-items: center;
  gap: 6px;
}

.campo-peso .input {
  width: 70px;
  text-align: right;
}

.total {
  display: flex;
  justify-content: space-between;
  padding: 10px 0 0;
  border-top: 1px solid var(--color-border);
  font-size: 15px;
}

.total.error strong {
  color: var(--color-danger);
}

.acciones {
  display: flex;
  justify-content: flex-end;
  gap: 10px;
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

.exito {
  padding: 10px 12px;
  border-radius: var(--radius-md);
  background: var(--color-primary-soft);
  color: var(--color-primary);
  font-size: 13px;
}

.historial {
  display: grid;
  gap: 10px;
  padding-top: 16px;
  border-top: 1px solid var(--color-border);
}

table {
  width: 100%;
  border-collapse: collapse;
  font-size: 13px;
}

th {
  padding: 6px 8px 6px 0;
  border-bottom: 1px solid var(--color-border);
  font-weight: 600;
  color: var(--color-text-muted);
  text-align: left;
}

td {
  padding: 7px 8px 7px 0;
  border-bottom: 1px solid var(--color-border);
}

.num {
  text-align: right;
}

.vigente {
  margin-left: 6px;
  padding: 1px 8px;
  border-radius: 999px;
  background: var(--color-primary-soft);
  color: var(--color-primary);
  font-size: 11px;
  font-weight: 700;
}

.leyenda ul {
  display: grid;
  gap: 8px;
  padding: 0;
  margin: 0;
  list-style: none;
}

.leyenda li {
  display: flex;
  justify-content: space-between;
  align-items: center;
  font-size: 13px;
}

.estado {
  padding: 2px 10px;
  border-radius: 999px;
  font-size: 12px;
  font-weight: 700;
}

.vacio {
  padding: 24px 0;
  font-size: 13px;
  color: var(--color-text-muted);
  text-align: center;
}

@media (max-width: 1000px) {
  .ponderaciones {
    grid-template-columns: minmax(0, 1fr);
  }
}
</style>
