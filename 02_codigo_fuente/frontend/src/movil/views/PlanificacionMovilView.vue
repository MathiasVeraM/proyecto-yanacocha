<script setup lang="ts">
import { RouterLink, RouterView } from 'vue-router'
import AvisoEnvio from '../components/AvisoEnvio.vue'
</script>

<template>
  <div class="planificacion">
    <!-- Se queda fija arriba mientras se recorre la lista de actividades -->
    <div class="cabecera">
      <nav class="segmentos" aria-label="Vista de planificación">
        <RouterLink :to="{ name: 'planificacion' }" class="segmento" exact-active-class="activo">Hoy</RouterLink>
        <RouterLink :to="{ name: 'calendario' }" class="segmento" exact-active-class="activo">Calendario</RouterLink>
      </nav>
      <AvisoEnvio />
    </div>

    <RouterView />
  </div>
</template>

<style scoped>
.cabecera {
  position: sticky;
  top: 0;
  z-index: 5;
  display: flex;
  flex-direction: column;
  gap: 8px;
  padding: 12px 16px 8px;
  background: var(--color-bg);
}

.segmentos {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 4px;
  padding: 4px;
  background: var(--color-surface);
  border: 1px solid var(--color-border);
  border-radius: var(--radius-md);
}

.segmento {
  display: grid;
  place-items: center;
  min-height: 44px;
  border-radius: var(--radius-sm);
  color: var(--color-text-muted);
  font-size: 15px;
  font-weight: 600;
}

.segmento.activo {
  background: var(--color-primary);
  color: #fff;
}
</style>
