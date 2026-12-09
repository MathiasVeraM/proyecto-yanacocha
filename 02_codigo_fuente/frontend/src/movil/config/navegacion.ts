// Cómo se muestra cada módulo en la barra inferior. La clave es el nombre de la ruta de ITEMS_NAVEGACION
// (compartido/config/modulos.ts), que es el mismo que usa el menú lateral de la web.
// `icono` es el trazo (path) de un SVG de 24 × 24.
export const ICONOS_MODULO: Record<string, { corto: string; icono: string }> = {
  fichas: {
    corto: 'Fichas',
    icono: 'M6 3.5h12v17H6ZM9 8h6M9 12h6M9 16h3',
  },
  planificacion: {
    corto: 'Planificación',
    icono: 'M4.5 6.5h15v13h-15ZM4.5 10.5h15M8.5 4v4M15.5 4v4',
  },
  bienestar: {
    corto: 'Bienestar',
    icono: 'M12 20s-7-4.4-7-9.5A4 4 0 0 1 12 8a4 4 0 0 1 7 2.5C19 15.6 12 20 12 20Z',
  },
  usuarios: {
    corto: 'Usuarios',
    icono: 'M12 3.5l7 3v5c0 4.5-3 7.5-7 9-4-1.5-7-4.5-7-9v-5ZM9 12l2 2 4-4',
  },
}
