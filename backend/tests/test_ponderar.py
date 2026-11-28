"""Gráfico de araña de Montecarlo y ponderación de casos."""
import math

import numpy as np
import pandas as pd
import pytest
from scipy import stats


def _tabla(salida, titulo):
    return next(b for b in salida["bloques"] if b.get("titulo", "").startswith(titulo))


def _filas(tabla):
    return [dict(zip(tabla["columnas"], f)) for f in tabla["filas"]]


def _subir(cliente, df, nombre):
    r = cliente.post("/api/datasets", files={"archivo": (nombre, df.to_csv(index=False).encode("utf-8"), "text/csv")})
    assert r.status_code == 200, r.text
    return r.json()["id"]


def _analizar(cliente, id, proc, **parametros):
    r = cliente.post(f"/api/datasets/{id}/analisis/{proc}", json=parametros)
    assert r.status_code == 200, r.text
    return r.json()


def test_montecarlo_grafico_de_arana(cliente):
    modelo = "ventas = normal(1000, 150)\nprecio = triangular(8, 10, 12)\nfijo = 3000\nutilidad = ventas * precio * 0.5 - fijo"
    s = cliente.post("/api/calculadoras/montecarlo", json={"modelo": modelo, "iteraciones": 20000, "semilla": 5}).json()
    t = _tabla(s, "Sensibilidad: el resultado al mover cada variable")
    assert t["columnas"][2:7] == ["-20 %", "-10 %", "+0 %", "+10 %", "+20 %"]
    filas = {f[0]: f for f in t["filas"]}
    ent = {f["Variable"]: f["Media simulada"] for f in _filas(_tabla(s, "Variables de entrada"))}
    v, p = ent["ventas"], ent["precio"]
    base = v * p * 0.5 - 3000
    assert abs(filas["ventas"][4] - base) < 0.5 and abs(filas["precio"][4] - base) < 0.5        # en el centro, las dos líneas se cruzan
    assert abs(filas["ventas"][6] - (v * 1.2 * p * 0.5 - 3000)) < 0.5                            # +20 % de ventas, lo demás quieto
    assert abs(filas["precio"][2] - (v * p * 0.8 * 0.5 - 3000)) < 0.5                            # −20 % de precio
    assert abs(filas["ventas"][7] - (filas["ventas"][6] - filas["ventas"][2])) < 0.01            # la amplitud
    fig = [b for b in s["bloques"] if b["tipo"] == "figura"]
    assert [f["titulo"] for f in fig] == ["Distribución de utilidad", "Gráfico de tornado", "Gráfico de araña"]
    arana = fig[2]["svg"]
    assert arana.count("<polyline") == 2 and arana.count("<circle") == 10 and "nan" not in arana and ">ventas<" in arana and ">precio<" in arana
    # una entrada con valor central cero no se puede mover en porcentaje: se omite sin romper la salida
    s0 = cliente.post("/api/calculadoras/montecarlo", json={"modelo": "choque = normal(0, 5)\nventas = normal(100, 10)\nneto = ventas + choque", "iteraciones": 5000}).json()
    nombres = [f[0] for f in _tabla(s0, "Sensibilidad: el resultado al mover cada variable")["filas"]]
    assert "ventas" in nombres
    # una relación no lineal se ve curva: los saltos no son iguales
    sc = cliente.post("/api/calculadoras/montecarlo", json={"modelo": "x = uniforme(9, 11)\ny = x ^ 2", "iteraciones": 5000}).json()
    f = _tabla(sc, "Sensibilidad: el resultado al mover cada variable")["filas"][0]
    assert (f[6] - f[4]) > (f[4] - f[2]) + 1


@pytest.fixture()
def base(cliente):
    """Seis filas que, con su frecuencia, representan 30 casos."""
    df = pd.DataFrame({"grupo": [1, 1, 1, 2, 2, 2], "y": [10.0, 12.0, 15.0, 11.0, 18.0, 20.0], "x": [1.0, 2.0, 3.0, 2.0, 4.0, 5.0], "frec": [3, 5, 2, 10, 4, 6]})
    return _subir(cliente, df, "pond.csv"), df


def test_ponderar_equivale_a_repetir_las_filas(cliente, base):
    id, df = base
    r = cliente.post(f"/api/datasets/{id}/transformar/ponderar_casos", json={"variable": "frec"})
    assert r.status_code == 200, r.text
    assert "quedó ponderada por frec" in r.json()["salida"]["bloques"][0]["texto"] and r.json()["dataset_id"] == id
    assert cliente.get(f"/api/datasets/{id}").json()["peso"] == "frec"
    largo = df.loc[df.index.repeat(df.frec)].reset_index(drop=True)                 # lo que significa un peso de frecuencia
    s = _analizar(cliente, id, "descriptivos", variables=["y"])
    assert s["bloques"][0]["tipo"] == "texto" and "6 filas representan 30 casos" in s["bloques"][0]["texto"]
    d = _filas(_tabla(s, "Estadísticos descriptivos"))[0]
    assert d["N"] == 30 and abs(d["Media"] - np.average(df.y, weights=df.frec)) < 0.001 and abs(d["Desv. típica"] - largo.y.std()) < 0.001
    fr = _tabla(_analizar(cliente, id, "frecuencias", variables=["grupo"]), "grupo")["filas"]
    assert [f[1] for f in fr[:2]] == [10, 20]
    t = _analizar(cliente, id, "t_independientes", variables=["y"], grupo="grupo", grupo1="1", grupo2="2")
    ref = stats.ttest_ind(largo.y[largo.grupo == 1], largo.y[largo.grupo == 2])
    fila = _tabla(t, "Prueba de muestras independientes")["filas"][0]
    assert abs(fila[4] - ref.statistic) < 0.001 and fila[5] == 28
    reg = _analizar(cliente, id, "regresion_lineal", dependiente="y", independientes=["x"])
    assert abs(_tabla(reg, "Coeficientes")["filas"][1][1] - stats.linregress(largo.x, largo.y).slope) < 0.001
    # la base en sí no cambia: sigue teniendo seis filas
    assert cliente.get(f"/api/datasets/{id}").json()["resumen"]["n_filas"] == 6
    # no se puede guardar una variable nueva con la base ponderada
    g = cliente.post(f"/api/datasets/{id}/analisis/conglomerados_k_medias", json={"variables": ["x", "y"], "k": 2, "guardar_como": "seg"})
    assert g.status_code == 400 and "quite la ponderación" in g.json()["detail"]
    # quitar la ponderación devuelve los resultados de siempre
    q = cliente.post(f"/api/datasets/{id}/transformar/ponderar_casos", json={"variable": ""})
    assert "Se quitó la ponderación" in q.json()["salida"]["bloques"][0]["texto"] and cliente.get(f"/api/datasets/{id}").json()["peso"] is None
    s = _analizar(cliente, id, "descriptivos", variables=["y"])
    assert s["bloques"][0]["tipo"] == "tabla" and _filas(_tabla(s, "Estadísticos descriptivos"))[0]["N"] == 6


def test_ponderar_avisa_con_decimales_ceros_y_pesos_enormes(cliente):
    df = pd.DataFrame({"y": [1.0, 2.0, 3.0, 4.0], "w": [2.4, 0.0, 1.6, -1.0], "grande": [900000, 900000, 900000, 1], "texto": ["a", "b", "c", "d"]})
    id = _subir(cliente, df, "pesos.csv")
    r = cliente.post(f"/api/datasets/{id}/transformar/ponderar_casos", json={"variable": "w"}).json()["salida"]
    t = {f[0]: f[1] for f in _tabla(r, "Ponderación")["filas"]}
    assert t["Filas con peso positivo"] == 2 and t["Filas que no entran (peso cero, negativo o sin dato)"] == 2 and t["Casos ponderados (suma de los pesos)"] == 4
    assert any(b.get("nivel") == "aviso" and "decimales" in b["texto"] for b in r["bloques"])
    d = _filas(_tabla(_analizar(cliente, id, "descriptivos", variables=["y"]), "Estadísticos descriptivos"))[0]
    assert d["N"] == 4 and abs(d["Media"] - (1 * 2 + 3 * 2) / 4) < 0.001                      # 2.4 → 2 y 1.6 → 2; las filas con peso 0 o negativo no entran
    assert cliente.post(f"/api/datasets/{id}/transformar/ponderar_casos", json={"variable": "grande"}).status_code == 400
    assert cliente.post(f"/api/datasets/{id}/transformar/ponderar_casos", json={"variable": "texto"}).status_code == 400
    assert cliente.post(f"/api/datasets/{id}/transformar/ponderar_casos", json={"variable": "noexiste"}).status_code == 400
    assert cliente.get(f"/api/datasets/{id}").json()["peso"] == "w"                           # un intento fallido no cambia el peso vigente
