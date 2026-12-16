-- =============================================================
-- Servicio de Bienestar - Índice de bienestar animal (HU-13, RF-13)
-- Tablas: ponderacion, calculo (esquema bienestar)
-- Requiere: public.usuario (servicio de accesos) y gestion_animal.animal.
-- Se puede ejecutar más de una vez: no borra ni duplica nada.
-- =============================================================

BEGIN;

CREATE SCHEMA IF NOT EXISTS bienestar;

-- Peso de cada dominio en el índice. Cada cambio es una versión nueva: las anteriores no se modifican,
-- así cada cálculo se puede comprobar a mano con la versión que usó (CA-02 y CA-06).
CREATE TABLE IF NOT EXISTS bienestar.ponderacion (
    id_ponderacion       SERIAL PRIMARY KEY,
    version              INTEGER  NOT NULL UNIQUE,
    peso_nutricion       SMALLINT NOT NULL,
    peso_ambiente        SMALLINT NOT NULL,
    peso_salud           SMALLINT NOT NULL,
    peso_comportamiento  SMALLINT NOT NULL,
    -- NULL solo en la versión inicial, que la crea este script
    id_usuario           INTEGER REFERENCES public.usuario (id_usuario) ON DELETE RESTRICT,
    fecha_registro       TIMESTAMP NOT NULL DEFAULT NOW(),
    CONSTRAINT ck_ponderacion_rangos CHECK (
        peso_nutricion BETWEEN 0 AND 100 AND peso_ambiente BETWEEN 0 AND 100
        AND peso_salud BETWEEN 0 AND 100 AND peso_comportamiento BETWEEN 0 AND 100
    ),
    CONSTRAINT ck_ponderacion_suma CHECK (
        peso_nutricion + peso_ambiente + peso_salud + peso_comportamiento = 100
    )
);

-- Versión inicial: Nutrición 25, Ambiente 15, Salud 35, Comportamiento 25
INSERT INTO bienestar.ponderacion (version, peso_nutricion, peso_ambiente, peso_salud, peso_comportamiento)
VALUES (1, 25, 15, 35, 25)
ON CONFLICT (version) DO NOTHING;

-- Cada cálculo del índice de un animal. Nunca se edita: el historial alimenta la gráfica de tendencia (CA-07).
CREATE TABLE IF NOT EXISTS bienestar.calculo (
    id_calculo              BIGSERIAL PRIMARY KEY,
    id_animal               INTEGER NOT NULL REFERENCES gestion_animal.animal (id_animal) ON DELETE RESTRICT,
    id_ponderacion          INTEGER NOT NULL REFERENCES bienestar.ponderacion (id_ponderacion) ON DELETE RESTRICT,
    indice                  NUMERIC(5, 2),
    estado                  VARCHAR(12) NOT NULL,
    puntaje_nutricion       NUMERIC(5, 2),
    puntaje_ambiente        NUMERIC(5, 2),
    puntaje_salud           NUMERIC(5, 2),
    puntaje_comportamiento  NUMERIC(5, 2),
    bandera_roja            BOOLEAN  NOT NULL DEFAULT FALSE,
    indicadores_con_datos   SMALLINT NOT NULL,
    indicadores_total       SMALLINT NOT NULL,
    -- Datos de entrada y puntos de cada indicador, para mostrar y comprobar el cálculo
    detalle                 JSONB    NOT NULL,
    -- Qué lo originó: 'evento:<tipo>', 'consulta', 'programado' o 'ponderacion'
    origen                  VARCHAR(40) NOT NULL,
    fecha_calculo           TIMESTAMP NOT NULL DEFAULT NOW(),
    CONSTRAINT ck_calculo_estado
        CHECK (estado IN ('bueno', 'aceptable', 'en_riesgo', 'critico', 'sin_datos')),
    CONSTRAINT ck_calculo_indice CHECK (indice IS NULL OR indice BETWEEN 0 AND 100),
    CONSTRAINT ck_calculo_sin_datos CHECK ((estado = 'sin_datos') = (indice IS NULL))
);

CREATE INDEX IF NOT EXISTS ix_calculo_animal_fecha ON bienestar.calculo (id_animal, fecha_calculo DESC);
CREATE INDEX IF NOT EXISTS ix_calculo_id_ponderacion ON bienestar.calculo (id_ponderacion);
CREATE INDEX IF NOT EXISTS ix_ponderacion_id_usuario ON bienestar.ponderacion (id_usuario);

-- CA-05: ni el índice ni las ponderaciones guardadas se pueden modificar o borrar, tampoco desde la base.
CREATE OR REPLACE FUNCTION bienestar.impedir_cambios() RETURNS trigger
LANGUAGE plpgsql AS $$
BEGIN
    RAISE EXCEPTION 'Los registros de bienestar.% no se pueden modificar ni borrar', TG_TABLE_NAME;
END;
$$;

DROP TRIGGER IF EXISTS tg_calculo_inmutable ON bienestar.calculo;
CREATE TRIGGER tg_calculo_inmutable
    BEFORE UPDATE OR DELETE ON bienestar.calculo
    FOR EACH ROW EXECUTE FUNCTION bienestar.impedir_cambios();

DROP TRIGGER IF EXISTS tg_ponderacion_inmutable ON bienestar.ponderacion;
CREATE TRIGGER tg_ponderacion_inmutable
    BEFORE UPDATE OR DELETE ON bienestar.ponderacion
    FOR EACH ROW EXECUTE FUNCTION bienestar.impedir_cambios();

COMMIT;
