# Frontend · Yanacocha

Un solo proyecto Vue/Vite que produce **dos aplicaciones** distintas: la web y la app móvil
(Capacitor → APK). Cada una tiene su carpeta; lo que usan las dos vive en `compartido/`.

```
src/
├── main.ts          Punto de entrada: elige web o móvil al compilar (VITE_APP_MOVIL)
├── compartido/      Lo que usan AMBAS apps
│   ├── api/           cliente HTTP, auth, cache y API de actividades
│   ├── stores/        sesión (auth)
│   ├── config/ types/ constantes y tipos de actividades/módulos
│   ├── components/    IconoTipo
│   ├── estilos/       base.css (paleta y tipografía)
│   └── assets/        logos e imágenes
├── web/             Solo la web (escritorio): views, layouts, components, router, stores, api…
└── movil/           Solo la app móvil: views, layouts, components, router, offline, stores…
```

Reglas: `web/` y `movil/` **no se importan entre sí**; ambas pueden importar de `compartido/`;
`compartido/` no importa de ninguna de las dos. Al compilar, la otra app no entra al bundle.

## Variables de entorno

| Archivo | Uso |
|---|---|
| `.env.example` | Plantilla. Cópiala a `.env` (web y variables de Docker) |
| `.env.movil` | Modo móvil: `VITE_APP_MOVIL=true` y el gateway por defecto del emulador |
| `.env.movil.local` | Solo tu PC (ignorado por git): pruebas con `pnpm dev:movil` |

## Comandos (sin Docker)

```sh
pnpm install
pnpm dev            # web en http://localhost:5173
pnpm dev:movil      # app móvil en el navegador
pnpm build          # web para producción
pnpm android:sync   # compila en modo móvil y sincroniza con android/
```

## Con Docker (sin instalar Node, Java ni Android Studio)

```sh
cp .env.example .env            # y ajusta APK_API_URL con la IP de tu PC
docker compose up               # genera el APK y levanta la web en http://localhost:5173
docker compose run --rm apk     # solo el APK  →  apk-salida/yanacocha-debug.apk
docker compose up web           # solo la web
```

Primer build: varios minutos (descarga el SDK de Android y Gradle). Los siguientes usan caché.

Sin compose, el mismo proceso (sirve también en GitHub Actions):

```sh
docker build -f Dockerfile.apk --target export \
  --build-arg VITE_API_URL=https://api.midominio.com \
  --output type=local,dest=./apk-salida .
```

### A qué gateway se conecta el APK

La dirección queda fija dentro del APK al compilarlo (`APK_API_URL` / `VITE_API_URL`):

- **Emulador de Android:** `http://10.0.2.2:8000`
- **Teléfono real (misma Wi-Fi):** `http://<IP de tu PC>:8000` (`ipconfig` → IPv4). El gateway debe
  escuchar en `0.0.0.0` y el firewall de Windows debe permitir el puerto 8000.
- **VPS:** `https://api.tudominio.com`

El gateway debe permitir el origen `http://localhost` en `CORS_ORIGINS` (así se presenta el APK).

### Notificaciones push (FCM)

Coloca `google-services.json` en `android/app/` antes de compilar; Gradle aplica el plugin de
Google Services solo si el archivo existe. El `appId` registrado en Firebase es `ec.yanacocha.fauna`.
