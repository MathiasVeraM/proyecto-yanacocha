import '@/compartido/estilos/base.css'
import './estilos/movil.css'

import { createApp } from 'vue'
import { createPinia } from 'pinia'

import App from '@/compartido/App.vue'
import { registrarAlVencerSesion } from '@/compartido/api/http'
import { crearRouterMovil } from './router'

// Los estilos de la app móvil cuelgan de esta clase y no afectan a la web
document.documentElement.classList.add('movil')

const router = crearRouterMovil()
registrarAlVencerSesion(() => router.push({ name: 'login' }))

createApp(App).use(createPinia()).use(router).mount('#app')
