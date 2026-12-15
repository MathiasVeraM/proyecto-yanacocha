<script setup lang="ts">
import { computed } from 'vue'
import { etiquetaDeTipo } from '@/compartido/config/notificaciones'
import { tiempoRelativo } from '@/compartido/utils/tiempoRelativo'
import type { Notificacion } from '@/compartido/types/notificaciones'

const props = defineProps<{
  notificacion: Notificacion
  // En el panel de la campana el texto se acorta a dos líneas
  compacta?: boolean
}>()

defineEmits<{ abrir: [] }>()

const esAlta = computed(() => props.notificacion.prioridad === 'alta')
const tiempo = computed(() => tiempoRelativo(props.notificacion.fecha_creacion))
</script>

<template>
  <button
    type="button"
    class="item"
    :class="{ 'no-leida': !notificacion.leida, alta: esAlta, compacta }"
    @click="$emit('abrir')"
  >
    <span class="icono" aria-hidden="true">
      <svg v-if="esAlta" viewBox="0 0 24 24" width="16" height="16">
        <path d="M12 4 2.8 19.5h18.4L12 4Z" />
        <path d="M12 10v4.2M12 17h.01" />
      </svg>
      <svg v-else viewBox="0 0 24 24" width="16" height="16">
        <circle cx="12" cy="12" r="8.5" />
        <path d="M12 11v5M12 8h.01" />
      </svg>
    </span>

    <span class="contenido">
      <span class="fila-titulo">
        <strong class="titulo">{{ notificacion.titulo }}</strong>
        <span v-if="esAlta" class="chip-alta">Prioridad alta</span>
      </span>
      <span class="cuerpo">{{ notificacion.cuerpo }}</span>
      <span class="pie">
        <span>{{ etiquetaDeTipo(notificacion.tipo) }}</span>
        <span aria-hidden="true">·</span>
        <time :datetime="notificacion.fecha_creacion">{{ tiempo }}</time>
      </span>
    </span>

    <span v-if="!notificacion.leida" class="punto" role="img" aria-label="No leída" />
  </button>
</template>

<style scoped>
.item {
  display: flex;
  align-items: flex-start;
  gap: 12px;
  width: 100%;
  padding: 12px 14px;
  border: 0;
  border-left: 3px solid transparent;
  background: transparent;
  text-align: left;
}

.item:hover {
  background: var(--color-surface-alt);
}

.item:focus-visible {
  outline: 2px solid var(--color-primary);
  outline-offset: -2px;
}

.item.no-leida {
  background: var(--color-primary-soft);
}

.item.no-leida:hover {
  background: #d8e4c9;
}

/* Ingreso y deceso de un ejemplar: se distinguen del resto */
.item.alta {
  border-left-color: var(--color-danger);
}

.item.alta.no-leida {
  background: var(--color-danger-soft);
}

.icono {
  display: grid;
  flex-shrink: 0;
  place-items: center;
  width: 30px;
  height: 30px;
  border-radius: 9px;
  background: var(--color-surface);
  border: 1px solid var(--color-border);
  color: var(--color-text-muted);
}

.alta .icono {
  border-color: var(--color-danger);
  color: var(--color-danger);
}

.icono svg {
  fill: none;
  stroke: currentColor;
  stroke-width: 1.8;
  stroke-linecap: round;
  stroke-linejoin: round;
}

.contenido {
  display: grid;
  flex: 1;
  min-width: 0;
  gap: 3px;
}

.fila-titulo {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 6px;
}

.titulo {
  font-size: 13px;
  font-weight: 500;
  color: var(--color-text);
}

.no-leida .titulo {
  font-weight: 700;
}

.chip-alta {
  padding: 2px 7px;
  border-radius: 4px;
  background: var(--color-danger);
  color: #fff;
  font-size: 10px;
  font-weight: 700;
  letter-spacing: 0.02em;
  text-transform: uppercase;
}

.cuerpo {
  color: var(--color-text);
  font-size: 12.5px;
  line-height: 1.4;
}

.compacta .cuerpo {
  display: -webkit-box;
  overflow: hidden;
  -webkit-box-orient: vertical;
  -webkit-line-clamp: 2;
  line-clamp: 2;
}

.pie {
  display: flex;
  gap: 5px;
  color: var(--color-text-muted);
  font-size: 11px;
}

.punto {
  flex-shrink: 0;
  width: 8px;
  height: 8px;
  margin-top: 6px;
  border-radius: 50%;
  background: var(--color-primary);
}

.alta .punto {
  background: var(--color-danger);
}
</style>
