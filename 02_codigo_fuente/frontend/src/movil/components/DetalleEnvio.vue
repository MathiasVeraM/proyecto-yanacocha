<script setup lang="ts">
import { CATEGORIAS_OBSERVACION } from '@/compartido/config/actividades'
import { useActividadesMovilStore } from '../stores/actividades'
import { useSincronizacionStore } from '../stores/sincronizacion'

// Detalle del envío de lo registrado sin conexión: se abre desde el aviso de Planificación
const actividades = useActividadesMovilStore()
const sync = useSincronizacionStore()

function titulo(idActividad: number) {
  const actividad = actividades.actividades.find((a) => a.id_actividad === idActividad)
  return actividad ? actividades.describir.titulo(actividad) : `Actividad #${idActividad}`
}

const hora = (iso: string) => `${iso.slice(8, 10)}/${iso.slice(5, 7)} ${iso.slice(11, 16)}`
</script>

<template>
  <div class="detalle">
    <section class="estado" :class="{ sin: !sync.hayRed }">
      <p class="titulo">
        {{ sync.sincronizando ? 'Enviando…' : sync.hayRed ? 'Con conexión' : 'Sin conexión' }}
      </p>
      <p v-if="sync.totalPendientes">
        {{ sync.totalPendientes }} registro{{ sync.totalPendientes > 1 ? 's' : '' }} por enviar.
        Se envían solos al haber señal.
      </p>
      <p v-else>Todo está enviado.</p>
      <p v-if="sync.errorEnvio" class="error">{{ sync.errorEnvio }}</p>
      <p v-if="sync.ultimoEnvio" class="sutil">Último envío: {{ hora(sync.ultimoEnvio) }}</p>
      <button
        type="button"
        class="m-btn m-btn-primario"
        :disabled="!sync.totalPendientes || sync.sincronizando || !sync.hayRed"
        @click="sync.sincronizar()"
      >
        Enviar ahora
      </button>
    </section>

    <section v-if="sync.pendientes.length">
      <h3>Por enviar</h3>
      <ul class="lista">
        <li v-for="op in sync.pendientes" :key="op.tipo === 'completar' ? op.id_local : op.id_cliente">
          <strong>{{ op.tipo === 'completar' ? 'Marcada como hecha' : 'Observación' }}</strong>
          <span>{{ titulo(op.id_actividad) }}</span>
          <span class="sutil">
            <template v-if="op.tipo === 'observacion'">
              {{ CATEGORIAS_OBSERVACION[op.categoria].label }} · {{ op.severidad }} ·
            </template>
            {{ hora(op.tipo === 'completar' ? op.fecha_completada : op.fecha_registro) }}
          </span>
        </li>
      </ul>
    </section>

    <section v-if="sync.rechazadas.length">
      <h3>No se pudieron guardar</h3>
      <ul class="lista">
        <li v-for="r in sync.rechazadas" :key="r.id" class="rechazada">
          <strong>{{ r.tipo === 'completar' ? 'Marcar como hecha' : 'Observación' }}</strong>
          <span>{{ titulo(r.id_actividad) }}</span>
          <span class="sutil">{{ r.motivo }}</span>
          <button type="button" class="descartar" @click="sync.descartarRechazada(r.id)">Entendido</button>
        </li>
      </ul>
    </section>
  </div>
</template>

<style scoped>
.detalle {
  display: flex;
  flex-direction: column;
  gap: 16px;
}

h3 {
  margin-bottom: 8px;
  font-size: 15px;
}

.estado {
  display: flex;
  flex-direction: column;
  align-items: flex-start;
  gap: 8px;
  padding: 16px;
  border-radius: var(--radius-md);
  background: var(--color-primary-soft);
}

.estado.sin {
  background: #f5e9c4;
}

.titulo {
  font-size: 18px;
  font-weight: 700;
}

.sutil {
  font-size: 13px;
  color: var(--color-text-muted);
}

.error {
  font-size: 13px;
  color: var(--color-danger);
}

.lista {
  display: flex;
  flex-direction: column;
  gap: 8px;
  padding: 0;
  list-style: none;
}

.lista li {
  display: flex;
  flex-direction: column;
  align-items: flex-start;
  gap: 2px;
  padding: 12px;
  background: var(--color-surface);
  border: 1px solid var(--color-border);
  border-radius: var(--radius-md);
}

.rechazada {
  border-color: #e6b8b2;
}

.descartar {
  min-height: 44px;
  margin-top: 6px;
  padding: 0 14px;
  border: 1px solid var(--color-border-strong);
  border-radius: var(--radius-sm);
  background: var(--color-surface-alt);
}
</style>
