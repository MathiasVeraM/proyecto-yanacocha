<script setup lang="ts">
import { computed, onBeforeUnmount, ref, watch } from 'vue'
import { useSincronizacionStore } from '../stores/sincronizacion'
import DetalleEnvio from './DetalleEnvio.vue'
import HojaInferior from './HojaInferior.vue'

// Mini aviso del envío de lo registrado sin conexión. Aparece solo cuando hay algo que contar:
// registros por enviar, un envío en curso, registros rechazados o, un momento, "Todo enviado".
const sync = useSincronizacionStore()

type Estado = 'rechazadas' | 'enviando' | 'sin-red' | 'pendiente' | 'enviado'

const MS_AVISO_ENVIADO = 3000

const detalleAbierto = ref(false)
const recienEnviado = ref(false)
let temporizador: ReturnType<typeof setTimeout> | undefined

// Cuando termina un envío y ya no queda nada, se confirma unos segundos
watch(
  () => sync.sincronizando,
  (enviando, antes) => {
    if (antes && !enviando && !sync.totalPendientes && !sync.rechazadas.length && !sync.errorEnvio) {
      recienEnviado.value = true
      clearTimeout(temporizador)
      temporizador = setTimeout(() => (recienEnviado.value = false), MS_AVISO_ENVIADO)
    }
  },
)
onBeforeUnmount(() => clearTimeout(temporizador))

const estado = computed<Estado | null>(() => {
  if (sync.rechazadas.length) return 'rechazadas'
  if (sync.sincronizando) return 'enviando'
  if (sync.totalPendientes && !sync.hayRed) return 'sin-red'
  if (sync.totalPendientes) return 'pendiente'
  if (recienEnviado.value) return 'enviado'
  return null
})

const plural = (n: number) => `registro${n > 1 ? 's' : ''}`

const texto = computed(() => {
  switch (estado.value) {
    case 'rechazadas':
      return `${sync.rechazadas.length} ${plural(sync.rechazadas.length)} no se pudo guardar`
    case 'enviando':
      return 'Enviando…'
    case 'sin-red':
      return `Sin conexión · ${sync.totalPendientes} por enviar`
    case 'pendiente':
      return `${sync.totalPendientes} ${plural(sync.totalPendientes)} por enviar`
    case 'enviado':
      return 'Todo enviado'
    default:
      return ''
  }
})
</script>

<template>
  <button v-if="estado" type="button" class="aviso" :class="estado" @click="detalleAbierto = true">
    <svg v-if="estado === 'enviado'" viewBox="0 0 24 24" aria-hidden="true"><path d="M5 12.5l4.5 4.5L19 7.5" /></svg>
    <svg v-else-if="estado === 'rechazadas'" viewBox="0 0 24 24" aria-hidden="true">
      <path d="M12 4 2.8 19.5h18.4L12 4ZM12 10v4.2M12 17h.01" />
    </svg>
    <svg v-else-if="estado === 'sin-red'" viewBox="0 0 24 24" aria-hidden="true">
      <path d="M3 8.5a14 14 0 0 1 18 0M6 12a9.5 9.5 0 0 1 12 0M9 15.5a5 5 0 0 1 6 0M4 4l16 16" />
    </svg>
    <svg v-else viewBox="0 0 24 24" aria-hidden="true" :class="{ gira: estado === 'enviando' }">
      <path d="M12 16V5M7.5 9.5L12 5l4.5 4.5M5 19h14" />
    </svg>
    <span>{{ texto }}</span>
    <small v-if="estado !== 'enviado' && estado !== 'enviando'">Ver</small>
  </button>

  <HojaInferior v-if="detalleAbierto" titulo="Envío de datos" @cerrar="detalleAbierto = false">
    <DetalleEnvio />
  </HojaInferior>
</template>

<style scoped>
.aviso {
  display: flex;
  align-items: center;
  gap: 10px;
  width: 100%;
  min-height: 44px;
  padding: 0 14px;
  border: 1px solid transparent;
  border-radius: var(--radius-md);
  font-size: 14px;
  font-weight: 600;
  text-align: left;
}

.aviso span {
  flex: 1;
}

.aviso small {
  font-size: 13px;
  font-weight: 600;
  text-decoration: underline;
}

.aviso svg {
  width: 20px;
  height: 20px;
  flex-shrink: 0;
  fill: none;
  stroke: currentColor;
  stroke-width: 2;
  stroke-linecap: round;
  stroke-linejoin: round;
}

.aviso.pendiente,
.aviso.sin-red {
  background: #f5e9c4;
  border-color: #e6d49b;
  color: #87661a;
}

.aviso.enviando {
  background: #dde9f3;
  border-color: #bcd3e6;
  color: #2d6a9a;
}

.aviso.enviado {
  background: var(--color-primary-soft);
  border-color: #c5d6b1;
  color: var(--color-primary);
}

.aviso.rechazadas {
  background: var(--color-danger-soft);
  border-color: #e6b8b2;
  color: var(--color-danger);
}

.gira {
  animation: girar 1s ease-in-out infinite;
}

@keyframes girar {
  0%,
  100% {
    transform: translateY(0);
  }
  50% {
    transform: translateY(-3px);
  }
}

@media (prefers-reduced-motion: reduce) {
  .gira {
    animation: none;
  }
}
</style>
