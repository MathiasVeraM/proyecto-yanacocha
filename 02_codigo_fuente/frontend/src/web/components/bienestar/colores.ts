import { UMBRAL_BANDERA_ROJA } from '@/compartido/config/bienestar'

// Color de la barra de un dominio: verde desde 60, ámbar bajo 60, rojo bajo la bandera roja
export function colorPuntaje(puntaje: number | null) {
  if (puntaje === null) return 'var(--color-border)'
  if (puntaje < UMBRAL_BANDERA_ROJA) return '#c0584d'
  if (puntaje < 60) return '#d08a2c'
  return 'var(--color-primary)'
}
