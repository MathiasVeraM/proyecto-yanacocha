// Punto de entrada único. Se elige la app al compilar (`--mode movil` → VITE_APP_MOVIL=true).
// La condición lee la variable directamente (no `esMovil`) para que Vite la sustituya por un
// literal y elimine la rama contraria: la web no lleva código móvil y el APK no lleva la web.
if (import.meta.env.VITE_APP_MOVIL === 'true') {
  import('@/movil/main')
} else {
  import('@/web/main')
}
