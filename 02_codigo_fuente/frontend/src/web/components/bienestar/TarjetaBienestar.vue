<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { RouterLink } from 'vue-router'
import { bienestarApi } from '@/compartido/api/bienestar'
import { ApiError } from '@/compartido/api/http'
import { ESTADOS_BIENESTAR, indiceRedondeado } from '@/compartido/config/bienestar'
import { tiempoRelativo } from '@/compartido/utils/tiempoRelativo'
import type { DetalleBienestar } from '@/compartido/types/bienestar'
import { colorPuntaje } from './colores'

// Resumen del índice de bienestar (HU-13) en la ficha del animal. Solo lectura.
const props = defineProps<{ idAnimal: number }>()

const detalle = ref<DetalleBienestar | null>(null)
const cargando = ref(false)
const error = ref('')
// El animal ya no está en el centro: no tiene índice
const fueraDelCentro = ref(false)

async function cargar() {
  cargando.value = true
  error.value = ''
  fueraDelCentro.value = false
  try {
    detalle.value = await bienestarApi.detalle(props.idAnimal)
  } catch (e) {
    detalle.value = null
    if (e instanceof ApiError && e.status === 404) fueraDelCentro.value = true
    else error.value = e instanceof ApiError ? e.message : 'No se pudo cargar el índice de bienestar'
  } finally {
    cargando.value = false
  }
}

watch(() => props.idAnimal, cargar, { immediate: true })

const estado = computed(() => (detalle.value ? ESTADOS_BIENESTAR[detalle.value.estado] : null))
const sinDatos = computed(() => detalle.value?.estado === 'sin_datos')

const variacion = computed(() => {
  const v = detalle.value?.variacion
  if (v == null) return ''
  const puntos = Math.round(Math.abs(v))
  if (puntos === 0) return 'Sin cambios frente al cálculo anterior'
  return `${v > 0 ? '↑' : '↓'} ${puntos} ${puntos === 1 ? 'punto' : 'puntos'} frente al cálculo anterior`
})
</script>

<template>
  <article class="tarjeta-bienestar"aria-labelledby="titulo-bienestar">
    <div class="panel-cabecera">
      <h2 id="titulo-bienestar">Índice de bienestar</h2>
      <RouterLink
        v-if="detalle && !sinDatos"
        :to="{ name: 'bienestar', query: { animal: idAnimal } }"
        class="enlace"
      >
        Ver detalle y tendencia ›
      </RouterLink>
    </div>

    <p v-if="cargando && !detalle" class="nota">Cargando…</p>
    <p v-else-if="fueraDelCentro" class="nota">El índice solo se calcula para ejemplares que están en el centro.</p>
    <p v-else-if="error" class="alert-error">
      {{ error }}
      <button type="button" class="reintentar" @click="cargar">Reintentar</button>
    </p>

    <div v-else-if="detalle && sinDatos" class="vacio">
      <span class="estado" :style="{ background: estado!.fondo, color: estado!.texto }">Sin datos suficientes</span>
      <p>
        Todavía no hay diagnósticos registrados. El índice aparecerá cuando Veterinaria registre la primera revisión.
      </p>
    </div>

    <template v-else-if="detalle">
      <div class="principal">
        <div class="valor">
          <span class="numero">{{ indiceRedondeado(detalle.indice) }}</span>
          <span class="de">/100</span>
        </div>
        <div class="resumen">
          <span class="estado" :style="{ background: estado!.fondo, color: estado!.texto }">
            Estado: {{ estado!.label }}
          </span>
          <span v-if="variacion" class="variacion">{{ variacion }}</span>
        </div>
      </div>

      <ul class="dominios">
        <li v-for="dominio in detalle.dominios" :key="dominio.dominio">
          <span>{{ dominio.nombre }}</span>
          <div class="barra" aria-hidden="true">
            <div
              :style="{ width: `${dominio.puntaje ?? 0}%`, background: colorPuntaje(dominio.puntaje) }"
            />
          </div>
          <strong>{{ indiceRedondeado(dominio.puntaje) }}</strong>
        </li>
      </ul>

      <p v-if="detalle.bandera_roja" class="bandera">
        Bandera roja: un dominio está por debajo de 40, por eso el estado no pasa de «En riesgo».
      </p>

      <p v-if="detalle.causas.length" class="causas">
        Lo que más baja el índice:
        <template v-for="(causa, i) in detalle.causas" :key="causa.clave">
          <template v-if="i > 0">{{ i === detalle.causas.length - 1 ? ' y ' : ', ' }}</template>
          <strong>{{ causa.nombre.toLowerCase() }}</strong>
          <template v-if="causa.dato"> ({{ causa.dato }})</template>
        </template>.
      </p>
    </template>

    <footer v-if="detalle" class="pie">
      <span>
        Actualizado {{ tiempoRelativo(detalle.fecha_calculo) }} · confianza {{ detalle.confianza }}
        ({{ detalle.indicadores_con_datos }} de {{ detalle.indicadores_total }} indicadores)
      </span>
      <span>Se calcula automáticamente · no editable</span>
    </footer>
  </article>
</template>

<style scoped>
.tarjeta-bienestar {
  display: grid;
  gap: 18px;
  padding: 24px 26px;
  background: var(--color-surface);
  border: 1px solid var(--color-border);
  border-radius: var(--radius-lg);
}

.tarjeta-bienestar h2 {
  font-size: 18px;
  font-weight: 700;
}

.panel-cabecera {
  display: flex;
  justify-content: space-between;
  align-items: baseline;
  gap: 12px;
}

.enlace {
  font-size: 14px;
  font-weight: 500;
  color: var(--color-primary);
}

.enlace:hover {
  text-decoration: underline;
}

.nota {
  font-size: 14px;
  color: var(--color-text-muted);
}

.reintentar {
  margin-left: 6px;
  border: none;
  background: none;
  padding: 0;
  font-weight: 600;
  color: inherit;
  text-decoration: underline;
}

.vacio {
  display: grid;
  gap: 8px;
  padding: 18px;
  border-radius: var(--radius-md);
  background: var(--color-surface-alt);
}

.vacio p {
  color: var(--color-text-muted);
  line-height: 1.5;
}

.estado {
  justify-self: start;
  align-self: flex-start;
  padding: 4px 12px;
  border-radius: 999px;
  font-size: 13px;
  font-weight: 700;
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
  font-size: 56px;
  font-weight: 600;
  line-height: 1;
}

.de {
  font-size: 16px;
  color: var(--color-text-muted);
}

.resumen {
  display: flex;
  flex-direction: column;
  gap: 6px;
}

.variacion {
  font-size: 13px;
  color: var(--color-text-muted);
}

.dominios {
  display: grid;
  gap: 10px;
  padding: 0;
  margin: 0;
  list-style: none;
}

.dominios li {
  display: grid;
  grid-template-columns: 130px minmax(0, 1fr) 36px;
  align-items: center;
  gap: 10px;
}

.dominios strong {
  text-align: right;
  font-weight: 600;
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
}

.bandera {
  padding: 10px 12px;
  border-radius: var(--radius-md);
  background: var(--color-danger-soft);
  color: #9e3b33;
  font-size: 13px;
  line-height: 1.5;
}

.causas {
  padding: 10px 12px;
  border-radius: var(--radius-md);
  background: var(--color-surface-alt);
  color: #3d4235;
  font-size: 13px;
  line-height: 1.5;
}

.pie {
  display: flex;
  flex-wrap: wrap;
  justify-content: space-between;
  gap: 10px;
  padding-top: 12px;
  border-top: 1px solid var(--color-border);
  font-size: 12px;
  color: var(--color-text-muted);
}
</style>
