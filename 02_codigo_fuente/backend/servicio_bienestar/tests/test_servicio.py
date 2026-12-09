"""BienestarService: recálculos por evento, diario y al cambiar ponderaciones; confianza."""
import pytest
from sqlalchemy import func, select

from src.logica_negocio import bienestar_service
from src.logica_negocio.bienestar_service import ORIGEN_PROGRAMADO, BienestarService, confianza
from src.modelos import CalculoModel
from src.repositorios.datos_repo import DatosRepository
from tests.conftest import ID_ANIMAL, crear_actividad, crear_animal, crear_diagnostico, crear_observacion


def _cantidad(db):
    return db.scalar(select(func.count()).select_from(CalculoModel))


@pytest.mark.parametrize(
    ("con_datos", "total", "nivel"),
    [(11, 11, "alta"), (9, 11, "alta"), (8, 11, "media"), (6, 11, "media"), (5, 11, "baja"), (0, 0, "baja")],
)
def test_confianza(con_datos, total, nivel):
    assert confianza(con_datos, total) == nivel


def test_recalcular_un_animal_fuera_del_centro_no_guarda_nada(db):
    crear_animal(db, 103, estado="fallecido")
    db.commit()

    assert BienestarService.recalcular(db, 103, "evento:diagnostico.guardado") is None
    assert BienestarService.recalcular(db, 999, "evento:diagnostico.guardado") is None
    assert _cantidad(db) == 0


def test_recalculo_diario_solo_guarda_si_algo_cambio(db):
    crear_animal(db, 102)
    crear_diagnostico(db, dias_atras=3, actitud="alerta")
    db.commit()

    assert BienestarService.recalcular_en_centro(db, ORIGEN_PROGRAMADO, solo_si_cambia=True) == 2
    assert BienestarService.recalcular_en_centro(db, ORIGEN_PROGRAMADO, solo_si_cambia=True) == 0

    actividad = crear_actividad(db, "enriquecimiento")
    crear_observacion(db, actividad, "comportamiento", "medio")
    db.commit()

    assert BienestarService.recalcular_en_centro(db, ORIGEN_PROGRAMADO, solo_si_cambia=True) == 1
    origenes = db.scalars(select(CalculoModel.origen)).all()
    assert set(origenes) == {ORIGEN_PROGRAMADO}


def test_un_animal_con_error_no_frena_a_los_demas(db, monkeypatch):
    crear_animal(db, 102)
    db.commit()
    original = DatosRepository.datos_bienestar

    def fallar_con_yaku(sesion, fila_animal, ahora):
        if fila_animal.id_animal == ID_ANIMAL:
            raise ValueError("dato raro")
        return original(sesion, fila_animal, ahora)

    monkeypatch.setattr(bienestar_service.DatosRepository, "datos_bienestar", staticmethod(fallar_con_yaku))

    assert BienestarService.recalcular_en_centro(db, ORIGEN_PROGRAMADO, solo_si_cambia=False) == 1
    assert db.scalars(select(CalculoModel.id_animal)).all() == [102]


def test_el_detalle_guardado_permite_comprobar_el_calculo(db):
    crear_diagnostico(db, dias_atras=1, condicion_corporal=4)
    db.commit()

    calculo = BienestarService.recalcular(db, ID_ANIMAL, "evento:diagnostico.guardado")

    assert calculo.detalle["pesos"] == {"nutricion": 25, "ambiente": 15, "salud": 35, "comportamiento": 25}
    condicion = next(i for i in calculo.detalle["indicadores"] if i["clave"] == "condicion_corporal")
    assert condicion == {
        "dominio": "nutricion",
        "clave": "condicion_corporal",
        "nombre": "Condición corporal",
        "dato": "4 de 5",
        "puntos": 60,
    }
