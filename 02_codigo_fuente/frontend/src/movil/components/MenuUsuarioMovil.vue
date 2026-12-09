<script setup lang="ts">
import { computed } from 'vue'
import { useRouter } from 'vue-router'
import UserAvatar from '@/compartido/components/UserAvatar.vue'
import { useAuthStore } from '@/compartido/stores/auth'
import { useNotificacionesStore } from '@/compartido/stores/notificaciones'
import { useRolesStore } from '@/compartido/stores/roles'
import { useCerrarSesionMovil } from '../composables/useCerrarSesionMovil'
import HojaInferior from './HojaInferior.vue'

const emit = defineEmits<{ cerrar: [] }>()

const router = useRouter()
const auth = useAuthStore()
const roles = useRolesStore()
const notificaciones = useNotificacionesStore()
const cerrarSesion = useCerrarSesionMovil()

const correo = computed(() => auth.payload?.sub ?? '')
const rol = computed(() => roles.nombreDe(auth.payload?.id_rol))

function irANotificaciones() {
  emit('cerrar')
  void router.push({ name: 'notificaciones' })
}

async function salir() {
  emit('cerrar')
  await cerrarSesion()
}
</script>

<template>
  <HojaInferior titulo="Mi cuenta" @cerrar="emit('cerrar')">
    <section class="perfil">
      <UserAvatar :nombre="correo" class="avatar-grande" />
      <div>
        <strong>{{ correo.split('@')[0] }}</strong>
        <span>{{ correo }}</span>
        <small>Área: {{ rol }}</small>
      </div>
    </section>

    <ul class="opciones">
      <li>
        <button type="button" class="opcion" @click="irANotificaciones">
          <svg viewBox="0 0 24 24" aria-hidden="true">
            <path d="M6 16v-5a6 6 0 1 1 12 0v5l1.5 2h-15L6 16ZM10 20.5a2.2 2.2 0 0 0 4 0" />
          </svg>
          <span>Notificaciones</span>
          <b v-if="notificaciones.noLeidas" class="contador">{{ notificaciones.noLeidas > 99 ? '99+' : notificaciones.noLeidas }}</b>
        </button>
      </li>
      <li>
        <button type="button" class="opcion peligro" @click="salir">
          <svg viewBox="0 0 24 24" aria-hidden="true">
            <path d="M10 4.5H5.5v15H10M14 8l4 4-4 4M18 12H9.5" />
          </svg>
          <span>Cerrar sesión</span>
        </button>
      </li>
    </ul>
  </HojaInferior>
</template>

<style scoped>
.perfil {
  display: flex;
  align-items: center;
  gap: 14px;
  padding: 8px 0 16px;
}

.perfil div {
  display: grid;
  min-width: 0;
  gap: 2px;
}

.perfil strong {
  font-size: 17px;
}

.perfil span,
.perfil small {
  overflow: hidden;
  color: var(--color-text-muted);
  font-size: 13px;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.perfil :deep(.avatar) {
  width: 52px;
  height: 52px;
  font-size: 18px;
}

.opciones {
  display: grid;
  gap: 8px;
  padding: 0;
  margin: 0;
  list-style: none;
}

.opcion {
  display: flex;
  align-items: center;
  gap: 12px;
  width: 100%;
  min-height: 54px;
  padding: 0 16px;
  border: 1px solid var(--color-border);
  border-radius: var(--radius-md);
  background: var(--color-surface-alt);
  font-size: 16px;
  font-weight: 500;
  text-align: left;
}

.opcion span {
  flex: 1;
}

.opcion svg {
  width: 22px;
  height: 22px;
  fill: none;
  stroke: currentColor;
  stroke-width: 1.8;
  stroke-linecap: round;
  stroke-linejoin: round;
}

.opcion.peligro {
  border-color: transparent;
  background: var(--color-danger-soft);
  color: var(--color-danger);
}

.contador {
  min-width: 22px;
  padding: 0 7px;
  border-radius: 999px;
  background: var(--color-danger);
  color: #fff;
  font-size: 12px;
  line-height: 22px;
  text-align: center;
}
</style>
