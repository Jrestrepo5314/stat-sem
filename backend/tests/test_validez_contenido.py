"""Validez de contenido: cada cifra se contrasta con un valor publicado o con la fórmula escrita a mano.
- Valores críticos exactos del CVR: Ayre y Scally (2014), tabla 2 (α = 0.05 unilateral).
- Kappa modificada: Polit, Beck y Owen (2007), tabla 2 (pc y k* para N jueces y A de acuerdo).
- V de Aiken e intervalo de Penfield y Giacobbi (2004): fórmula a mano.
"""
import math

import numpy as np
import pandas as pd
import pytest

from app.analisis.validez_contenido import critico_exacto, leer_favorables, v_aiken_ic


def _tabla(salida, titulo):
    return next(b for b in salida["bloques"] if b.get("titulo", "").startswith(titulo))


def _filas(tabla):
    return [dict(zip(tabla["columnas"], f)) for f in tabla["filas"]]


def _subir(cliente, df, nombre):
    r = cliente.post("/api/datasets", files={"archivo": (nombre, df.to_csv(index=False).encode("utf-8"), "text/csv")})
    assert r.status_code == 200, r.text
    return r.json()["id"]


def _analizar(cliente, id, **parametros):
    r = cliente.post(f"/api/datasets/{id}/analisis/validez_contenido", json=parametros)
    assert r.status_code == 200, r.text
    return r.json()


@pytest.mark.parametrize("n, cvr", [(5, 1.0), (6, 1.0), (7, 1.0), (8, 0.75), (9, 0.778), (10, 0.8), (12, 0.667), (15, 0.6), (20, 0.5), (40, 0.3)])
def test_critico_exacto_ayre_scally(n, cvr):
    _, c = critico_exacto(n, 0.05)
    assert c == pytest.approx(cvr, abs=0.001)


def test_sin_critico_con_cuatro_jueces():
    assert critico_exacto(4, 0.05) == (None, None)


def test_favorables():
    assert leer_favorables("", 1, 3)[0] == {3}
    assert leer_favorables("", 1, 4)[0] == {3, 4}
    assert leer_favorables("4-5", 1, 5)[0] == {4, 5}
    assert leer_favorables("3, 4", 1, 4)[0] == {3, 4}
    with pytest.raises(ValueError):
        leer_favorables("alto", 1, 4)


def test_aiken_intervalo_a_mano():
    v, n, k, z = 0.8, 7, 4, 1.959964
    li, ls = v_aiken_ic(v, n, k, z)
    nk = n * k
    raiz = math.sqrt(4 * nk * v * (1 - v) + z ** 2)
    assert li == pytest.approx((2 * nk * v + z ** 2 - z * raiz) / (2 * (nk + z ** 2)))
    assert ls == pytest.approx((2 * nk * v + z ** 2 + z * raiz) / (2 * (nk + z ** 2)))
    assert li < v < ls


def test_jueces_en_filas_polit_beck_owen(cliente):
    # 9 jueces, escala de relevancia 1-4. Ítems con 9, 8, 7 y 5 jueces favorables (3 o 4).
    favs = {"it1": 9, "it2": 8, "it3": 7, "it4": 5}
    df = pd.DataFrame({k: [4] * f + [2] * (9 - f) for k, f in favs.items()})
    s = _analizar(cliente, _subir(cliente, df, "jueces.csv"), variables=list(favs), escala_min=1, escala_max=4)
    pb = {f["Ítem"]: f for f in _filas(_tabla(s, "Polit y Beck: índice"))}
    # Polit, Beck y Owen (2007), tabla 2: N = 9 → A = 9: pc .002, k* 1.00; A = 8: pc .018, k* .89; A = 7: pc .070, k* .76; A = 5: pc .246, k* .41
    for it, (pc, k) in {"it1": (0.002, 1.00), "it2": (0.018, 0.89), "it3": (0.070, 0.76), "it4": (0.246, 0.41)}.items():
        assert pb[it]["Acuerdo por azar (pc)"] == pytest.approx(pc, abs=0.001)
        assert pb[it]["Kappa modificada (k*)"] == pytest.approx(k, abs=0.01)
    assert pb["it2"]["Decisión"] == "Adecuado" and pb["it4"]["Decisión"] == "Revisar"
    lw = {f["Ítem"]: f for f in _filas(_tabla(s, "Lawshe: razón"))}
    # CVR = (ne − N/2)/(N/2); crítico exacto con 9 jueces = 0.778 (ne = 8)
    assert lw["it2"]["CVR"] == pytest.approx((8 - 4.5) / 4.5, abs=0.001)
    assert lw["it2"]["CVR crítico exacto"] == pytest.approx(0.778, abs=0.001)
    assert lw["it2"]["Decisión (Lawshe)"] == "Se conserva" and lw["it3"]["Decisión (Lawshe)"] == "Revisar o eliminar"
    assert lw["it2"]["Crítico de la tabla de Lawshe (1975)"] == 0.75
    assert lw["it3"]["CVR' (Tristán-López)"] == pytest.approx(7 / 9, abs=0.001)
    cvi = _filas(_tabla(s, "Lawshe y Tristán-López: índice"))
    assert cvi[0]["Valor"] == pytest.approx(np.mean([1.0, 7 / 9]), abs=0.001)          # it1 e it2 se conservan
    scvi = {f["Índice"]: f["Valor"] for f in _filas(_tabla(s, "Polit y Beck: validez de contenido de la escala"))}
    assert scvi["S-CVI/Ave (media de los I-CVI)"] == pytest.approx(np.mean([1, 8 / 9, 7 / 9, 5 / 9]), abs=0.001)
    assert scvi["S-CVI/UA (proporción de ítems con acuerdo total)"] == pytest.approx(0.25)
    ak = {f["Ítem"]: f for f in _filas(_tabla(s, "V de Aiken"))}
    media = (4 * 8 + 2) / 9
    assert ak["it2"]["V de Aiken"] == pytest.approx((media - 1) / 3, abs=0.001)


def test_items_en_filas_y_nombres(cliente):
    # planilla de Excel: un ítem por fila, un juez por columna, escala de Lawshe 1-3 (3 = esencial)
    df = pd.DataFrame({"item": ["Pregunta A", "Pregunta B"], "j1": [3, 3], "j2": [3, 2], "j3": [3, 3], "j4": [3, 1], "j5": [3, 3], "j6": [3, 3]})
    s = _analizar(cliente, _subir(cliente, df, "planilla.csv"), variables=["j1", "j2", "j3", "j4", "j5", "j6"],
                  disposicion="items_filas", variable_item="item")
    lw = {f["Ítem"]: f for f in _filas(_tabla(s, "Lawshe: razón"))}
    assert set(lw) == {"Pregunta A", "Pregunta B"}
    assert lw["Pregunta A"]["CVR"] == 1.0 and lw["Pregunta A"]["Decisión (Lawshe)"] == "Se conserva"
    assert lw["Pregunta B"]["Favorables (ne)"] == 4 and lw["Pregunta B"]["Decisión (Lawshe)"] == "Revisar o eliminar"


def test_valores_fuera_de_escala_y_pocos_jueces(cliente):
    df = pd.DataFrame({"it1": [1, 2, 5], "it2": [3, 3, 3]})
    id = _subir(cliente, df, "malos.csv")
    s = _analizar(cliente, id, variables=["it1", "it2"], escala_min=1, escala_max=4)
    assert s["bloques"][0]["nivel"] == "error" and "fuera de la escala" in s["bloques"][0]["texto"]
    s = _analizar(cliente, id, variables=["it2"], escala_min=1, escala_max=3)
    assert any(b.get("nivel") == "aviso" and "ningún resultado alcanza" in b.get("texto", "") for b in s["bloques"])


def test_esta_en_la_edicion_libre():
    from app import edicion
    assert "validez_contenido" in edicion.LIBRES
