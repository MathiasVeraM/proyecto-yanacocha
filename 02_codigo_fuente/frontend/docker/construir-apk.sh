#!/bin/sh
# Genera el APK de la app móvil. Es el ÚNICO lugar donde están los pasos: lo ejecutan tanto
# `Dockerfile.apk` (docker build) como el servicio `apk` de docker-compose.yml.
#
#   SRC  código fuente del frontend (solo lectura)
#   WORK copia de trabajo: aquí viven node_modules y la compilación de Gradle, así el
#        proyecto de tu PC (node_modules de Windows, android/local.properties) no se toca
set -eu

SRC="${SRC:-/src}"
WORK="${WORK:-/app}"
SALIDA="${SALIDA:-/salida}"
TIPO="${APK_TIPO:-debug}"   # debug | release

: "${VITE_API_URL:?Falta VITE_API_URL: dirección del gateway que usará el APK}"
export VITE_APP_MOVIL=true

echo "==> API del APK: $VITE_API_URL  (tipo: $TIPO)"

# La configuración de Firebase no se versiona: sin ella el APK funciona, pero no recibe notificaciones push
if [ ! -s "$SRC/android/app/google-services.json" ]; then
  echo "==> AVISO: falta android/app/google-services.json; el APK no recibirá notificaciones push." >&2
fi

echo "==> 1/5 Copiando el código"
mkdir -p "$WORK"
rsync -a --delete \
  --exclude=node_modules --exclude=dist --exclude=apk-salida \
  --exclude='.env' --exclude='.env.*.local' --exclude='*.local' \
  --exclude=android/local.properties --exclude=android/.gradle \
  --exclude='android/build' --exclude='android/app/build' \
  "$SRC"/ "$WORK"/
cd "$WORK"

echo "==> 2/5 Instalando dependencias"
pnpm install --frozen-lockfile

echo "==> 3/5 Compilando el frontend en modo móvil"
pnpm build:movil

echo "==> 4/5 Sincronizando con Android (Capacitor)"
pnpm exec cap sync android

echo "==> 5/5 Compilando el APK con Gradle"
cd android
# En Windows el repositorio puede traer gradlew con finales de línea CRLF
sed -i 's/\r$//' gradlew
chmod +x gradlew
echo "sdk.dir=$ANDROID_HOME" > local.properties
if [ "$TIPO" = "release" ]; then TAREA=assembleRelease; else TAREA=assembleDebug; fi
./gradlew --no-daemon "$TAREA"

mkdir -p "$SALIDA"
APK=$(find app/build/outputs/apk/"$TIPO" -name '*.apk' | head -n 1)
cp "$APK" "$SALIDA/yanacocha-$TIPO.apk"
echo "==> Listo: $SALIDA/yanacocha-$TIPO.apk"
