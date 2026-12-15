<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import { RouterLink } from 'vue-router'
import { consultas } from '@/compartido/api/consultas'
import { ApiError } from '@/compartido/api/http'
import AnimalFoto from '@/compartido/components/AnimalFoto.vue'
import AppBadge from '@/compartido/components/AppBadge.vue'
import {
  ESTADOS_ANIMAL,
  formatearEdad,
  formatearFecha,
  nombreClase,
  SEXOS,
} from '@/compartido/config/animales'
import { useAuthStore } from '@/compartido/stores/auth'
import type { Animal } from '@/compartido/types/animales'
import type { Diagnostico, EstadoTratamiento, Tratamiento } from '@/compartido/types/veterinaria'

const props = defineProps<{ id: string }>()

const auth = useAuthStore()

const idAnimal = computed(() => Number(props.id))
const animal = ref<Animal | null>(null)
const diagnosticos = ref<Diagnostico[]>([])
const tratamientos = ref<Tratamiento[]>([])
const cargando = ref(true)
const error = ref('')
const errorVeterinaria = ref('')

type Seccion = 'diagnosticos' | 'tratamientos'
const seccion = ref<Seccion>('diagnosticos')

// Igual que en la web: el historial veterinario es solo de Veterinaria y Administración
const veVeterinaria = computed(() => auth.permisos.verPestanaVeterinaria)

const nombre = computed(() => animal.value?.nombre ?? animal.value?.taxonomia.nombre_comun ?? '')

const TONOS_TRATAMIENTO: Record<EstadoTratamiento, { label: string; tono: 'green' | 'gray' | 'amber' }> = {
  en_curso: { label: 'En curso', tono: 'green' },
  finalizado: { label: 'Finalizado', tono: 'gray' },
  suspendido: { label: 'Suspendido', tono: 'amber' },
}

// "2026-10-21T14:30:00" → "21 oct 2026"
const fecha = (iso: string) => formatearFecha(iso.slice(0, 10))

function frecuencia(t: Tratamiento) {
  if (!t.frecuencia_valor || !t.frecuencia_unidad) return null
  const unidad = t.frecuencia_unidad === 'horas' ? 'hora' : 'día'
  const plural = t.frecuencia_valor === 1 ? unidad : `${unidad}s`
  const inicio = t.hora_inicio ? ` desde las ${t.hora_inicio.slice(0, 5)}` : ''
  return `Cada ${t.frecuencia_valor} ${plural}${inicio}`
}

function signosDe(d: Diagnostico) {
  const s = d.signos_vitales
  if (!s) return []
  return [
    s.peso_kg !== null && { etiqueta: 'Peso', valor: `${s.peso_kg} kg` },
    s.temperatura_c !== null && { etiqueta: 'Temp.', valor: `${s.temperatura_c} °C` },
    s.frecuencia_cardiaca_lpm !== null && { etiqueta: 'FC', valor: `${s.frecuencia_cardiaca_lpm} lpm` },
    s.frecuencia_respiratoria_rpm !== null && { etiqueta: 'FR', valor: `${s.frecuencia_respiratoria_rpm} rpm` },
  ].filter((x): x is { etiqueta: string; valor: string } => !!x)
}

async function cargar() {
  cargando.value = true
  error.value = ''
  animal.value = null
  const id = idAnimal.value
  try {
    animal.value = await consultas.animal(id, { alActualizar: (a) => id === idAnimal.value && (animal.value = a) })
  } catch (e) {
    error.value =
      e instanceof ApiError && e.status === 404
        ? 'No se encontró el ejemplar.'
        : e instanceof ApiError
          ? e.message
          : 'No se pudo cargar la ficha.'
    cargando.value = false
    return
  }
  cargando.value = false

  if (!veVeterinaria.value) return
  errorVeterinaria.value = ''
  const [dx, tx] = await Promise.allSettled([consultas.diagnosticos(id), consultas.tratamientosDelAnimal(id)])
  if (id !== idAnimal.value) return
  if (dx.status === 'fulfilled') diagnosticos.value = dx.value
  if (tx.status === 'fulfilled') tratamientos.value = tx.value
  if (dx.status === 'rejected' || tx.status === 'rejected') {
    errorVeterinaria.value = 'No se pudo cargar el historial veterinario.'
  }
}

onMounted(cargar)
watch(idAnimal, cargar)
</script>

<template>
  <div class="vista">
    <RouterLink :to="{ name: 'fichas' }" class="volver">
      <svg viewBox="0 0 24 24" aria-hidden="true"><path d="m15 6-6 6 6 6" /></svg>
      Fichas
    </RouterLink>

    <p v-if="cargando && !animal" class="vacio">Cargando ficha…</p>
    <p v-else-if="error" class="alert-error">{{ error }}</p>

    <template v-else-if="animal">
      <section class="encabezado">
        <AnimalFoto :url="animal.url_imagen" :nombre="nombre" class="foto" />
        <div class="titulo">
          <div>
            <h1>{{ nombre }}</h1>
            <p>{{ animal.nombre ? animal.taxonomia.nombre_comun : animal.taxonomia.especie }}</p>
          </div>
          <AppBadge :tone="ESTADOS_ANIMAL[animal.estado_actual].tono">
            {{ ESTADOS_ANIMAL[animal.estado_actual].label }}
          </AppBadge>
        </div>
        <p class="codigo">{{ animal.codigo_animal }}</p>
      </section>

      <p v-if="animal.tiene_tratamiento_en_curso" class="aviso-tratamiento">Este ejemplar tiene un tratamiento en curso.</p>

      <section class="tarjeta">
        <h2>Datos generales</h2>
        <dl>
          <div><dt>Nombre común</dt><dd>{{ animal.taxonomia.nombre_comun }}</dd></div>
          <div><dt>Nombre científico</dt><dd class="cursiva">{{ animal.taxonomia.especie }}</dd></div>
          <div><dt>Clase</dt><dd>{{ nombreClase(animal.taxonomia.clase) }}</dd></div>
          <div v-if="animal.taxonomia.familia"><dt>Familia</dt><dd>{{ animal.taxonomia.familia }}</dd></div>
          <div><dt>Sexo</dt><dd>{{ animal.sexo ? SEXOS[animal.sexo] : 'No registrado' }}</dd></div>
          <div>
            <dt>Edad</dt>
            <dd>{{ formatearEdad(animal.edad_anios, animal.edad_meses, animal.edad_aproximada) }}</dd>
          </div>
          <div><dt>Ingreso</dt><dd>{{ formatearFecha(animal.fecha_ingreso) }}</dd></div>
          <div>
            <dt>Recinto</dt>
            <dd>{{ animal.recinto.nombre_recinto }}<span v-if="animal.recinto.tipo" class="sutil"> · {{ animal.recinto.tipo }}</span></dd>
          </div>
        </dl>
      </section>

      <section v-if="veVeterinaria" class="tarjeta">
        <h2>Historial veterinario</h2>

        <div class="segmentos" role="group" aria-label="Sección veterinaria">
          <button type="button" class="m-chip" :aria-pressed="seccion === 'diagnosticos'" @click="seccion = 'diagnosticos'">
            Diagnósticos ({{ diagnosticos.length }})
          </button>
          <button type="button" class="m-chip" :aria-pressed="seccion === 'tratamientos'" @click="seccion = 'tratamientos'">
            Tratamientos ({{ tratamientos.length }})
          </button>
        </div>

        <p v-if="errorVeterinaria" class="alert-error">{{ errorVeterinaria }}</p>

        <template v-if="seccion === 'diagnosticos'">
          <p v-if="!diagnosticos.length" class="sutil vacio-chico">Sin diagnósticos registrados.</p>
          <ul v-else class="registros">
            <li v-for="d in diagnosticos" :key="d.id_diagnostico" :class="{ critico: d.es_critico }">
              <div class="cabecera-registro">
                <span class="sutil">{{ fecha(d.fecha_registro) }}</span>
                <span v-if="d.es_critico" class="critico-chip">Crítico</span>
              </div>
              <p>{{ d.diagnostico }}</p>
              <p v-if="d.observaciones" class="sutil">{{ d.observaciones }}</p>
              <ul v-if="signosDe(d).length" class="signos">
                <li v-for="s in signosDe(d)" :key="s.etiqueta">
                  <small>{{ s.etiqueta }}</small>
                  <strong>{{ s.valor }}</strong>
                </li>
              </ul>
            </li>
          </ul>
        </template>

        <template v-else>
          <p v-if="!tratamientos.length" class="sutil vacio-chico">Sin tratamientos registrados.</p>
          <ul v-else class="registros">
            <li v-for="t in tratamientos" :key="t.id_tratamiento">
              <div class="cabecera-registro">
                <span class="sutil">
                  Desde {{ formatearFecha(t.fecha_inicio) }}<template v-if="t.fecha_fin"> hasta {{ formatearFecha(t.fecha_fin) }}</template>
                </span>
                <AppBadge :tone="TONOS_TRATAMIENTO[t.estado].tono">{{ TONOS_TRATAMIENTO[t.estado].label }}</AppBadge>
              </div>
              <p>{{ t.descripcion }}</p>
              <p v-if="frecuencia(t)" class="sutil">{{ frecuencia(t) }}</p>
              <ul v-if="t.medicamentos.length" class="medicamentos">
                <li v-for="m in t.medicamentos" :key="m.id_tratamiento_medicamento">
                  {{ m.nombre_medicamento }} · {{ m.dosis_ml }} ml
                </li>
              </ul>
            </li>
          </ul>
        </template>
      </section>

      <p v-if="auth.permisos.gestionarFichas" class="nota">Para editar la ficha o registrar la salida, usa la versión web.</p>
    </template>
  </div>
</template>

<style scoped>
.vista {
  display: flex;
  flex-direction: column;
  gap: 14px;
  padding: 10px 16px 24px;
}

.volver {
  display: inline-flex;
  align-items: center;
  align-self: flex-start;
  min-height: 44px;
  gap: 2px;
  color: var(--color-primary);
  font-weight: 600;
}

.volver svg {
  width: 22px;
  height: 22px;
  fill: none;
  stroke: currentColor;
  stroke-width: 2.2;
  stroke-linecap: round;
  stroke-linejoin: round;
}

.vacio {
  padding: 36px 16px;
  color: var(--color-text-muted);
  text-align: center;
}

.encabezado {
  overflow: hidden;
  background: var(--color-surface);
  border: 1px solid var(--color-border);
  border-radius: var(--radius-lg);
}

.foto {
  width: 100%;
  height: 220px;
}

.titulo {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 12px;
  padding: 14px 16px 0;
}

.titulo h1 {
  font-family: var(--font-serif);
  font-size: 24px;
  font-weight: 600;
  line-height: 1.15;
}

.titulo p {
  margin-top: 2px;
  color: var(--color-text-muted);
}

.codigo {
  padding: 6px 16px 14px;
  color: var(--color-text-muted);
  font-size: 13px;
  letter-spacing: 0.02em;
}

.aviso-tratamiento {
  padding: 10px 12px;
  border-radius: var(--radius-sm);
  background: #f6dfeb;
  color: #9b2c7f;
  font-size: 13.5px;
  font-weight: 600;
}

.tarjeta {
  padding: 16px;
  background: var(--color-surface);
  border: 1px solid var(--color-border);
  border-radius: var(--radius-lg);
}

.tarjeta h2 {
  margin-bottom: 10px;
  font-size: 16px;
}

dl {
  display: grid;
  gap: 0;
  margin: 0;
}

dl > div {
  display: flex;
  justify-content: space-between;
  gap: 16px;
  padding: 10px 0;
  border-top: 1px solid var(--color-border);
}

dl > div:first-child {
  border-top: 0;
}

dt {
  color: var(--color-text-muted);
  font-size: 14px;
}

dd {
  margin: 0;
  font-weight: 500;
  text-align: right;
}

.cursiva {
  font-style: italic;
}

.sutil {
  color: var(--color-text-muted);
  font-size: 13px;
}

.segmentos {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  margin-bottom: 12px;
}

.vacio-chico {
  padding: 12px 0;
}

.registros,
.medicamentos,
.signos {
  padding: 0;
  margin: 0;
  list-style: none;
}

.registros {
  display: grid;
  gap: 10px;
}

.registros > li {
  display: grid;
  gap: 6px;
  padding: 12px;
  background: var(--color-surface-alt);
  border: 1px solid var(--color-border);
  border-radius: var(--radius-md);
}

.registros > li.critico {
  border-color: #e6b8b2;
  background: var(--color-danger-soft);
}

.cabecera-registro {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
}

.critico-chip {
  padding: 2px 8px;
  border-radius: 4px;
  background: var(--color-danger);
  color: #fff;
  font-size: 10.5px;
  font-weight: 700;
  letter-spacing: 0.03em;
  text-transform: uppercase;
}

.signos {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
}

.signos li {
  display: grid;
  min-width: 64px;
  padding: 6px 10px;
  border-radius: var(--radius-sm);
  background: var(--color-surface);
  border: 1px solid var(--color-border);
}

.signos small {
  color: var(--color-text-muted);
  font-size: 11px;
}

.medicamentos {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
}

.medicamentos li {
  padding: 3px 10px;
  border-radius: 999px;
  background: var(--color-surface);
  border: 1px solid var(--color-border);
  font-size: 12.5px;
}

.nota {
  color: var(--color-text-muted);
  font-size: 12.5px;
  text-align: center;
}
</style>
