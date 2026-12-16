# Servicio de Bienestar - Yanacocha

Índice de bienestar animal (HU-13, RF-13). Puerto **8005** · Prefijo **`/api/bienestar`** · Esquema **`bienestar`**.
En el gateway pertenece al módulo «Bienestar animal y Estadísticas» (`servicio-estadisticas`).

Calcula un índice de 0 a 100 por animal con el **modelo de los Cinco Dominios**: los dominios 1 a 4 (nutrición,
ambiente físico, salud y comportamiento) se puntúan con datos que ya existen en gestión animal y actividades; el
dominio 5 (estado mental) es el resultado: el índice y su Estado de Bienestar. No pide datos nuevos a nadie.

## Cómo se calcula

El motor está en [`src/logica_negocio/calculo.py`](src/logica_negocio/calculo.py) (funciones puras, sin base de datos).

| Dominio | Indicador | Dato que usa | Puntos |
|---|---|---|---|
| Nutrición | Condición corporal | último valor de signos vitales (30 días) | 3 → 100; 2 o 4 → 60; 1 o 5 → 20 |
| | Tomas de alimentación | completadas / programadas que ya debían hacerse (7 días) | porcentaje |
| | Tendencia de peso | dos últimos pesos (el último de hace 30 días o menos) | baja > 10 % → 20; baja > 5 % → 60; sube > 10 % (adulto) → 70; si no, 100 |
| Ambiente físico | Observaciones de recinto | observaciones «recinto» del animal o de su recinto (30 días) | 100 − penalización |
| | Limpiezas del recinto | completadas / programadas (14 días) | porcentaje |
| Salud | Estado clínico | diagnósticos críticos (30 días) y tratamientos en curso | 100 − 40 por crítico − 20 por tratamiento |
| | Signos clínicos | hidratación, mucosas y llenado capilar | promedio de sus tablas |
| | Observaciones de estado físico | observaciones «estado físico» (30 días) | 100 − penalización |
| Comportamiento | Actitud | último valor de signos vitales | alerta 100; agitado 50; deprimido 40; estuporoso 0 |
| | Observaciones de comportamiento | observaciones «comportamiento» (30 días) | 100 − penalización |
| | Enriquecimientos | realizados en 14 días, meta 4 | 25 por cada uno, hasta 100 |

Penalización de observaciones: baja 5, media 15, alta 30. Solo cuenta la más severa de cada categoría por día.

Reglas, en orden (se pueden comprobar a mano, CA-02):

1. Cada indicador vale de 0 a 100, redondeado a entero. Sin datos no se cuenta (no vale 0).
2. Cada dominio es el promedio de sus indicadores con datos (2 decimales).
3. El índice es el promedio de los dominios ponderado con la versión vigente de las ponderaciones. Si un dominio
   no tiene datos, su peso se reparte entre los demás.
4. Estado según el índice redondeado: 80-100 **bueno**, 60-79 **aceptable**, 40-59 **en riesgo**, 0-39 **crítico**.
5. **Bandera roja:** si un dominio queda por debajo de 40, el estado no pasa de «en riesgo».
6. Sin ningún diagnóstico veterinario registrado no hay índice: estado **sin datos**.

La **confianza** indica cuántos indicadores tenían datos: alta (75 % o más), media (50 % o más) o baja.

Ponderaciones iniciales (versión 1): nutrición 25, ambiente 15, salud 35, comportamiento 25. Solo el administrador
las cambia; cada cambio es una versión nueva y recalcula los índices. Las severidades de las observaciones las
elige quien observa (guía de severidad en la app); esa parte es subjetiva por ahora.

## Endpoints

| Método y ruta | Quién | Qué hace |
|---|---|---|
| `GET /api/bienestar/animales` | todos los roles con el módulo | Último índice de cada animal en el centro |
| `GET /api/bienestar/animales/{id}` | todos los roles con el módulo | Índice con el desglose por dominio e indicador, causas principales y variación |
| `GET /api/bienestar/animales/{id}/historial?dias=90` | todos los roles con el módulo | Cálculos de los últimos días (1 a 365), para la gráfica de tendencia |
| `GET /api/bienestar/ponderaciones` | todos los roles con el módulo | Versiones de las ponderaciones; la primera es la vigente |
| `POST /api/bienestar/ponderaciones` | administrador | Nueva versión (deben sumar 100; 409 si son iguales a las vigentes) |
| `GET /health`, `GET /health/ready` | sin token | Liveness y base de datos |

**CA-05:** no hay rutas para editar ni borrar cálculos; el gateway rechaza cualquier escritura en
`/api/bienestar` salvo `POST /ponderaciones` del administrador, y en la base un trigger impide `UPDATE` y `DELETE`
en `bienestar.calculo` y `bienestar.ponderacion`.

## Cuándo se recalcula

Cada cálculo se guarda como una fila nueva (es el historial de la tendencia) con su `origen`:

| Origen | Cuándo |
|---|---|
| `evento:<tipo>` | El worker recibe un evento de RabbitMQ (ver abajo) |
| `programado` | Recálculo diario de todos los animales, desde `HORA_RECALCULO_DIARIO`. Solo guarda si algo cambió |
| `ponderacion` | El administrador guarda nuevas ponderaciones |
| `consulta` | Se consulta un animal que todavía no tenía cálculo (así la API funciona aunque no corra el worker) |

### Worker de recálculo

La misma imagen corre la API (`uvicorn`, por defecto) y el worker (`python -m src.worker`). El worker escucha la
cola `bienestar.recalculo` en el exchange `notificaciones` (contrato: `worker_notificaciones/README.md`); los
mensajes que fallan van a `bienestar.recalculo.fallidos` y no se reintentan solos.

| Evento | Lo publica | Animales que recalcula |
|---|---|---|
| `diagnostico.guardado` | gestión animal | el del diagnóstico |
| `tratamiento.guardado` | gestión animal | el del diagnóstico del tratamiento |
| `actividad.completada`, `actividad.reabierta` | actividades | el de la actividad; en una limpieza, los del recinto |
| `observacion.registrada` | actividades | el de la actividad; en una limpieza, los del recinto |
| `animal.ingresado` | gestión animal | el animal nuevo |

Los cuatro primeros son solo para este worker: no generan notificaciones. Mientras el worker no haya arrancado
una vez, la cola no existe y esos eventos se pierden (el recálculo diario y la consulta lo compensan).

## Base de datos

Script: [`sql/01_esquema_bienestar.sql`](sql/01_esquema_bienestar.sql). Se puede ejecutar más de una vez.

- En una base nueva lo ejecuta `db-init.sh` (compose local y de pruebas).
- En una base que **ya existe** (la real o un volumen local creado antes), `db-init.sh` no hace nada: hay que
  ejecutarlo a mano una vez, después de los scripts de accesos y gestión animal:

  ```bash
  psql "$DATABASE_URL" -v ON_ERROR_STOP=1 -f sql/01_esquema_bienestar.sql
  ```

Lee (nunca escribe) tablas de `public`, `gestion_animal` y `actividades`; ver [`src/modelos/externos.py`](src/modelos/externos.py).

## Variables de entorno

Ver [`.env.example`](.env.example): `DATABASE_URL`, `SECRET_KEY` (la misma del gateway; solo la API),
`RABBITMQ_URL` (solo el worker) y `HORA_RECALCULO_DIARIO` (0-23, por defecto 2).

## Ejecutar y probar

```bash
pip install -r requirements-dev.txt
uvicorn src.main:app --reload --port 8005     # API; documentación en http://localhost:8005/docs
python -m src.worker                          # worker (necesita RABBITMQ_URL)
pytest                                        # pruebas unitarias con SQLite en memoria
```
