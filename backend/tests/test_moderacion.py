"""Moderación (interacciones x:m) en los dos métodos y remuestreo de los efectos indirectos en el SEM por covarianzas.

Referencias externas, generadas por scripts/validar_moderacion_seminr.R con la misma encuesta de demostración:
seminr 2.5.0 (interacción en dos etapas) y lavaan (efecto indirecto con remuestreo, interacción entre observadas).
"""
import numpy as np
import pyreadstat
import pytest

from app.analisis import pls
from app.analisis.sem_calidad import _cadenas
from test_api import analizar, bloque

MEDICION = """
clima =~ cli1 + cli2 + cli3
compromiso =~ com1 + com2 + com3
desempeno =~ des1 + des2 + des3
compromiso ~ clima
"""
MEDIACION = MEDICION + "desempeno ~ clima + compromiso"
MOD_CONSTRUCTO = MEDICION + "desempeno ~ clima + compromiso + compromiso:clima"
MOD_OBSERVADA = MEDICION + "desempeno ~ clima + compromiso + antiguedad + compromiso:antiguedad"

# seminr: rutas con interaction_term(method = two_stage)
SEMINR = {
    "constructo": {("clima", "compromiso"): 0.468784892734204, ("clima", "desempeno"): 0.111067175006729,
                   ("compromiso", "desempeno"): 0.328029251123919, ("compromiso:clima", "desempeno"): -0.124042152073534},
    "observada": {("clima", "compromiso"): 0.462699494462417, ("clima", "desempeno"): 0.118845262994823,
                  ("compromiso", "desempeno"): 0.326802471453272, ("antiguedad", "desempeno"): -0.116747549377684,
                  ("compromiso:antiguedad", "desempeno"): 0.0230284474035781},
}
SEMINR_R2 = {"constructo": 0.174384725812571, "observada": 0.167515317141242}


def _texto_error(s):
    return " ".join(b["texto"] for b in s["bloques"] if b["tipo"] == "texto" and b["nivel"] == "error")


@pytest.mark.parametrize("caso, sintaxis", [("constructo", MOD_CONSTRUCTO), ("observada", MOD_OBSERVADA)])
def test_la_interaccion_en_dos_etapas_reproduce_a_seminr(caso, sintaxis, sav_demo):
    df, _ = pyreadstat.read_sav(str(sav_demo))
    esp = pls.leer_sintaxis(sintaxis)
    est = pls.Estimador(esp)
    res = est.resolver(df[esp.indicadores_base].dropna().to_numpy(float))
    C, pos = esp.constructos, est.motor.pos
    for (x, d), valor in SEMINR[caso].items():
        assert res["B"][pos[d], pos[x]] == pytest.approx(valor, abs=1e-9), (x, d)
    assert res["r2"][pos["desempeno"]] == pytest.approx(SEMINR_R2[caso], abs=1e-9)
    # pendientes simples: el efecto principal más o menos la interacción
    d, x, _m, t = est.motor.moderaciones[0]
    assert C[x] == "compromiso"
    assert res["pendientes"] == pytest.approx([res["B"][d, x] - res["B"][d, t], res["B"][d, x], res["B"][d, x] + res["B"][d, t]])


def test_moderacion_pls_por_la_api(cliente, ds_id):
    s = analizar(cliente, ds_id, "sem", sintaxis=MOD_CONSTRUCTO, estimador="PLS", replicas=400)
    assert not _texto_error(s), s["bloques"]
    rutas = {f[0]: f for f in bloque(s, "Modelo estructural")["filas"]}
    inter = rutas["compromiso × clima → desempeno"]
    assert inter[1] == pytest.approx(-0.124, abs=1e-3) and inter[7] == "Mediano"       # f² con la vara de las interacciones
    mod = bloque(s, "Moderación")
    assert mod["columnas"] == ["Efecto", "Nivel del moderador", "Coeficiente", "Error típ.", "t", "Sig.", "IC 95 %"]
    bajo, media, alto = (f[2] for f in mod["filas"])
    assert bajo == pytest.approx(0.452, abs=1e-3) and media == pytest.approx(0.328, abs=1e-3) and alto == pytest.approx(0.204, abs=1e-3)
    assert any("más débil" in n for n in mod["notas"])
    # la interacción no entra en la validez discriminante ni en la confiabilidad, y en el diagrama es un nodo más
    assert all("×" not in f[0] and ":" not in f[0] for f in bloque(s, "Validez discriminante (HTMT)")["filas"])
    grafo = next(b for b in s["bloques"] if b["tipo"] == "grafo")
    assert {"id": "compromiso:clima", "tipo": "observada"} in grafo["nodos"]
    assert any(a["origen"] == "compromiso:clima" and a["destino"] == "desempeno" and a["tipo"] == "regresion" for a in grafo["aristas"])


def test_moderacion_sin_remuestreo_y_modelos_mal_planteados(cliente, ds_id):
    s = analizar(cliente, ds_id, "sem", sintaxis=MOD_CONSTRUCTO, estimador="PLS", replicas=0)
    mod = bloque(s, "Moderación")
    assert mod["columnas"] == ["Efecto", "Nivel del moderador", "Coeficiente"]
    assert any("Falta el remuestreo" in n for n in mod["notas"])
    sin_principal = MEDICION + "desempeno ~ compromiso + compromiso:clima"
    assert "clima también debe ir como predictor" in _texto_error(analizar(cliente, ds_id, "sem", sintaxis=sin_principal, estimador="PLS"))
    assert "dos nombres distintos" in _texto_error(analizar(cliente, ds_id, "sem", sintaxis=MEDICION + "desempeno ~ clima + clima:clima", estimador="PLS"))
    # con covarianzas, la interacción entre constructos no se puede calcular: se orienta hacia PLS-SEM
    assert "PLS-SEM" in _texto_error(analizar(cliente, ds_id, "sem", sintaxis=MOD_CONSTRUCTO, estimador="ML"))


def test_interaccion_entre_observadas_con_covarianzas(cliente, ds_id, sav_demo):
    s = analizar(cliente, ds_id, "sem", sintaxis="des1 ~ antiguedad + salario + antiguedad:salario", estimador="ML")
    assert not _texto_error(s), s["bloques"]
    assert [f[2] for f in bloque(s, "Modelo estructural")["filas"]] == ["antiguedad", "salario", "antiguedad × salario"]
    # lavaan: des1 ~ antiguedad + salario + int, con int = producto de las variables centradas
    b1, b3 = -0.0239136255343336, 1.65226731511685e-05
    df, _ = pyreadstat.read_sav(str(sav_demo))
    sd = df.dropna(subset=["antiguedad", "salario", "des1"])["salario"].std(ddof=1)
    mod = bloque(s, "Moderación")
    assert [f[2] for f in mod["filas"]] == pytest.approx([b1 - b3 * sd, b1, b1 + b3 * sd], abs=1e-3)
    assert mod["columnas"] == ["Efecto", "Nivel del moderador", "Coeficiente"]
    grafo = next(b for b in s["bloques"] if b["tipo"] == "grafo")
    assert {"id": "antiguedad:salario", "tipo": "observada"} in grafo["nodos"]


def test_efecto_indirecto_con_remuestreo_en_el_sem_por_covarianzas(cliente, ds_id):
    sin = bloque(analizar(cliente, ds_id, "sem", sintaxis=MEDIACION, estimador="ML"), "Efectos indirectos")
    assert "IC 95 % (remuestreo)" not in sin["columnas"]
    s = analizar(cliente, ds_id, "sem", sintaxis=MEDIACION, estimador="ML", replicas=300)
    assert any(b["tipo"] == "texto" and "300 muestras" in b["texto"] for b in s["bloques"])
    t = bloque(s, "Efectos indirectos")
    assert t["columnas"] == ["Ruta", "Efecto indirecto", "Indirecto estandarizado", "Error típ. (Sobel)", "z", "Sig.",
                             "Error típ. (remuestreo)", "IC 95 % (remuestreo)", "Directo estandarizado", "Total estandarizado", "Lectura"]
    f = dict(zip(t["columnas"], t["filas"][0]))
    # lavaan (1,000 remuestreos): indirecto 0.222, error típico 0.061, IC percentil [0.113; 0.353], estandarizado 0.250
    assert f["Efecto indirecto"] == pytest.approx(0.222, abs=1e-3) and f["Indirecto estandarizado"] == pytest.approx(0.250, abs=1e-3)
    assert f["Error típ. (remuestreo)"] == pytest.approx(0.061, abs=0.012)
    inf, sup = (float(x) for x in f["IC 95 % (remuestreo)"].strip("[]").split(";"))
    assert inf == pytest.approx(0.113, abs=0.03) and sup == pytest.approx(0.353, abs=0.04)
    assert f["Lectura"].startswith("Mediación total")          # clima → desempeno directo no es significativo
    # mismo resultado al repetir: la semilla es fija
    assert bloque(analizar(cliente, ds_id, "sem", sintaxis=MEDIACION, estimador="ML", replicas=300), "Efectos indirectos")["filas"] == t["filas"]


def test_las_cadenas_admiten_varios_mediadores_y_no_dan_vueltas():
    pares = [("a", "b"), ("b", "c"), ("c", "d"), ("a", "d"), ("d", "b")]          # (predictor, explicada); d → b cierra un círculo
    cadenas = _cadenas(pares)
    assert ("a", "b", "c", "d") in cadenas and ("a", "b", "c") in cadenas
    assert all(len(set(c)) == len(c) for c in cadenas)
    assert cadenas == sorted(cadenas, key=lambda c: (len(c), c))
    assert np.all([len(c) >= 3 for c in cadenas])


# ---------------------------------------------------------------- gráfico de pendientes simples

def _referencia_pendientes(modelo):
    import csv
    from pathlib import Path
    with open(Path(__file__).parent / "pendientes_referencia.csv", encoding="utf-8") as f:
        return {(float(r["nivel"]), r["extremo"]): float(r["valor"]) for r in csv.DictReader(f) if r["modelo"] == modelo}


def test_las_rectas_de_pls_son_las_de_slope_analysis_de_seminr(sav_demo):
    df, _ = pyreadstat.read_sav(str(sav_demo))
    esp = pls.leer_sintaxis(MOD_CONSTRUCTO)
    est = pls.Estimador(esp)
    res = est.resolver(df[esp.indicadores_base].dropna().to_numpy(float))
    rectas = pls.rectas_pls(res["B"], *est.motor.moderaciones[0])
    ref = _referencia_pendientes("pls")
    for nivel, (izq, der) in zip((-1.0, 0.0, 1.0), rectas):
        assert izq == pytest.approx(ref[(nivel, "izq")], abs=1e-9) and der == pytest.approx(ref[(nivel, "der")], abs=1e-9)


def test_las_rectas_entre_observadas_son_la_prediccion_de_lm(sav_demo):
    from app.analisis.sem_calidad import rectas_observadas
    df, _ = pyreadstat.read_sav(str(sav_demo))
    d = df[["antiguedad", "salario", "des1"]].dropna()
    xc, mc = d["antiguedad"] - d["antiguedad"].mean(), d["salario"] - d["salario"].mean()
    b = np.linalg.lstsq(np.column_stack([np.ones(len(d)), xc, mc, xc * mc]), d["des1"].to_numpy(float), rcond=None)[0]
    coef = {("antiguedad", "des1"): (b[1],), ("salario", "des1"): (b[2],), ("antiguedad:salario", "des1"): (b[3],)}
    rectas, x0, x1 = rectas_observadas(d, coef, "antiguedad", "salario", "des1")
    ref = _referencia_pendientes("observadas")
    assert (x0, x1) == pytest.approx((ref[(0.0, "x0")], ref[(0.0, "x1")]), abs=1e-9)
    for nivel, (izq, der) in zip((-1.0, 0.0, 1.0), rectas):
        assert izq == pytest.approx(ref[(nivel, "izq")], abs=1e-8) and der == pytest.approx(ref[(nivel, "der")], abs=1e-8)


@pytest.mark.parametrize("parametros, titulo", [
    (dict(sintaxis=MOD_CONSTRUCTO, estimador="PLS", replicas=0), "Pendientes simples · compromiso → desempeno según clima"),
    (dict(sintaxis="des1 ~ antiguedad + salario + antiguedad:salario", estimador="ML"), "Pendientes simples · antiguedad → des1 según salario"),
])
def test_el_grafico_de_pendientes_sale_tras_la_tabla_de_moderacion(cliente, ds_id, parametros, titulo):
    s = analizar(cliente, ds_id, "sem", **parametros)
    assert not _texto_error(s), s["bloques"]
    titulos = [b.get("titulo") for b in s["bloques"]]
    i = titulos.index("Moderación (pendientes simples)")
    fig = s["bloques"][i + 1]
    assert fig["tipo"] == "figura" and fig["titulo"] == titulo
    assert fig["svg"].startswith("<svg") and fig["svg"].count('stroke-width="2.5"') == 6      # tres rectas y sus tres muestras en la leyenda
    assert "bajo (−1 DT)" in fig["svg"] and "alto (+1 DT)" in fig["svg"]
    assert any("paralelas" in n for n in fig["notas"])


def test_sin_moderacion_no_hay_grafico_de_pendientes(cliente, ds_id):
    s = analizar(cliente, ds_id, "sem", sintaxis=MEDIACION, estimador="PLS", replicas=0)
    assert not any(b["tipo"] == "figura" for b in s["bloques"])
