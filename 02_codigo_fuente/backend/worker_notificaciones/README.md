# Worker de notificaciones - Yanacocha

Consume los eventos críticos que publican los servicios (RabbitMQ), guarda la notificación de cada usuario
destinatario en la bandeja interna (PostgreSQL, esquema `notificaciones`) y envía el push por Firebase
Cloud Messaging (FCM) a los dispositivos Android. Cubre el RF-11.

**No expone ningún puerto.** Solo hace conexiones de salida: RabbitMQ, PostgreSQL y FCM.

> Este README se completa a medida que se construye el worker. Por ahora contiene el contrato de eventos
> (el acuerdo entre quienes publican y el worker).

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
