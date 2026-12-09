import '@/compartido/estilos/base.css'

import { createApp } from 'vue'
import { createPinia } from 'pinia'

import App from '@/compartido/App.vue'
import { registrarAlVencerSesion } from '@/compartido/api/http'
import { crearRouterWeb } from './router'

const router = crearRouterWeb()
registrarAlVencerSesion(() => router.push({ name: 'login' }))

createApp(App).use(createPinia()).use(router).mount('#app')
