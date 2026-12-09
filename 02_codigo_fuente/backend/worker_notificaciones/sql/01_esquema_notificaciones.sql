-- =============================================================
-- Notificaciones (RF-11) - Bandeja interna, dispositivos y envíos push
-- Tablas: dispositivo_token, notificacion, envio_notificacion (esquema notificaciones)
-- Depende de public.usuario (servicio de accesos), por eso se ejecuta después de gestion_usuarios.sql.
-- Se puede ejecutar más de una vez: no borra ni duplica nada.
-- =============================================================

BEGIN;

CREATE SCHEMA IF NOT EXISTS notificaciones;

-- Tokens de Firebase Cloud Messaging de cada usuario. Un usuario puede tener varios dispositivos.
-- Solo los dispositivos Android reciben push; la web solo ve la bandeja y no registra token.
CREATE TABLE IF NOT EXISTS notificaciones.dispositivo_token (
    id_dispositivo  SERIAL PRIMARY KEY,
    id_usuario      INTEGER NOT NULL
                    REFERENCES public.usuario (id_usuario) ON DELETE CASCADE,
    token           VARCHAR(512) NOT NULL,
    plataforma      VARCHAR(10) NOT NULL,
    activo          BOOLEAN NOT NULL DEFAULT TRUE,
    fecha_registro  TIMESTAMP NOT NULL DEFAULT NOW(),
    CONSTRAINT uq_dispositivo_token UNIQUE (token),
    CONSTRAINT ck_dispositivo_plataforma CHECK (plataforma IN ('android', 'web'))
);

CREATE INDEX IF NOT EXISTS ix_dispositivo_usuario_activo
    ON notificaciones.dispositivo_token (id_usuario) WHERE activo;

-- Una fila por usuario destinatario: es lo que se ve en la bandeja y en el panel del usuario.
-- Un mismo evento genera una fila por usuario; (id_evento, id_usuario) evita duplicados si el
-- mensaje llega dos veces a RabbitMQ.
CREATE TABLE IF NOT EXISTS notificaciones.notificacion (
    id_notificacion  SERIAL PRIMARY KEY,
    id_usuario       INTEGER NOT NULL
                     REFERENCES public.usuario (id_usuario) ON DELETE CASCADE,
    id_evento        UUID NOT NULL,
    tipo             VARCHAR(40) NOT NULL,
    titulo           VARCHAR(150) NOT NULL,
    cuerpo           TEXT NOT NULL,
    prioridad        VARCHAR(10) NOT NULL DEFAULT 'normal',
    datos            JSONB NOT NULL DEFAULT '{}'::jsonb,
    leida            BOOLEAN NOT NULL DEFAULT FALSE,
    fecha_creacion   TIMESTAMP NOT NULL DEFAULT NOW(),
    CONSTRAINT uq_notificacion_evento_usuario UNIQUE (id_evento, id_usuario),
    CONSTRAINT ck_notificacion_prioridad CHECK (prioridad IN ('normal', 'alta'))
);

-- Listado de la bandeja de un usuario: las más recientes primero, filtrando por no leídas
CREATE INDEX IF NOT EXISTS ix_notificacion_usuario_leida_fecha
    ON notificaciones.notificacion (id_usuario, leida, fecha_creacion DESC);

-- Un registro por cada intento de envío a FCM (puede haber varios intentos para el mismo par).
-- Permite saber qué dispositivos ya recibieron la notificación y reintentar solo los pendientes.
CREATE TABLE IF NOT EXISTS notificaciones.envio_notificacion (
    id_envio         SERIAL PRIMARY KEY,
    id_notificacion  INTEGER NOT NULL
                     REFERENCES notificaciones.notificacion (id_notificacion) ON DELETE CASCADE,
    id_dispositivo   INTEGER NOT NULL
                     REFERENCES notificaciones.dispositivo_token (id_dispositivo) ON DELETE CASCADE,
    estado           VARCHAR(10) NOT NULL,
    error            TEXT,
    fecha_envio      TIMESTAMP NOT NULL DEFAULT NOW(),
    CONSTRAINT ck_envio_estado CHECK (estado IN ('enviada', 'fallida'))
);

CREATE INDEX IF NOT EXISTS ix_envio_notificacion
    ON notificaciones.envio_notificacion (id_notificacion);
CREATE INDEX IF NOT EXISTS ix_envio_dispositivo
    ON notificaciones.envio_notificacion (id_dispositivo);

COMMIT;
