import type { BadgeTone } from '@/compartido/components/AppBadge.vue'

// Acepta tanto los nombres de la base de datos (Administrativa, Veterinaria, Voluntarios)
// como sus variantes en masculino/singular
const TONOS_POR_ROL: Record<string, BadgeTone> = {
  administrativa: 'green',
  administrador: 'green',
  veterinaria: 'blue',
  veterinario: 'blue',
  'manejo de animales': 'amber',
  voluntarios: 'indigo',
  voluntario: 'indigo',
}

export function tonoDeRol(nombreRol: string): BadgeTone {
  return TONOS_POR_ROL[nombreRol.toLowerCase()] ?? 'gray'
}
