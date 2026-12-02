const formato = new Intl.RelativeTimeFormat('es', { numeric: 'auto' })

const MINUTO = 60
const HORA = 60 * MINUTO
const DIA = 24 * HORA

// "ahora", "hace 5 minutos", "ayer"… Después de una semana muestra la fecha.
// `fecha` es hora del centro sin zona: el navegador la toma como hora local, igual que en el resto del sistema.
export function tiempoRelativo(fecha: string, ahora: number = Date.now()): string {
  const momento = new Date(fecha)
  const segundos = Math.round((momento.getTime() - ahora) / 1000)
  const distancia = Math.abs(segundos)

  if (distancia < MINUTO) return 'ahora'
  if (distancia < HORA) return formato.format(Math.round(segundos / MINUTO), 'minute')
  if (distancia < DIA) return formato.format(Math.round(segundos / HORA), 'hour')
  if (distancia < 7 * DIA) return formato.format(Math.round(segundos / DIA), 'day')
  return momento.toLocaleDateString('es-EC', { day: 'numeric', month: 'short', year: 'numeric' })
}
