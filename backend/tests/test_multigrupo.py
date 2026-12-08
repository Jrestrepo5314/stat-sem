"""Análisis multigrupo e invarianza de medida.

Referencias externas (scripts/validar_multigrupo.R, con la encuesta de demostración): lavaan 0.6.21 para la invarianza
configural, métrica, escalar y estricta; cSEM para MICOM y la permutación de las diferencias entre rutas en PLS-SEM.
"""
import numpy as np
import pyreadstat
import pytest

from app.analisis import multigrupo as mg
from app.analisis import pls
from test_api import analizar, bloque

MEDICION = """
clima =~ cli1 + cli2 + cli3
compromiso =~ com1 + com2 + com3
desempeno =~ des1 + des2 + des3
"""
MODELO = MEDICION + "compromiso ~ clima\ndesempeno ~ clima + compromiso"
BLOQUES = {"clima": ["cli1", "cli2", "cli3"], "compromiso": ["com1", "com2", "com3"], "desempeno": ["des1", "des2", "des3"]}

# lavaan::cfa(..., group = , group.equal = ...): (chi-cuadrado, gl, CFI, TLI, RMSEA, parámetros)
LAVAAN = {
    ("sexo", "configural"): (60.6357636021481, 48, 0.987763824689009, 0.981645737033513, 0.0362798204960245, 60),
    ("sexo", "metrica"): (63.5942781794183, 54, 0.990709127403601, 0.987612169871467, 0.0298053533897332, 54),
    ("sexo", "escalar"): (67.1427954819228, 60, 0.993083085401146, 0.991699702481376, 0.024397396517393, 48),
    ("sexo", "estricta"): (73.978369419474, 69, 0.995179064526879, 0.994969458636744, 0.018993456957812, 39),
    ("area", "configural"): (83.1995, 72, 0.98912, 0.98368, 0.03416, 90),
    ("area", "escalar"): (99.3026, 96, 0.99679, 0.99639, 0.01606, 66),
}
# cSEM::testMICOM y testMGD (grupos de sexo: 1 = Mujer, 2 = Hombre)
CSEM_C = [0.998651064762569, 0.998827255974319, 0.998589013701679]
CSEM_MEDIAS = [-0.0342443855490294, 0.137326424902478, 0.183222303562811]
CSEM_VARIANZAS = [-0.161363662144317, 0.0907030688215403, 0.239130786440829]
CSEM_RUTAS = {1: [0.447774793067328, 0.132549557515047, 0.315668606577325], 2: [0.49542130277506, 0.108214906713794, 0.339572536597593]}


def _avisos(s):
    return " ".join(b["texto"] for b in s["bloques"] if b["tipo"] == "texto" and b["nivel"] != "parrafo")


@pytest.mark.parametrize("grupo, nivel", list(LAVAAN))
def test_la_invarianza_por_niveles_reproduce_a_lavaan(grupo, nivel, sav_demo):
    df, _ = pyreadstat.read_sav(str(sav_demo))
    items = [i for inds in BLOQUES.values() for i in inds]
    afc = mg.AFCMultigrupo(BLOQUES, [df.loc[df[grupo] == v, items].to_numpy(float) for v in sorted(df[grupo].unique())])
    a = afc.ajustar(nivel)
    chi2, gl, cfi, tli, rmsea, npar = LAVAAN[(grupo, nivel)]
    assert a["convergio"]
    assert (a["gl"], a["parametros"]) == (gl, npar)
    assert a["chi2"] == pytest.approx(chi2, abs=2e-3)
    assert a["cfi"] == pytest.approx(cfi, abs=1e-4) and a["tli"] == pytest.approx(tli, abs=1e-4) and a["rmsea"] == pytest.approx(rmsea, abs=1e-4)


def test_micom_y_diferencias_reproducen_a_csem(sav_demo):
    df, _ = pyreadstat.read_sav(str(sav_demo))
    esp = pls.leer_sintaxis(MODELO)
    Xa, Xb = (df.loc[df["sexo"] == v, esp.indicadores_base].to_numpy(float) for v in (1, 2))
    comp = mg.ComparacionPLS(esp, Xa, Xb)
    r = comp.calcular(300)
    rutas = lambda res: [res["B"][d, x] for d, x in comp.motor.pares_ruta]      # noqa: E731
    assert rutas(r["ra"]) == pytest.approx(CSEM_RUTAS[1], abs=1e-6) and rutas(r["rb"]) == pytest.approx(CSEM_RUTAS[2], abs=1e-6)
    assert list(r["dif"]) == pytest.approx([a - b for a, b in zip(CSEM_RUTAS[1], CSEM_RUTAS[2])], abs=1e-6)
    assert list(r["medias"]) == pytest.approx(CSEM_MEDIAS, abs=1e-6)
    assert list(r["varianzas"]) == pytest.approx(CSEM_VARIANZAS, abs=1e-6)
    # c: aquí sobre los datos estandarizados del conjunto; cSEM usa los datos sin estandarizar (misma escala → casi igual)
    assert list(r["c"]) == pytest.approx(CSEM_C, abs=1e-4)
    comp.Z = comp.X
    assert list(comp._una(np.arange(len(comp.X)))[0]) == pytest.approx(CSEM_C, abs=1e-6)
    # las significaciones de la permutación rondan las de cSEM (2,000 permutaciones, otro generador de azar)
    assert r["utiles"] == 300
    assert list(r["p_c"]) == pytest.approx([0.6145, 0.3330, 0.7225], abs=0.1)
    assert list(r["p_dif"]) == pytest.approx([0.499, 0.842, 0.815], abs=0.1)
    assert np.all(r["c_5"] < r["c"]) and np.all(r["c_5"] > 0.97)


def test_multigrupo_por_covarianzas_en_la_api(cliente, ds_id):
    s = analizar(cliente, ds_id, "sem", sintaxis=MODELO, estimador="ML", grupo="sexo")
    assert not _avisos(s), _avisos(s)
    assert "Mujer (184 casos), Hombre (216 casos)" in s["bloques"][0]["texto"]
    inv = bloque(s, "Invarianza de medida entre grupos")
    assert [f[0] for f in inv["filas"]] == ["Configural", "Métrica", "Escalar", "Estricta"]
    col = {c: i for i, c in enumerate(inv["columnas"])}
    assert inv["filas"][1][col["Δ Chi-cuadrado"]] == pytest.approx(63.594 - 60.636, abs=2e-3) and inv["filas"][1][col["Δ gl"]] == 6
    assert all(f[col["Lectura"]] == "Se sostiene" for f in inv["filas"][1:])
    assert any("invarianza estricta" in n for n in inv["notas"])
    cargas = bloque(s, "Cargas estandarizadas por grupo")
    assert cargas["columnas"] == ["Constructo", "Indicador", "Mujer", "Hombre", "Mayor diferencia"] and len(cargas["filas"]) == 9
    rel = bloque(s, "Relaciones por grupo")
    assert rel["columnas"] == ["Ruta", "Mujer: coeficiente", "Mujer: estandarizado", "Hombre: coeficiente", "Hombre: estandarizado",
                               "Diferencia Mujer − Hombre", "Sig. Mujer − Hombre"]
    assert [f[0] for f in rel["filas"]] == ["clima → compromiso", "clima → desempeno", "compromiso → desempeno"]
    assert all(f[1] - f[3] == pytest.approx(f[5], abs=2e-3) for f in rel["filas"])
    # después siguen los resultados con todos los casos, con su diagrama
    assert bloque(s, "Índices de ajuste global") and s["bloques"][-1]["tipo"] == "grafo"
    titulos = [b.get("titulo") for b in s["bloques"]]
    assert titulos.index("Relaciones por grupo y diferencias entre grupos") < titulos.index("Índices de ajuste global")


def test_multigrupo_pls_en_la_api_con_dos_y_tres_grupos(cliente, ds_id):
    s = analizar(cliente, ds_id, "sem", sintaxis=MODELO, estimador="PLS", replicas=300, grupo="sexo")
    assert not _avisos(s), _avisos(s)
    por_grupo = bloque(s, "Coeficientes de ruta por grupo")
    assert por_grupo["columnas"] == ["Ruta", "Mujer", "Hombre"]
    assert por_grupo["filas"][0] == ["clima → compromiso", 0.448, 0.495]
    micom = bloque(s, "Invarianza de medida (MICOM): Mujer frente a Hombre")
    assert [f[0] for f in micom["filas"]] == ["clima", "compromiso", "desempeno"]
    assert all(f[4] == "Sí" and f[-1] in ("Total", "Parcial") for f in micom["filas"])
    assert any("al menos la invarianza parcial" in n for n in micom["notas"])
    dif = bloque(s, "Diferencias entre grupos en las rutas: Mujer frente a Hombre")
    assert dif["filas"][0][:4] == ["clima → compromiso", 0.448, 0.495, -0.048]
    assert all(f[-1] == "Sin diferencia entre los grupos" for f in dif["filas"])
    # tres grupos: tres parejas
    s = analizar(cliente, ds_id, "sem", sintaxis=MODELO, estimador="PLS", replicas=100, grupo="area")
    titulos = [b["titulo"] for b in s["bloques"] if b["tipo"] == "tabla"]
    assert sum(t.startswith("Invarianza de medida (MICOM)") for t in titulos) == 3
    assert bloque(s, "Coeficientes de ruta por grupo")["columnas"] == ["Ruta", "Operaciones", "Comercial", "Administración"]
    # sin permutaciones no se inventan pruebas
    s = analizar(cliente, ds_id, "sem", sintaxis=MODELO, estimador="PLS", replicas=0, grupo="sexo")
    assert bloque(s, "Invarianza de medida (MICOM)")["columnas"] == ["Constructo", "Correlación c", "Diferencia de medias", "Diferencia de varianzas (log)"]


@pytest.mark.parametrize("estimador", ["ML", "PLS"])
@pytest.mark.parametrize("grupo, pista", [("noexiste", "no está en los datos"), ("id", "valores distintos"), ("cli1", "ya forma parte del modelo")])
def test_grupos_que_no_sirven_se_explican_sin_perder_el_resultado(cliente, ds_id, estimador, grupo, pista):
    s = analizar(cliente, ds_id, "sem", sintaxis=MODELO, estimador=estimador, replicas=0, grupo=grupo)
    assert s["bloques"][0]["nivel"] == "aviso" and pista in s["bloques"][0]["texto"]
    assert s["bloques"][-1]["tipo"] == "grafo"          # el modelo con todos los casos sí se estimó


def test_sin_grupo_la_salida_no_cambia(cliente, ds_id):
    s = analizar(cliente, ds_id, "sem", sintaxis=MODELO, estimador="ML", grupo="")
    assert not any(b["tipo"] == "tabla" and "grupo" in b["titulo"].lower() for b in s["bloques"])
