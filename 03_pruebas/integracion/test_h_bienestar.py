"""h) Bienestar animal (HU-13): índice por animal, desglose, historial y ponderaciones.

En este entorno no hay RabbitMQ: el índice se calcula al consultarlo por primera vez.
"""
import pytest

from ayudas import datos_limpieza, exigir, hoy_ec

RUTA = "/api/bienestar/animales"
RUTA_PONDERACIONES = "/api/bienestar/ponderaciones"


@pytest.fixture
def animal_con_seguimiento(api_veterinaria, api_voluntario, programar, animal):
    """Un animal con un diagnóstico con signos vitales y la limpieza de hoy completada."""
    exigir(
        api_veterinaria.post(
            f"/api/animales/{animal['id_animal']}/diagnosticos",
            json={
                "diagnostico": "Control general",
                "signos_vitales": {"hidratacion": "normal", "mucosas": "rosadas", "condicion_corporal": 3, "actitud": "alerta"},
            },
        ),
        201,
    )
    limpieza = exigir(programar(datos_limpieza(animal["id_recinto"], hoy_ec())), 201)
    exigir(api_voluntario.post(f"/api/actividades/{limpieza['id_actividad']}/completar", json={}))
    return animal


def test_indice_con_desglose_por_dominio(api_voluntario, animal_con_seguimiento):
    detalle = exigir(api_voluntario.get(f"{RUTA}/{animal_con_seguimiento['id_animal']}"))

    assert detalle["estado"] in ("bueno", "aceptable", "en_riesgo", "critico")
    assert 0 <= detalle["indice"] <= 100
    assert [d["dominio"] for d in detalle["dominios"]] == ["nutricion", "ambiente", "salud", "comportamiento"]
    assert sum(d["peso"] for d in detalle["dominios"]) == 100
    ambiente = next(d for d in detalle["dominios"] if d["dominio"] == "ambiente")
    limpiezas = next(i for i in ambiente["indicadores"] if i["clave"] == "limpiezas")
    assert limpiezas["puntos"] == 100
    assert limpiezas["dato"] == "1 de 1 cumplidas"


def test_sin_diagnosticos_no_hay_indice(api_manejo, animal):
    detalle = exigir(api_manejo.get(f"{RUTA}/{animal['id_animal']}"))

    assert detalle["estado"] == "sin_datos"
    assert detalle["indice"] is None


def test_la_lista_y_el_historial_incluyen_al_animal(api_veterinaria, animal_con_seguimiento):
    id_animal = animal_con_seguimiento["id_animal"]

    lista = exigir(api_veterinaria.get(RUTA))
    historial = exigir(api_veterinaria.get(f"{RUTA}/{id_animal}/historial", params={"dias": 30}))

    assert id_animal in [fila["id_animal"] for fila in lista]
    assert len(historial) >= 1


def test_animal_inexistente_404(api_voluntario):
    assert api_voluntario.get(f"{RUTA}/999999").status_code == 404


@pytest.mark.parametrize("metodo", ["post", "put", "delete"])
def test_nadie_edita_ni_borra_los_calculos(api_admin, api_veterinaria, animal, metodo):
    """CA-05: el gateway rechaza cualquier escritura sobre los cálculos, también al administrador."""
    for api in (api_admin, api_veterinaria):
        respuesta = getattr(api, metodo)(f"{RUTA}/{animal['id_animal']}")
        assert respuesta.status_code == 403


def test_todos_ven_las_ponderaciones_pero_solo_el_administrador_las_cambia(api_veterinaria, api_manejo, api_voluntario):
    vigente = exigir(api_voluntario.get(RUTA_PONDERACIONES))[0]
    assert vigente["vigente"] is True

    nuevas = {"nutricion": 25, "ambiente": 25, "salud": 25, "comportamiento": 25}
    for api in (api_veterinaria, api_manejo, api_voluntario):
        assert api.post(RUTA_PONDERACIONES, json=nuevas).status_code == 403


def test_ponderaciones_que_no_suman_100_422(api_admin):
    respuesta = api_admin.post(RUTA_PONDERACIONES, json={"nutricion": 50, "ambiente": 50, "salud": 50, "comportamiento": 0})
    assert respuesta.status_code == 422


def test_el_administrador_cambia_las_ponderaciones_y_se_recalcula(api_admin, api_veterinaria, animal_con_seguimiento):
    vigente = exigir(api_admin.get(RUTA_PONDERACIONES))[0]
    # Distintas de las vigentes (si no, el servicio responde 409)
    nuevas = (
        {"nutricion": 30, "ambiente": 10, "salud": 40, "comportamiento": 20}
        if vigente["nutricion"] != 30
        else {"nutricion": 20, "ambiente": 20, "salud": 40, "comportamiento": 20}
    )

    creada = exigir(api_admin.post(RUTA_PONDERACIONES, json=nuevas), 201)

    assert creada["version"] == vigente["version"] + 1
    detalle = exigir(api_veterinaria.get(f"{RUTA}/{animal_con_seguimiento['id_animal']}"))
    assert {d["dominio"]: d["peso"] for d in detalle["dominios"]} == nuevas
    versiones = exigir(api_veterinaria.get(RUTA_PONDERACIONES))
    assert [v["version"] for v in versiones][:2] == [creada["version"], vigente["version"]]
