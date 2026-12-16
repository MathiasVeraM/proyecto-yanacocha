from datetime import date, datetime, time, timedelta
from math import ceil

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from src.config import HORIZONTE_TOMAS_DIAS
from src.database import Base
from src.esquemas.actividad_schema import ActividadBaseCreate
from src.eventos import bienestar
from src.modelos.actividad_alimentacion_model import ActividadAlimentacionModel
from src.modelos.actividad_enriquecimiento_model import ActividadEnriquecimientoModel
from src.modelos.actividad_entrenamiento_model import ActividadEntrenamientoModel
from src.modelos.actividad_tratamiento_model import ActividadTratamientoModel
from src.modelos.fechas import ahora_local, hoy_local
from src.logica_negocio import reglas_actividad as reglas
from src.repositorios.actividad_repo import ActividadRepository, actividad_a_dict
from src.repositorios.dieta_repo import DietaRepository
from src.repositorios.referencias_repo import ReferenciasRepository


HORIZONTE_TRATAMIENTOS_DIAS = 7


class ActividadService:
    @staticmethod
    def _validar_datos(tipo: str, datos: dict) -> None:
        tipos_validos = {
            "alimentacion",
            "enriquecimiento",
            "entrenamiento",
            "limpieza",
        }
        if tipo not in tipos_validos:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="Tipo de actividad no válido",
            )

        horas = datos.get("duracion_horas", 0)
        minutos = datos.get("duracion_minutos", 0)
        if horas < 0 or horas > 32767 or minutos < 0 or minutos > 59:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="La duración de la actividad no es válida",
            )
        duracion_total = horas * 60 + minutos
        if tipo == "limpieza":
            if datos.get("id_recinto") is None or datos.get("id_animal") is not None:
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                    detail="La limpieza requiere recinto y no puede asociarse a un animal",
                )
            if duracion_total <= 0:
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                    detail="La limpieza requiere duración mayor que cero",
                )
            return

        if datos.get("id_animal") is None:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="La actividad requiere id_animal",
            )
        if tipo == "entrenamiento":
            if (
                duracion_total <= 0
                or datos.get("hora_programada") is None
                or not str(datos.get("objetivo_entrenamiento", "")).strip()
                or not str(datos.get("tipo_refuerzo", "")).strip()
                or len(str(datos.get("tipo_refuerzo", ""))) > 150
            ):
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                    detail="El entrenamiento requiere objetivo, refuerzo, hora y duración positiva",
                )
        elif tipo == "enriquecimiento":
            if (
                datos.get("hora_programada") is None
                or datos.get("tipo_enriquecimiento")
                not in {"social", "sensorial", "alimenticio", "cognitivo"}
                or not str(datos.get("descripcion_estimulo", "")).strip()
            ):
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                    detail="El enriquecimiento requiere tipo, estímulo y hora válidos",
                )
        elif datos.get("id_dieta") is None:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="La alimentación requiere id_dieta",
            )

    @staticmethod
    def _verificar_referencias(db: Session, tipo: str, datos: dict) -> None:
        if tipo == "limpieza":
            if not ReferenciasRepository.existe_recinto(db, datos["id_recinto"]):
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail="Recinto no encontrado",
                )
            return

        if not ReferenciasRepository.existe_animal(db, datos["id_animal"]):
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Animal no encontrado",
            )
        if tipo == "alimentacion":
            dieta = DietaRepository.obtener_por_id(db, datos["id_dieta"])
            if dieta is None:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail="Dieta no encontrada",
                )
            if dieta.id_animal != datos["id_animal"]:
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                    detail="La dieta no pertenece al animal indicado",
                )

    @staticmethod
    def _separar_detalle(tipo: str, datos: dict) -> dict | None:
        """Saca de datos los campos de la tabla de detalle según el tipo (modifica datos)."""
        if tipo == "alimentacion":
            return {"_modelo": ActividadAlimentacionModel, "id_dieta": datos.pop("id_dieta")}
        if tipo == "enriquecimiento":
            return {
                "_modelo": ActividadEnriquecimientoModel,
                "tipo_enriquecimiento": datos.pop("tipo_enriquecimiento"),
                "descripcion_estimulo": datos.pop("descripcion_estimulo"),
            }
        if tipo == "entrenamiento":
            return {
                "_modelo": ActividadEntrenamientoModel,
                "objetivo_entrenamiento": datos.pop("objetivo_entrenamiento"),
                "tipo_refuerzo": datos.pop("tipo_refuerzo"),
            }
        return None

    @staticmethod
    def _completar_datos_comunes(tipo: str, datos: dict, id_usuario: int) -> None:
        datos["tipo_actividad"] = tipo
        datos["id_usuario_programo"] = id_usuario
        datos["completada"] = False
        datos["id_usuario_completo"] = None
        datos["fecha_completada"] = None

    @staticmethod
    def _error_duplicado_por_indice(tipo: str) -> HTTPException:
        # Dos personas crearon la misma actividad a la vez: lo frena el índice único de la base
        return HTTPException(status_code=status.HTTP_409_CONFLICT, detail=reglas.mensaje_duplicado(tipo))

    @staticmethod
    def crear(
        db: Session,
        tipo: str,
        datos: dict,
        id_usuario: int,
        permitir_cruce: bool = False,
    ):
        ActividadService._validar_datos(tipo, datos)
        reglas.validar_fecha(datos["fecha_programada"], datos.get("hora_programada"))
        reglas.validar_duracion(tipo, datos)
        ActividadService._verificar_referencias(db, tipo, datos)
        relacionadas = reglas.actividades_relacionadas(
            db, datos, datos["fecha_programada"], datos["fecha_programada"]
        )
        reglas.verificar_duplicado(db, tipo, datos, relacionadas=relacionadas)
        if not permitir_cruce:
            cruces = reglas.buscar_cruces(db, datos, relacionadas=relacionadas)
            if cruces:
                raise reglas.error_cruce(cruces)
        detalle = ActividadService._separar_detalle(tipo, datos)
        ActividadService._completar_datos_comunes(tipo, datos, id_usuario)
        try:
            return ActividadRepository.crear(db, datos, detalle)
        except IntegrityError as error:
            raise ActividadService._error_duplicado_por_indice(tipo) from error

    @staticmethod
    def crear_repetida(
        db: Session,
        tipo: str,
        datos: dict,
        repeticion: dict,
        id_usuario: int,
        permitir_cruce: bool = False,
    ) -> list:
        """Crea la misma actividad en varias fechas (todos los días o ciertos días) en un solo guardado."""
        fechas = reglas.fechas_de_repeticion(
            datos["fecha_programada"],
            repeticion.get("dias_semana"),
            repeticion.get("fecha_fin"),
            repeticion.get("meses"),
        )
        ActividadService._validar_datos(tipo, datos)
        reglas.validar_duracion(tipo, datos)
        ActividadService._verificar_referencias(db, tipo, datos)
        # Una sola consulta para revisar duplicados y cruces de todas las fechas
        relacionadas = reglas.actividades_relacionadas(db, datos, fechas[0], fechas[-1])
        filas, duplicadas, cruces = [], [], []
        for fecha in fechas:
            datos_fecha = {**datos, "fecha_programada": fecha}
            reglas.validar_fecha(fecha, datos_fecha.get("hora_programada"))
            if any(reglas.es_duplicado(o, tipo, datos_fecha) for o in relacionadas):
                duplicadas.append(fecha)
                continue
            if not permitir_cruce:
                cruces.extend(reglas.buscar_cruces(db, datos_fecha, relacionadas=relacionadas))
            filas.append(datos_fecha)
        if duplicadas:
            ejemplos = ", ".join(f.strftime("%d/%m") for f in duplicadas[:5])
            mas = f" y {len(duplicadas) - 5} más" if len(duplicadas) > 5 else ""
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"Ya existen actividades iguales el {ejemplos}{mas}",
            )
        if cruces:
            raise reglas.error_cruce(cruces)
        preparadas = []
        for datos_fecha in filas:
            detalle = ActividadService._separar_detalle(tipo, datos_fecha)
            ActividadService._completar_datos_comunes(tipo, datos_fecha, id_usuario)
            preparadas.append((datos_fecha, detalle))
        try:
            return ActividadRepository.crear_varias(db, preparadas)
        except IntegrityError as error:
            raise ActividadService._error_duplicado_por_indice(tipo) from error

    @staticmethod
    def crear_desde_esquema(
        db: Session,
        datos: ActividadBaseCreate,
        id_usuario: int,
        permitir_cruce: bool = False,
    ):
        return ActividadService.crear(
            db,
            datos.tipo_actividad,
            datos.model_dump(exclude={"tipo_actividad"}, exclude_none=True),
            id_usuario,
            permitir_cruce,
        )

    @staticmethod
    def _editable(actividad) -> None:
        if actividad.tipo_actividad == "tratamiento":
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Las dosis de un tratamiento se cambian desde el tratamiento",
            )
        if actividad.completada:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="La actividad ya está completada; márcala como pendiente para cambiarla",
            )

    @staticmethod
    def actualizar(db: Session, id_actividad: int, cambios: dict, permitir_cruce: bool = False):
        actividad = ActividadService.actividad_o_404(db, id_actividad)
        ActividadService._editable(actividad)
        tipo = actividad.tipo_actividad
        actual = actividad_a_dict(actividad)
        campos = (
            "id_animal", "id_recinto", "fecha_programada", "hora_programada", "duracion_horas",
            "duracion_minutos", "observaciones", "id_dieta", "tipo_enriquecimiento",
            "descripcion_estimulo", "objetivo_entrenamiento", "tipo_refuerzo",
        )
        datos = {campo: actual[campo] for campo in campos}
        datos.update(cambios)
        ActividadService._validar_datos(tipo, datos)
        if (
            datos["fecha_programada"] != actividad.fecha_programada
            or datos["hora_programada"] != actividad.hora_programada
        ):
            reglas.validar_fecha(datos["fecha_programada"], datos["hora_programada"])
        reglas.validar_duracion(tipo, datos)
        relacionadas = reglas.actividades_relacionadas(
            db, datos, datos["fecha_programada"], datos["fecha_programada"]
        )
        reglas.verificar_duplicado(db, tipo, datos, excluir_id=id_actividad, relacionadas=relacionadas)
        if not permitir_cruce:
            cruces = reglas.buscar_cruces(db, datos, excluir_id=id_actividad, relacionadas=relacionadas)
            if cruces:
                raise reglas.error_cruce(cruces)
        detalle = ActividadService._separar_detalle(tipo, datos)
        if detalle is not None:
            detalle.pop("_modelo")
        en_actividad = {
            campo: datos[campo]
            for campo in (
                "fecha_programada", "hora_programada", "duracion_horas", "duracion_minutos", "observaciones",
            )
        }
        try:
            return ActividadRepository.actualizar(db, actividad, en_actividad, detalle or {})
        except IntegrityError as error:
            raise ActividadService._error_duplicado_por_indice(tipo) from error

    @staticmethod
    def eliminar(db: Session, id_actividad: int) -> None:
        actividad = ActividadService.actividad_o_404(db, id_actividad)
        ActividadService._editable(actividad)
        ActividadRepository.eliminar(db, actividad)

    @staticmethod
    def actividad_o_404(db: Session, id_actividad: int):
        actividad = ActividadRepository.obtener_por_id(db, id_actividad)
        if actividad is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Actividad no encontrada",
            )
        return actividad

    @staticmethod
    def listar(
        db: Session,
        id_animal: int | None = None,
        id_recinto: int | None = None,
        tipo_actividad: str | None = None,
        completada: bool | None = None,
        fecha_desde: date | None = None,
        fecha_hasta: date | None = None,
    ):
        if fecha_desde is not None and fecha_hasta is not None and fecha_desde > fecha_hasta:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="fecha_desde no puede ser posterior a fecha_hasta",
            )
        if tipo_actividad not in {
            None,
            "alimentacion",
            "enriquecimiento",
            "entrenamiento",
            "limpieza",
            "tratamiento",
        }:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="Tipo de actividad no válido",
            )
        return ActividadRepository.listar(
            db,
            id_animal,
            id_recinto,
            tipo_actividad,
            completada,
            fecha_desde,
            fecha_hasta,
        )

    @staticmethod
    def completar(
        db: Session,
        id_actividad: int,
        id_usuario: int,
        observaciones: str | None,
        actualizar_observaciones: bool = True,
        fecha_completada: datetime | None = None,
    ):
        actividad = ActividadService.actividad_o_404(db, id_actividad)
        if actividad.completada:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="La actividad ya está completada",
            )
        if actividad.fecha_programada > reglas.ahora().date():
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Solo se pueden completar actividades de hoy o de días anteriores",
            )
        # Offline: la hora real la reporta el dispositivo; en línea, la del servidor.
        momento = (
            reglas.validar_hora_dispositivo(fecha_completada, actividad.fecha_programada)
            if fecha_completada is not None
            else ahora_local()
        )
        actividad = ActividadRepository.completar(
            db,
            actividad,
            id_usuario,
            observaciones,
            actualizar_observaciones,
            momento,
        )
        bienestar.actividad_completada(actividad)
        return actividad

    @staticmethod
    def reabrir(db: Session, id_actividad: int):
        actividad = ActividadService.actividad_o_404(db, id_actividad)
        if not actividad.completada:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="La actividad no está completada",
            )
        actividad = ActividadRepository.reabrir(db, actividad)
        bienestar.actividad_reabierta(actividad)
        return actividad

    @staticmethod
    def generar_tomas(
        db: Session,
        id_dieta: int,
        id_usuario: int,
        fecha_hasta: date | None = None,
    ) -> list:
        dieta = DietaRepository.obtener_por_id(db, id_dieta)
        if dieta is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Dieta no encontrada",
            )

        hoy = hoy_local()
        fecha_inicio = dieta.fecha_inicio
        if fecha_hasta is None or fecha_hasta >= hoy:
            fecha_inicio = max(fecha_inicio, hoy)
        horizonte_fin = fecha_inicio + timedelta(days=HORIZONTE_TOMAS_DIAS - 1)
        fecha_limite = min(fecha_hasta or horizonte_fin, horizonte_fin)
        if dieta.fecha_fin is not None:
            fecha_limite = min(fecha_limite, dieta.fecha_fin)
        if fecha_limite < fecha_inicio:
            return []

        horarios = ActividadService._horarios_tomas(
            dieta.fecha_inicio,
            fecha_inicio,
            fecha_limite,
            dieta.frecuencia_valor,
            dieta.frecuencia_unidad,
        )
        # Se hace en lote: con la base remota cada ida y vuelta cuesta ~200 ms, así que crear las
        # tomas una por una (unas 5 consultas cada una) superaba el tiempo de espera del gateway.
        def tomas_existentes():
            return {
                (toma.fecha_programada, toma.hora_programada): toma
                for toma in ActividadRepository.listar_tomas_rango(
                    db, dieta.id_dieta, fecha_inicio, fecha_limite
                )
            }

        existentes = tomas_existentes()
        faltantes = [horario for horario in horarios if horario not in existentes]
        if faltantes:
            # Las mismas validaciones que una alimentación individual, una sola vez para toda la dieta
            ActividadService._verificar_referencias(
                db,
                "alimentacion",
                {"id_animal": dieta.id_animal, "id_dieta": dieta.id_dieta},
            )
            ActividadRepository.crear_tomas(
                db, dieta.id_dieta, dieta.id_animal, faltantes, id_usuario
            )
            # Se vuelven a leer en una sola consulta (ya con su id y su detalle)
            existentes = tomas_existentes()
        return [existentes[horario] for horario in horarios]

    @staticmethod
    def renovar_horizonte(db: Session, id_usuario: int) -> list:
        dietas = DietaRepository.listar_vigentes(db)
        return [
            toma
            for dieta in dietas
            for toma in ActividadService.generar_tomas(
                db,
                dieta.id_dieta,
                id_usuario,
                hoy_local() + timedelta(days=HORIZONTE_TOMAS_DIAS - 1),
            )
        ]

    @staticmethod
    def _tratamiento_para_generar(db: Session, id_tratamiento: int):
        """Datos del tratamiento y su animal; falla si no existe o no tiene frecuencia y hora."""
        tabla_tratamiento = Base.metadata.tables["gestion_animal.tratamiento"]
        tabla_diagnostico = Base.metadata.tables["gestion_animal.diagnostico"]
        consulta = (
            select(
                tabla_tratamiento.c.id_tratamiento,
                tabla_tratamiento.c.fecha_inicio,
                tabla_tratamiento.c.fecha_fin,
                tabla_tratamiento.c.frecuencia_valor,
                tabla_tratamiento.c.frecuencia_unidad,
                tabla_tratamiento.c.hora_inicio,
                tabla_tratamiento.c.estado,
                tabla_diagnostico.c.id_animal,
            )
            .select_from(
                tabla_tratamiento.join(
                    tabla_diagnostico,
                    tabla_diagnostico.c.id_diagnostico
                    == tabla_tratamiento.c.id_diagnostico,
                )
            )
            .where(tabla_tratamiento.c.id_tratamiento == id_tratamiento)
        )
        tratamiento = db.execute(consulta).mappings().first()
        if tratamiento is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Tratamiento no encontrado",
            )
        if (
            tratamiento["frecuencia_valor"] is None
            or tratamiento["frecuencia_unidad"] is None
            or tratamiento["hora_inicio"] is None
        ):
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="El tratamiento requiere frecuencia y hora de inicio para generar actividades",
            )
        return tratamiento

    @staticmethod
    def _conservar_dosis(
        db: Session,
        id_tratamiento: int,
        horarios_esperados: set,
        ahora: datetime,
    ) -> dict:
        """Quita las dosis futuras pendientes que ya no corresponden y devuelve las que se conservan."""
        conservadas = {}
        for actividad in ActividadRepository.obtener_actividades_tratamiento(db, id_tratamiento):
            detalle = actividad.tratamiento
            programacion = (detalle.fecha_programada, detalle.hora_programada)
            instante = datetime.combine(*programacion)
            sobrante = (
                not actividad.completada
                and instante > ahora
                and programacion not in horarios_esperados
            )
            if sobrante:
                ActividadRepository.eliminar_actividad_tratamiento(db, actividad)
            else:
                conservadas[programacion] = actividad
        return conservadas

    @staticmethod
    def _crear_dosis(db: Session, tratamiento, id_usuario: int, fecha: date, hora: time):
        """Crea la dosis; si otra petición la creó a la vez, devuelve la que ya existe."""
        id_tratamiento = tratamiento["id_tratamiento"]
        try:
            return ActividadRepository.crear(
                db,
                {
                    "tipo_actividad": "tratamiento",
                    "id_animal": tratamiento["id_animal"],
                    "fecha_programada": fecha,
                    "hora_programada": hora,
                    "duracion_horas": 0,
                    "duracion_minutos": 0,
                    "id_usuario_programo": id_usuario,
                    "completada": False,
                    "observaciones": "Dosis programada de tratamiento",
                    "id_usuario_completo": None,
                    "fecha_completada": None,
                },
                {
                    "_modelo": ActividadTratamientoModel,
                    "id_tratamiento": id_tratamiento,
                    "fecha_programada": fecha,
                    "hora_programada": hora,
                },
            )
        except IntegrityError:
            actividad = ActividadRepository.obtener_actividad_tratamiento(
                db, id_tratamiento, fecha, hora
            )
            if actividad is None:
                raise
            return actividad

    @staticmethod
    def generar_tratamiento(db: Session, id_tratamiento: int, id_usuario: int) -> list:
        tratamiento = ActividadService._tratamiento_para_generar(db, id_tratamiento)

        ahora = ahora_local()
        horarios = (
            ActividadService._horarios_tratamiento(
                tratamiento["fecha_inicio"],
                tratamiento["fecha_fin"],
                tratamiento["hora_inicio"],
                tratamiento["frecuencia_valor"],
                tratamiento["frecuencia_unidad"],
                ahora,
            )
            if tratamiento["estado"] == "en_curso"
            else []
        )
        # Las dosis que se conservan se buscan en memoria, sin una consulta por horario
        conservadas = ActividadService._conservar_dosis(db, id_tratamiento, set(horarios), ahora)

        resultado = []
        for fecha, hora in horarios:
            actividad = conservadas.get((fecha, hora))
            if actividad is None:
                actividad = ActividadService._crear_dosis(db, tratamiento, id_usuario, fecha, hora)
            resultado.append(actividad)
        return resultado

    @staticmethod
    def renovar_horizonte_tratamientos(db: Session, id_usuario: int) -> list:
        tabla_tratamiento = Base.metadata.tables["gestion_animal.tratamiento"]
        ids = db.execute(
            select(tabla_tratamiento.c.id_tratamiento).where(
                tabla_tratamiento.c.estado == "en_curso",
                tabla_tratamiento.c.frecuencia_valor.is_not(None),
                tabla_tratamiento.c.frecuencia_unidad.is_not(None),
                tabla_tratamiento.c.hora_inicio.is_not(None),
            )
        ).scalars().all()
        return [
            actividad
            for id_tratamiento in ids
            for actividad in ActividadService.generar_tratamiento(
                db, id_tratamiento, id_usuario
            )
        ]

    @staticmethod
    def _horarios_tratamiento(
        fecha_inicio: date,
        fecha_fin: date | None,
        hora_inicio: time,
        frecuencia_valor: int,
        frecuencia_unidad: str,
        ahora: datetime,
    ) -> list[tuple[date, time]]:
        hoy = ahora.date()
        fecha_limite = hoy + timedelta(days=HORIZONTE_TRATAMIENTOS_DIAS - 1)
        if fecha_fin is not None:
            fecha_limite = min(fecha_limite, fecha_fin)
        if fecha_limite < max(fecha_inicio, hoy):
            return []

        primer_instante = datetime.combine(fecha_inicio, hora_inicio)
        inicio_horizonte = max(ahora, datetime.combine(hoy, time.min))
        fin_horizonte = datetime.combine(fecha_limite, time.max)
        paso_segundos = frecuencia_valor * (
            60 * 60 if frecuencia_unidad == "horas" else 24 * 60 * 60
        )
        if primer_instante < inicio_horizonte:
            segundos_hasta_inicio = (inicio_horizonte - primer_instante).total_seconds()
            saltos = ceil(segundos_hasta_inicio / paso_segundos)
            desplazamiento = saltos * paso_segundos
            if desplazamiento > (fin_horizonte - primer_instante).total_seconds():
                return []
            primer_instante += timedelta(seconds=desplazamiento)
        if primer_instante > fin_horizonte:
            return []

        horarios = []
        instante = primer_instante
        while instante <= fin_horizonte:
            if instante >= inicio_horizonte:
                horarios.append((instante.date(), instante.time()))
            if paso_segundos > (fin_horizonte - instante).total_seconds():
                break
            instante += timedelta(seconds=paso_segundos)
        return horarios

    @staticmethod
    def _horarios_tomas(
        inicio: date,
        fecha_generacion: date,
        limite: date,
        frecuencia_valor: int,
        frecuencia_unidad: str,
    ) -> list[tuple[date, time]]:
        if frecuencia_unidad in {"dias", "semanas"}:
            paso_dias = frecuencia_valor * (7 if frecuencia_unidad == "semanas" else 1)
            dias_transcurridos = (fecha_generacion - inicio).days
            saltos = (dias_transcurridos + paso_dias - 1) // paso_dias
            desplazamiento = saltos * paso_dias
            if desplazamiento > (limite - inicio).days:
                return []
            fecha = inicio + timedelta(days=desplazamiento)
            horarios = []
            while fecha <= limite:
                horarios.append((fecha, time(8, 0)))
                if paso_dias > (limite - fecha).days:
                    break
                fecha += timedelta(days=paso_dias)
            return horarios

        primer_instante = datetime.combine(inicio, time(8, 0))
        desde = datetime.combine(fecha_generacion, time.min)
        hasta = datetime.combine(limite, time(23, 59, 59))
        paso_segundos = frecuencia_valor * 60 * 60
        segundos_transcurridos = max(0, (desde - primer_instante).total_seconds())
        saltos = int((segundos_transcurridos + paso_segundos - 1) // paso_segundos)
        desplazamiento = saltos * paso_segundos
        if desplazamiento > (hasta - primer_instante).total_seconds():
            return []
        actual = primer_instante + timedelta(seconds=desplazamiento)
        horarios = []
        while actual <= hasta:
            horarios.append((actual.date(), actual.time()))
            if paso_segundos > (hasta - actual).total_seconds():
                break
            actual += timedelta(seconds=paso_segundos)
        return horarios

    @staticmethod
    def calendario(actividades: list) -> list[dict]:
        eventos = []
        for actividad in actividades:
            todo_el_dia = actividad.hora_programada is None
            if todo_el_dia:
                inicio = actividad.fecha_programada.isoformat()
                fin = inicio
            else:
                comienzo = datetime.combine(actividad.fecha_programada, actividad.hora_programada)
                fin_datetime = comienzo + timedelta(
                    hours=actividad.duracion_horas,
                    minutes=actividad.duracion_minutos,
                )
                inicio = comienzo.isoformat()
                fin = fin_datetime.isoformat()
            eventos.append(
                {
                    "id_actividad": actividad.id_actividad,
                    "inicio": inicio,
                    "fin": fin,
                    "tipo": actividad.tipo_actividad,
                    "completada": actividad.completada,
                    "todo_el_dia": todo_el_dia,
                }
            )
        return eventos
