# Worker de notificaciones - Yanacocha

Consume los eventos críticos que publican los servicios (RabbitMQ), guarda la notificación de cada usuario
destinatario en la bandeja interna (PostgreSQL, esquema `notificaciones`) y envía el push por Firebase
Cloud Messaging (FCM) a los dispositivos Android. Cubre el RF-11.

**No expone ningún puerto.** Solo hace conexiones de salida: RabbitMQ, PostgreSQL y FCM.

## Cómo funciona

1. Los servicios publican un evento en el exchange `notificaciones` de RabbitMQ.
2. El worker lo toma de su cola `notificaciones.push` y valida el mensaje contra el contrato.
3. Según el `tipo`, consulta los roles destino y busca los usuarios activos de esos roles (tabla `public.usuario`, solo lectura).
4. Guarda una notificación por usuario en `notificaciones.notificacion`. Si el evento ya se había procesado, no duplica nada.
5. Envía el push por FCM a los dispositivos Android activos de esos usuarios y registra cada intento en `notificaciones.envio_notificacion`.
6. Si FCM informa que un token ya no sirve, lo desactiva.

Los usuarios de la web no reciben push: ven la notificación en su bandeja.

## Estructura

```
worker_notificaciones/
├── Dockerfile, requirements*.in (directas), requirements*.txt (lock con hashes), pytest.ini, .env.example
├── sql/                      # esquema notificaciones
├── src/
│   ├── main.py               # arma las piezas y arranca
│   ├── config.py             # variables de entorno
│   ├── eventos/              # contrato del mensaje (evento.py) y catálogo de roles y prioridades (catalogo.py)
│   ├── servicio/             # caso de uso (procesar_evento.py) e interfaces que necesita (puertos.py)
│   ├── repositorios/         # acceso a PostgreSQL: usuarios, bandeja, envíos, dispositivos
│   ├── push/                 # envío por FCM (fcm.py) o desactivado (desactivado.py)
│   └── consumidor/           # lectura de RabbitMQ (rabbitmq.py) y marca de vida (latido.py)
└── tests/
```

Para agregar un evento nuevo basta con sumarlo a `TipoEvento` y a `REGLAS` en `eventos/catalogo.py`.
El procesador depende de las interfaces de `puertos.py`, no de PostgreSQL ni de Firebase; solo `main.py` conoce las clases concretas.

## Configuración

Variables en `worker_notificaciones/.env` (ver `.env.example`):

| Variable | Obligatoria | Descripción |
|---|---|---|
| `DATABASE_URL` | sí | Misma base que usan los demás servicios |
| `RABBITMQ_URL` | sí | En Docker Compose la define el compose |
| `FIREBASE_CREDENTIALS_FILE` | no | Cuenta de servicio de Firebase. Sin ella se guarda la bandeja pero no se envía push |
| `WORKER_PREFETCH` | no | Mensajes en vuelo (10 por defecto) |
| `WORKER_SEGUNDOS_REINTENTO` | no | Espera antes de reconectar a RabbitMQ (5 por defecto) |

La credencial de Firebase se coloca en `worker_notificaciones/secretos/` (no se versiona) y el compose la monta en
`/run/secretos/`, por ejemplo `FIREBASE_CREDENTIALS_FILE=/run/secretos/firebase-service-account.json`.

## Qué pasa cuando algo falla

- **Mensaje que no cumple el contrato, o error al procesarlo:** va a la cola `notificaciones.push.fallidos` para revisarlo a mano. No se reencola, para no quedar en un ciclo.
- **RabbitMQ se cae:** el worker reconecta solo.
- **Un push falla (FCM caído, por ejemplo):** queda registrado como `fallida`, la notificación sigue en la bandeja y el worker continúa. Solo se reintenta si el mensaje se vuelve a entregar.
- **Mensaje entregado dos veces:** no duplica notificaciones (índice único) ni pushes ya enviados.
- **La cola `notificaciones.push` la crea el worker al arrancar.** Los eventos publicados antes de que el worker haya corrido por primera vez se pierden, porque el exchange no tiene a dónde enviarlos.

El estado del contenedor (`healthy`) depende de un archivo que el worker actualiza mientras está conectado a RabbitMQ.

## Contrato de eventos

### Exchange

| Dato | Valor |
|---|---|
| Nombre | `notificaciones` |
| Tipo | `topic` |
| Durable | sí |

Quien publica y el worker lo declaran con estos mismos parámetros (declararlo es idempotente).
El nombre de la cola del worker y de su cola de mensajes fallidos se definen en el propio worker.

### Catálogo de eventos

La routing key es igual al campo `tipo` del mensaje.

| `tipo` | Lo publica | Cuándo |
|---|---|---|
| `animal.ingresado` | servicio_gestion_animal | Se registra un animal nuevo |
| `animal.fallecido` | servicio_gestion_animal | El animal pasa a estado `fallecido` (solo en la transición) |
| `diagnostico.critico` | servicio_gestion_animal | Un diagnóstico pasa a `es_critico = true` (al crearlo o al editarlo) |
| `observacion.registrada` | servicio_actividades | Se registra una observación nueva |
| `observacion.alerta` | servicio_actividades | La observación genera alerta de la HU-10 (Comportamiento o Estado Físico con severidad media o alta). Se publica además de `observacion.registrada` |
| `donacion.ingresada` | *(nadie todavía)* | Reservado: está en el catálogo, pero ningún servicio lo publica hasta que exista el módulo de donaciones |

En el mismo exchange se publican además estos eventos, que **no generan notificaciones** (este worker no los
escucha): los consume el worker de recálculo de `servicio_bienestar` (ver su README). Siguen el mismo formato de mensaje.

| `tipo` | Lo publica | Cuándo | Claves de `datos` |
|---|---|---|---|
| `diagnostico.guardado` | servicio_gestion_animal | Se crea o edita un diagnóstico | `id_animal`, `id_diagnostico` |
| `tratamiento.guardado` | servicio_gestion_animal | Se crea o edita un tratamiento | `id_animal`, `id_tratamiento` |
| `actividad.completada` | servicio_actividades | Se completa una actividad (también desde la sincronización offline) | `id_actividad` y, si tiene, `id_animal` |
| `actividad.reabierta` | servicio_actividades | Se reabre una actividad completada | `id_actividad` y, si tiene, `id_animal` |

No se publica nada cuando una operación se repite sin cambiar nada (por ejemplo, el reintento de una
observación sincronizada desde el modo offline con el mismo `id_cliente`).

### Mensaje

Cuerpo JSON en UTF-8, `content_type: application/json`, `delivery_mode: 2` (persistente).

```json
{
  "id_evento": "5f0c1d52-3c1e-4a4f-9a3e-0a8d4e6c9b11",
  "tipo": "animal.fallecido",
  "version": 1,
  "ocurrido_en": "2026-12-02T14:30:00-05:00",
  "titulo": "Deceso de un ejemplar",
  "cuerpo": "Falleció el ejemplar YC-2026-0007 (Yaku).",
  "datos": {
    "id_animal": 7
  }
}
```

| Campo | Tipo | Descripción |
|---|---|---|
| `id_evento` | texto (UUID) | Identifica el hecho. Se genera una sola vez al publicar. El worker lo usa para no duplicar notificaciones si el mensaje se entrega dos veces |
| `tipo` | texto | Uno de los valores del catálogo |
| `version` | entero | Versión del formato. Hoy es `1` |
| `ocurrido_en` | texto (ISO 8601 con zona) | Momento en que ocurrió el hecho |
| `titulo` | texto | Título que ve el usuario |
| `cuerpo` | texto | Detalle que ve el usuario |
| `datos` | objeto | Identificadores para navegar desde la notificación. No contiene datos personales |

`datos` según el evento:

| `tipo` | Claves de `datos` |
|---|---|
| `animal.ingresado`, `animal.fallecido` | `id_animal` |
| `diagnostico.critico` | `id_animal`, `id_diagnostico` |
| `observacion.registrada`, `observacion.alerta` | `id_actividad`, `id_observacion` y, si se conoce, `id_animal` |
| `donacion.ingresada` | por definir cuando exista el módulo |

### Roles destino y prioridad

**No viajan en el mensaje.** Los define el worker a partir de `tipo`, en un solo lugar. Así los servicios
publican el hecho y no deciden a quién le llega.

| `tipo` | Roles que lo reciben | Prioridad |
|---|---|---|
| `animal.ingresado` | administrador, veterinaria, manejo animal | **alta** |
| `animal.fallecido` | administrador, veterinaria, manejo animal | **alta** |
| `diagnostico.critico` | administrador, veterinaria | normal |
| `observacion.registrada` | administrador, manejo animal | normal |
| `observacion.alerta` | veterinaria, manejo animal | normal |
| `donacion.ingresada` | administrador | normal |

### Reglas para quien publica

- Publicar **después** del `commit` de la operación, nunca antes.
- Si RabbitMQ no está disponible, registrar el error en el log y seguir: la operación del usuario no debe fallar.
- No incluir contraseñas, correos ni otros datos personales en el mensaje.

## Dependencias

`requirements.txt` y `requirements-dev.txt` son archivos generados con hashes (el Dockerfile los instala con `--require-hashes`). Para cambiar una dependencia, editar `requirements.in` o `requirements-dev.in` y regenerarlos:

```
docker run --rm -v "$PWD:/w" -w /w python:3.12.12-slim-bookworm sh -c "pip install -q pip-tools && pip-compile -q --generate-hashes --allow-unsafe --strip-extras -o requirements.txt requirements.in && pip-compile -q --generate-hashes --allow-unsafe --strip-extras -o requirements-dev.txt requirements-dev.in"
```
