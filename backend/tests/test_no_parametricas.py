"""Pruebas no paramétricas y Levene con la mediana, verificadas con la base del taller GAR-03
(120 mipymes). Las cifras son las de la presentación del taller, calculadas en R."""
import pytest


@pytest.fixture(scope="module")
def gar03(cliente):
    r = cliente.post("/api/datasets/ejemplo/gar03")
    assert r.status_code == 200, r.text
    assert r.json()["n_filas"] == 120
    return r.json()["id"]


def _tabla(salida, titulo):
    return next(b for b in salida["bloques"] if b.get("titulo", "").startswith(titulo))


def _fila(tabla, columna):
    return dict(zip(tabla["columnas"], tabla["filas"][0]))[columna]


def test_mann_whitney_ventas_por_venta_en_linea(cliente, gar03):
    r = cliente.post(f"/api/datasets/{gar03}/analisis/mann_whitney",
                     json={"variables": ["ventas"], "grupo": "vende_en_linea", "grupo1": "1", "grupo2": "2"})
    assert r.status_code == 200, r.text
    s = r.json()
    rangos = _tabla(s, "Rangos")
    us = sorted(f[rangos["columnas"].index("U del grupo")] for f in rangos["filas"])
    assert us == [1572, 2012]                                   # la presentación da 2.012; R, la del otro grupo (W = 1.572)
    assert [f[2] for f in rangos["filas"]] == [56, 64]
    t = _tabla(s, "Estadísticos de contraste")
    assert _fila(t, "U de Mann-Whitney (grupo 1)") == 2012 and _fila(t, "U menor") == 1572
    assert abs(_fila(t, "Z") - 1.158) < 0.005
    assert abs(float(_fila(t, "Sig. asintótica (bilateral)")) - 0.247) < 0.002      # sin corrección de continuidad
    assert abs(_fila(t, "Correlación biserial de rangos") - 0.12) < 0.005
    assert any("Sig. = 0.248" in n for n in t["notas"])                             # con corrección: la cifra de la presentación


def test_mann_whitney_invierte_el_signo_al_invertir_los_grupos(cliente, gar03):
    r = cliente.post(f"/api/datasets/{gar03}/analisis/mann_whitney",
                     json={"variables": ["ventas"], "grupo": "vende_en_linea", "grupo1": "2", "grupo2": "1"})
    t = _tabla(r.json(), "Estadísticos de contraste")
    assert _fila(t, "U de Mann-Whitney (grupo 1)") == 1572
    assert abs(_fila(t, "Correlación biserial de rangos") + 0.12) < 0.005


def test_kruskal_wallis_ventas_por_sector(cliente, gar03):
    r = cliente.post(f"/api/datasets/{gar03}/analisis/kruskal_wallis", json={"dependientes": ["ventas"], "factor": "sector"})
    assert r.status_code == 200, r.text
    s = r.json()
    t = _tabla(s, "Estadísticos de contraste")
    assert abs(_fila(t, "H de Kruskal-Wallis") - 2.25) < 0.005
    assert _fila(t, "gl") == 3
    assert abs(float(_fila(t, "Sig. asintótica")) - 0.522) < 0.001
    rangos = _tabla(s, "Rangos")
    assert [f[0].split()[-1] for f in rangos["filas"]] == ["Comercio", "Servicios", "Manufactura", "Alimentos", "Total"]
    assert sum(f[1] for f in rangos["filas"][:-1]) == 120
    # el rango promedio ponderado por el tamaño del grupo es (N + 1) / 2
    assert abs(sum(f[1] * f[2] for f in rangos["filas"][:-1]) / 120 - 60.5) < 0.01


def test_levene_con_la_mediana_en_la_prueba_t(cliente, gar03):
    base = {"variables": ["ventas"], "grupo": "vende_en_linea", "grupo1": "1", "grupo2": "2"}
    sin = cliente.post(f"/api/datasets/{gar03}/analisis/t_independientes", json=base).json()
    assert [b["titulo"] for b in sin["bloques"]] == ["Estadísticos de grupo", "Prueba de muestras independientes", "Tamaño del efecto"]   # por defecto, sin la tabla de Levene con la mediana
    con = cliente.post(f"/api/datasets/{gar03}/analisis/t_independientes", json={**base, "levene_mediana": True}).json()
    t = _tabla(con, "Prueba de homogeneidad de varianzas")
    filas = {f[1]: f for f in t["filas"]}
    assert abs(float(filas["Media (Levene)"][5]) - 0.077) < 0.001
    assert abs(float(filas["Mediana (Brown-Forsythe)"][5]) - 0.325) < 0.001
    # la tabla principal no cambia
    assert _tabla(con, "Prueba de muestras independientes") == _tabla(sin, "Prueba de muestras independientes")


def test_levene_con_la_mediana_en_el_anova(cliente, gar03):
    base = {"dependientes": ["madurez"], "factor": "sector", "post_hoc": False}
    sin = _tabla(cliente.post(f"/api/datasets/{gar03}/analisis/anova_un_factor", json=base).json(), "Prueba de homogeneidad")
    assert sin["columnas"] == ["Estadístico de Levene", "gl1", "gl2", "Sig."] and len(sin["filas"]) == 1
    con = _tabla(cliente.post(f"/api/datasets/{gar03}/analisis/anova_un_factor", json={**base, "levene_mediana": True}).json(), "Prueba de homogeneidad")
    filas = {f[0]: f for f in con["filas"]}
    assert abs(float(filas["Media (Levene)"][4]) - 0.113) < 0.001          # las dos cifras del guion del taller
    assert abs(float(filas["Mediana (Brown-Forsythe)"][4]) - 0.171) < 0.001
