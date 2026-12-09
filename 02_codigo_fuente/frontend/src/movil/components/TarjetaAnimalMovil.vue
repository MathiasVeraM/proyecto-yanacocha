<script setup lang="ts">
import { RouterLink } from 'vue-router'
import AnimalFoto from '@/compartido/components/AnimalFoto.vue'
import AppBadge from '@/compartido/components/AppBadge.vue'
import { ESTADOS_ANIMAL, nombreClase } from '@/compartido/config/animales'
import type { Animal } from '@/compartido/types/animales'

defineProps<{ animal: Animal }>()
</script>

<template>
  <RouterLink :to="{ name: 'ficha-animal', params: { id: animal.id_animal } }" class="tarjeta">
    <AnimalFoto :url="animal.url_imagen" :nombre="animal.nombre ?? animal.taxonomia.nombre_comun" class="foto" />

    <div class="datos">
      <!-- Con nombre propio: "Yaku / Caimán de anteojos"; sin él: "Caimán de anteojos / Caiman crocodilus" -->
      <strong>{{ animal.nombre ?? animal.taxonomia.nombre_comun }}</strong>
      <em>{{ animal.nombre ? animal.taxonomia.nombre_comun : animal.taxonomia.especie }}</em>
      <span class="meta">{{ animal.codigo_animal }} · {{ animal.recinto.nombre_recinto }}</span>
      <span class="etiquetas">
        <AppBadge :tone="ESTADOS_ANIMAL[animal.estado_actual].tono">
          {{ ESTADOS_ANIMAL[animal.estado_actual].label }}
        </AppBadge>
        <span v-if="animal.tiene_tratamiento_en_curso" class="tratamiento">Tratamiento en curso</span>
        <span class="clase">{{ nombreClase(animal.taxonomia.clase) }}</span>
      </span>
    </div>

    <svg class="flecha" viewBox="0 0 24 24" aria-hidden="true"><path d="m9 6 6 6-6 6" /></svg>
  </RouterLink>
</template>

<style scoped>
.tarjeta {
  display: flex;
  align-items: center;
  gap: 14px;
  padding: 10px 12px 10px 10px;
  background: var(--color-surface);
  border: 1px solid var(--color-border);
  border-radius: var(--radius-lg);
}

.tarjeta:active {
  background: var(--color-surface-alt);
}

.foto {
  flex-shrink: 0;
  width: 84px;
  height: 84px;
  border-radius: var(--radius-md);
}

.datos {
  display: grid;
  flex: 1;
  min-width: 0;
  gap: 2px;
}

.datos strong {
  overflow: hidden;
  font-size: 16px;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.datos em {
  overflow: hidden;
  color: var(--color-text-muted);
  font-size: 13px;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.meta {
  overflow: hidden;
  color: var(--color-text-muted);
  font-size: 12.5px;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.etiquetas {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 6px;
  margin-top: 4px;
}

/* Mismo color que las dosis de tratamiento en Planificación */
.tratamiento {
  padding: 3px 8px;
  border-radius: 4px;
  background: #f6dfeb;
  color: #9b2c7f;
  font-size: 11px;
  font-weight: 600;
  white-space: nowrap;
}

.clase {
  color: var(--color-text-muted);
  font-size: 11.5px;
}

.flecha {
  width: 20px;
  height: 20px;
  flex-shrink: 0;
  fill: none;
  stroke: var(--color-text-subtle);
  stroke-width: 2;
  stroke-linecap: round;
  stroke-linejoin: round;
}
</style>
