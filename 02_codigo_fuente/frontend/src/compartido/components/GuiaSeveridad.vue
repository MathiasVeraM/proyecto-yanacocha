<script setup lang="ts">
import { computed } from 'vue'
import {
  CATEGORIAS_OBSERVACION,
  DOMINIO_DE_CATEGORIA,
  EJEMPLOS_SEVERIDAD,
  GUIA_SEVERIDAD,
} from '@/compartido/config/actividades'
import type { CategoriaObservacion, SeveridadObservacion } from '@/compartido/types/actividades'

// Guía para elegir la severidad con el mismo criterio (HU-13): qué significa el nivel elegido,
// un ejemplo de la categoría y cuánto resta en el índice de bienestar.
const props = defineProps<{ categoria: CategoriaObservacion; severidad: SeveridadObservacion }>()

const guia = computed(() => GUIA_SEVERIDAD[props.severidad])
const ejemplo = computed(() => EJEMPLOS_SEVERIDAD[props.categoria][props.severidad])
const categoria = computed(() => CATEGORIAS_OBSERVACION[props.categoria].label.toLowerCase())
const dominio = computed(() => DOMINIO_DE_CATEGORIA[props.categoria])
</script>

<template>
  <div class="guia" aria-live="polite">
    <p>
      <strong>{{ guia.label }}:</strong> {{ guia.criterio }}
    </p>
    <p class="ejemplo">
      Ejemplo en {{ categoria }}: <em>{{ ejemplo }}</em>
    </p>
    <p class="puntos">
      Resta <strong>{{ guia.puntos }} puntos</strong> en el dominio {{ dominio }} del índice de bienestar durante
      30 días.
    </p>
  </div>
</template>

<style scoped>
.guia {
  display: grid;
  gap: 6px;
  padding: 12px 14px;
  border-radius: var(--radius-md);
  background: var(--color-surface-alt);
  font-size: 13px;
  line-height: 1.5;
}

.guia strong {
  font-weight: 600;
}

.ejemplo {
  color: #3d4235;
}

.puntos {
  font-size: 12px;
  color: var(--color-text-muted);
}

.puntos strong {
  color: var(--color-text);
}
</style>
