"""Transformaciones de la base: calcular variable, recodificar, ordenar y seleccionar casos."""
import io
import math

import numpy as np
import pandas as pd
import pytest


def _subir(cliente, df, nombre):
    r = cliente.post("/api/datasets", files={"archivo": (nombre, df.to_csv(index=False).encode("utf-8"), "text/csv")})
    assert r.status_code == 200, r.text
    return r.json()["id"]


def _datos(cliente, id) -> pd.DataFrame:
    r = cliente.get(f"/api/datasets/{id}/exportar", params={"formato": "csv"})
    assert r.status_code == 200, r.text
    return pd.read_csv(io.BytesIO(r.content), sep=None, engine="python")


def _tr(cliente, id, accion, **parametros):
    return cliente.post(f"/api/datasets/{id}/transformar/{accion}", json=parametros)


@pytest.fixture()
def base(cliente):
    df = pd.DataFrame({"a": [1, 2, 3, 4, 5, 6], "b": [10, 20, 30, 40, 50, 60], "c": [2.0, None, 4.0, 4.0, 0.0, 8.0],
                       "grupo": [1, 1, 2, 2, 3, 3], "nombre": ["u", "v", "w", "x", "y", "z"]})
    return _subir(cliente, df, "tr.csv"), df


def test_calcular_variable_con_formulas_y_perdidos(cliente, base):
    id, df = base
    r = _tr(cliente, id, "calcular_variable", nombre="razon", formula="b / a + ln(a) ^ 2")
    assert r.status_code == 200, r.text
    assert r.json()["dataset_id"] == id and "Se creó la variable razon" in r.json()["salida"]["bloques"][0]["texto"]
    d = _datos(cliente, id)
    assert np.allclose(d["razon"], df.b / df.a + np.log(df.a) ** 2)
    # media() promedia lo que haya; la suma con un dato perdido queda perdida; dividir por cero no produce infinito
    assert _tr(cliente, id, "calcular_variable", nombre="prom", formula="media(a, c)").status_code == 200
    assert _tr(cliente, id, "calcular_variable", nombre="tot", formula="a + c").status_code == 200
    assert _tr(cliente, id, "calcular_variable", nombre="div", formula="a / c").status_code == 200
    assert _tr(cliente, id, "calcular_variable", nombre="alto", formula="si(b >= 40, 1, 0)").status_code == 200
    assert _tr(cliente, id, "calcular_variable", nombre="ambos", formula="y(a > 2, grupo == 2)").status_code == 200
    d = _datos(cliente, id)
    assert d["prom"].tolist()[:3] == [1.5, 2.0, 3.5] and math.isnan(d["tot"][1]) and d["tot"][0] == 3
    assert math.isnan(d["div"][4]) and d["div"][0] == 0.5                    # 5 / 0 queda sin dato
    assert d["alto"].tolist() == [0, 0, 0, 1, 1, 1] and d["ambos"].tolist() == [0, 0, 1, 1, 0, 0]
    det = cliente.get(f"/api/datasets/{id}").json()
    var = next(v for v in det["variables"] if v["nombre"] == "alto")
    assert var["decimales"] == 0 and "Calculada" in var["etiqueta"]
    # volver a calcular con el mismo nombre la reemplaza, no la duplica
    r = _tr(cliente, id, "calcular_variable", nombre="alto", formula="a * 2", etiqueta_variable="El doble")
    assert "Se reemplazó" in r.json()["salida"]["bloques"][0]["texto"]
    det = cliente.get(f"/api/datasets/{id}").json()
    assert [v["nombre"] for v in det["variables"]].count("alto") == 1 and next(v for v in det["variables"] if v["nombre"] == "alto")["etiqueta"] == "El doble"


@pytest.mark.parametrize("nombre, formula, pista", [
    ("x", "a + noexiste", "no existe la variable"),
    ("x", "nombre * 2", "variable de texto"),
    ("mi variable", "a + 1", "no sirve como nombre"),
    ("x", "__import__('os').getcwd()", "no se admite"),
    ("x", "a.real", "no se admite"),
    ("x", "3 + 4", "no usa ninguna variable"),
    ("x", "a +", "no se entiende"),
    ("x", "desconocida(a)", "no conozco la función"),
])
def test_calcular_rechaza_lo_que_no_es_una_formula(cliente, base, nombre, formula, pista):
    id, _ = base
    r = _tr(cliente, id, "calcular_variable", nombre=nombre, formula=formula)
    assert r.status_code == 400 and pista in r.json()["detail"], r.text
    assert list(_datos(cliente, id).columns) == ["a", "b", "c", "grupo", "nombre"]          # la base no cambió


def test_recodificar_con_rangos_listas_otros_y_etiquetas(cliente, base):
    id, df = base
    r = _tr(cliente, id, "recodificar", variable="b", reglas="min a 20 = 1 Bajo\n30, 40 = 2 Medio\notros = 3 Alto", nombre_nuevo="nivel")
    assert r.status_code == 200, r.text
    reglas = r.json()["salida"]["bloques"][1]["filas"]
    assert [f[3] for f in reglas] == [2, 2, 2]
    d = _datos(cliente, id)
    assert d["nivel"].tolist() == [1, 1, 2, 2, 3, 3] and d["b"].tolist() == df.b.tolist()       # la original no cambia
    var = next(v for v in cliente.get(f"/api/datasets/{id}").json()["variables"] if v["nombre"] == "nivel")
    assert var["etiquetas_valores"] == {"1": "Bajo", "2": "Medio", "3": "Alto"}
    # sin «otros», lo que no cubre ninguna regla queda sin dato y se avisa; el nombre por defecto es variable_r
    r = _tr(cliente, id, "recodificar", variable="a", reglas="1 a 2 = 10\n5 = 50")
    assert any(b.get("nivel") == "aviso" and "3 casos" in b["texto"] for b in r.json()["salida"]["bloques"])
    d = _datos(cliente, id)
    assert d["a_r"].iloc[[0, 1, 4]].tolist() == [10, 10, 50] and d["a_r"].isna().sum() == 3
    # la primera regla que acierta manda
    _tr(cliente, id, "recodificar", variable="a", reglas="1 a 4 = 1\n3 a 6 = 2", nombre_nuevo="orden")
    assert _datos(cliente, id)["orden"].tolist() == [1, 1, 1, 1, 2, 2]
    mal = _tr(cliente, id, "recodificar", variable="a", reglas="1 a 3 = uno")
    assert mal.status_code == 400 and "línea 1" in mal.json()["detail"]
    assert _tr(cliente, id, "recodificar", variable="nombre", reglas="1 = 2").status_code == 400


def test_ordenar_y_seleccionar_casos(cliente, base):
    id, df = base
    assert _tr(cliente, id, "ordenar_casos", variables=["grupo", "a"], descendente=True).status_code == 200
    assert _datos(cliente, id)["a"].tolist() == [6, 5, 4, 3, 2, 1]
    assert _tr(cliente, id, "ordenar_casos", variables=["c"]).status_code == 200
    c = _datos(cliente, id)["c"].tolist()
    assert c[:5] == [0, 2, 4, 4, 8] and math.isnan(c[5])                        # los casos sin dato van al final

    r = _tr(cliente, id, "seleccionar_casos", condicion="o(grupo == 3, a < 2)")
    assert r.status_code == 200, r.text
    nuevo = r.json()["dataset_id"]
    assert nuevo != id and "3 de 6 casos" in r.json()["salida"]["bloques"][0]["texto"]
    assert sorted(_datos(cliente, nuevo)["a"].tolist()) == [1, 5, 6]
    assert len(_datos(cliente, id)) == 6                                         # la original sigue completa
    nombres = {d["id"]: d["nombre"] for d in cliente.get("/api/datasets").json()}
    assert nombres[nuevo].startswith("tr (filtrado)")
    # un caso al que le falta el dato de la condición no se selecciona
    r = _tr(cliente, id, "seleccionar_casos", condicion="c >= 0")
    assert len(_datos(cliente, r.json()["dataset_id"])) == 5
    vacio = _tr(cliente, id, "seleccionar_casos", condicion="a > 100")
    assert vacio.status_code == 400 and "ningún caso" in vacio.json()["detail"]
    assert _tr(cliente, id, "borrar_todo").status_code == 404
    assert _tr(cliente, id, "ordenar_casos", variables=["a"], otra=1).status_code == 400


def test_exportar_una_base_con_tildes_en_el_nombre(cliente):
    """Antes fallaba: la cabecera de descarga llevaba la ñ sin codificar."""
    id = _subir(cliente, pd.DataFrame({"a": [1, 2]}), "encuesta_año_selección.csv")
    for formato in ("csv", "sav"):
        r = cliente.get(f"/api/datasets/{id}/exportar", params={"formato": formato})
        assert r.status_code == 200
        cab = r.headers["content-disposition"]
        assert f'filename="encuesta_ano_seleccion.{formato}"' in cab and "filename*=UTF-8''encuesta_a%C3%B1o_selecci%C3%B3n" in cab
