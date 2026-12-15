<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { ApiError } from '@/compartido/api/http'
import { usuariosApi } from '@/compartido/api/usuarios'
import AppBadge from '@/compartido/components/AppBadge.vue'
import UserAvatar from '@/compartido/components/UserAvatar.vue'
import { tonoDeRol } from '@/compartido/config/roles'
import { useRolesStore } from '@/compartido/stores/roles'
import type { Usuario } from '@/compartido/types'

const rolesStore = useRolesStore()

const usuarios = ref<Usuario[]>([])
const buscar = ref('')
const cargando = ref(true)
const error = ref('')

const filtrados = computed(() => {
  const texto = buscar.value.trim().toLowerCase()
  if (!texto) return usuarios.value
  return usuarios.value.filter((u) =>
    `${u.nombre} ${u.apellido} ${u.correo}`.toLowerCase().includes(texto),
  )
})

async function cargar() {
  cargando.value = true
  error.value = ''
  try {
    usuarios.value = await usuariosApi.listar()
  } catch (e) {
    error.value = e instanceof ApiError ? e.message : 'No se pudieron cargar los usuarios'
  } finally {
    cargando.value = false
  }
}

onMounted(() => {
  void cargar()
  if (!rolesStore.roles.length) rolesStore.cargar().catch(() => {})
})
</script>

<template>
  <div class="vista">
    <p class="resumen">{{ usuarios.length }} usuarios · {{ rolesStore.roles.length }} roles configurados</p>

    <input
      v-model="buscar"
      type="search"
      class="m-input"
      placeholder="Buscar por nombre o correo"
      aria-label="Buscar usuarios"
      autocomplete="off"
    />

    <p v-if="error" class="alert-error">{{ error }}</p>

    <p v-if="cargando && !usuarios.length" class="vacio">Cargando usuarios…</p>
    <p v-else-if="!filtrados.length && !error" class="vacio">
      {{ buscar ? 'Ningún usuario coincide con la búsqueda.' : 'No hay usuarios registrados.' }}
    </p>
    <ul v-else class="lista">
      <li v-for="u in filtrados" :key="u.id_usuario" class="usuario">
        <UserAvatar :nombre="u.nombre" :apellido="u.apellido" />
        <div class="datos">
          <strong>{{ u.nombre }} {{ u.apellido }}</strong>
          <span>{{ u.correo }}</span>
          <span class="etiquetas">
            <AppBadge :tone="tonoDeRol(rolesStore.nombreDe(u.id_rol))">{{ rolesStore.nombreDe(u.id_rol) }}</AppBadge>
            <AppBadge :tone="u.activo ? 'green' : 'gray'">{{ u.activo ? 'Activo' : 'Suspendido' }}</AppBadge>
          </span>
        </div>
      </li>
    </ul>

    <p class="nota">Para crear cuentas, editarlas o cambiar permisos, usa la versión web.</p>
  </div>
</template>

<style scoped>
.vista {
  display: flex;
  flex-direction: column;
  gap: 12px;
  padding: 14px 16px 20px;
}

.resumen {
  color: var(--color-text-muted);
  font-size: 13px;
}

.lista {
  display: grid;
  gap: 10px;
  padding: 0;
  margin: 0;
  list-style: none;
}

.usuario {
  display: flex;
  align-items: center;
  gap: 14px;
  padding: 12px 14px;
  background: var(--color-surface);
  border: 1px solid var(--color-border);
  border-radius: var(--radius-lg);
}

.usuario :deep(.avatar) {
  width: 44px;
  height: 44px;
  font-size: 14px;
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

.datos span:not(.etiquetas) {
  overflow: hidden;
  color: var(--color-text-muted);
  font-size: 13px;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.etiquetas {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
  margin-top: 4px;
}

.vacio {
  padding: 36px 16px;
  color: var(--color-text-muted);
  text-align: center;
}

.nota {
  color: var(--color-text-muted);
  font-size: 12.5px;
  text-align: center;
}
</style>
