from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from fastapi import HTTPException, status
from src.eventos import notificaciones
from src.logica_negocio.codigo_animal import siguiente_codigo
from src.modelos.fechas import hoy_local
from src.logica_negocio.utilidades import datos_a_actualizar
from src.repositorios.animal_repo import AnimalRepository
from src.repositorios.recinto_repo import RecintoRepository
from src.repositorios.taxonomia_repo import TaxonomiaRepository

CAMPOS_OBLIGATORIOS = {"id_taxonomia", "id_recinto", "estado_actual", "fecha_ingreso"}
ESTADO_FALLECIDO = "fallecido"
# Si dos personas registran a la vez, el segundo reintenta con el siguiente número disponible
INTENTOS_CODIGO = 3

def _validar_recinto(db: Session, id_recinto: int):
    if not RecintoRepository.obtener_por_id(db, id_recinto):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="El recinto indicado no existe"
        )

class AnimalService:
    @staticmethod
    def animal_o_404(db: Session, id_animal: int):
        animal = AnimalRepository.obtener_por_id(db, id_animal)
        if not animal:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Animal no encontrado")
        return animal

    @staticmethod
    def listar_animales(
        db: Session, buscar=None, id_taxonomia=None, estado=None, id_recinto=None, clase=None
    ):
        return AnimalRepository.obtener_todos(db, buscar, id_taxonomia, estado, id_recinto, clase)

    @staticmethod
    def crear_animal(db: Session, animal_in):
        taxonomia = TaxonomiaRepository.obtener_por_id(db, animal_in.id_taxonomia)
        if not taxonomia:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="La especie indicada no existe en el catálogo"
            )
        _validar_recinto(db, animal_in.id_recinto)

        prefijo = f"YC-{hoy_local().year}"
        # exclude_none: los campos no enviados toman su valor por defecto (ej. fecha de hoy)
        datos = animal_in.model_dump(exclude_none=True)
        for _ in range(INTENTOS_CODIGO):
            codigos = AnimalRepository.obtener_codigos_con_prefijo(db, prefijo)
            datos["codigo_animal"] = siguiente_codigo(prefijo, codigos)
            try:
                animal = AnimalRepository.crear_animal(db, datos)
            except IntegrityError:
                # Otro registro tomó ese código justo antes: se recalcula
                db.rollback()
                continue
            notificaciones.animal_ingresado(animal)
            return animal
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="No se pudo generar un código único para el animal; intenta de nuevo"
        )

    @staticmethod
    def actualizar_animal(db: Session, id_animal: int, animal_in):
        animal = AnimalService.animal_o_404(db, id_animal)
        estado_anterior = animal.estado_actual
        datos = datos_a_actualizar(animal_in, CAMPOS_OBLIGATORIOS)
        if "id_taxonomia" in datos and not TaxonomiaRepository.obtener_por_id(db, datos["id_taxonomia"]):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="La especie indicada no existe en el catálogo"
            )
        if "id_recinto" in datos:
            _validar_recinto(db, datos["id_recinto"])
        animal = AnimalRepository.actualizar_animal(db, animal, datos)
        # Solo al pasar a fallecido: guardar la ficha otra vez no vuelve a notificar
        if estado_anterior != ESTADO_FALLECIDO and animal.estado_actual == ESTADO_FALLECIDO:
            notificaciones.animal_fallecido(animal)
        return animal
