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


# ---------------------------------------------------------------- invarianza parcial

def _referencia_parcial():
    import csv
    from pathlib import Path
    with open(Path(__file__).parent / "invarianza_parcial_referencia.csv", encoding="utf-8") as f:
        return {(r["modelo"], r["que"].strip()): float(r["valor"]) for r in csv.DictReader(f)}


def _grupos_alterados(sav_demo):
    """La encuesta de demostración con dos diferencias puestas a propósito en los hombres (igual que en
    scripts/validar_invarianza_parcial.R): com2 pierde relación con su constructo y des1 sube 0.9 puntos."""
    df, _ = pyreadstat.read_sav(str(sav_demo))
    h = df["sexo"] == 2
    df.loc[h, "com2"] = 0.35 * df.loc[h, "com2"] + 0.65 * ((df.loc[h, "id"] * 7) % 5 + 1)
    df.loc[h, "des1"] = df.loc[h, "des1"] + 0.9
    items = [i for inds in BLOQUES.values() for i in inds]
    return {"Mujer": df.loc[df["sexo"] == 1, items].reset_index(drop=True), "Hombre": df.loc[h, items].reset_index(drop=True)}


def test_los_modelos_parciales_reproducen_a_lavaan(sav_demo):
    grupos = _grupos_alterados(sav_demo)
    afc = mg.AFCMultigrupo(BLOQUES, [d.to_numpy(float) for d in grupos.values()])
    carga = ("lam", next(q for q, (j, _) in enumerate(afc.libres) if afc.items[j] == "com2"))
    intercepto = ("nu", afc.items.index("des1"))
    ref = _referencia_parcial()
    for modelo, nivel, libres in (("configural", "configural", []), ("metrica", "metrica", []), ("metrica_parcial", "metrica", [carga]),
                                  ("escalar_previa", "escalar", [carga]), ("escalar_parcial", "escalar", [carga, intercepto]),
                                  ("estricta_previa", "estricta", [carga, intercepto])):
        a = afc.ajustar(nivel, frozenset(libres))
        assert (a["gl"], a["parametros"]) == (ref[(modelo, "df")], ref[(modelo, "npar")]), modelo
        assert a["chi2"] == pytest.approx(ref[(modelo, "chisq")], abs=2e-3), modelo
        assert a["cfi"] == pytest.approx(ref[(modelo, "cfi")], abs=1e-4) and a["rmsea"] == pytest.approx(ref[(modelo, "rmsea")], abs=1e-4), modelo
    a = afc.ajustar("escalar", frozenset([carga, intercepto]))
    assert afc.valores(a, carga) == pytest.approx([ref[("escalar_parcial", "carga_com2_g1")], ref[("escalar_parcial", "carga_com2_g2")]], abs=2e-3)
    assert afc.valores(a, intercepto) == pytest.approx([ref[("escalar_parcial", "intercepto_des1_g1")], ref[("escalar_parcial", "intercepto_des1_g2")]], abs=2e-3)


def test_la_busqueda_libera_lo_mismo_que_senala_lavaan(sav_demo):
    bloques = mg.bloques_invarianza_cb(_grupos_alterados(sav_demo), BLOQUES)
    inv, lib = bloques[0], bloques[1]
    assert [f[0] for f in inv.filas] == ["Configural", "Métrica", "Métrica parcial", "Escalar (con lo liberado antes)", "Escalar parcial", "Estricta (con lo liberado antes)"]
    lecturas = [f[-1] for f in inv.filas]
    assert lecturas[1] == "No se sostiene" and lecturas[2] == "Se sostiene al liberar carga de com2 en compromiso"
    assert lecturas[3] == "No se sostiene" and lecturas[4] == "Se sostiene al liberar punto de partida (intercepto) de des1" and lecturas[5] == "Se sostiene"
    ref = _referencia_parcial()
    assert inv.filas[2][1] == pytest.approx(ref[("metrica_parcial", "chisq")], abs=2e-3) and inv.filas[4][1] == pytest.approx(ref[("escalar_parcial", "chisq")], abs=2e-3)
    # el cambio de cada fila se mide contra el último nivel que se sostuvo
    assert inv.filas[4][6] == pytest.approx(ref[("escalar_parcial", "chisq")] - ref[("metrica_parcial", "chisq")], abs=3e-3) and inv.filas[4][7] == 5
    assert any("invarianza parcial en los niveles métrico y escalar" in n for n in inv.notas)
    assert lib.titulo.startswith("Invarianza parcial") and lib.columnas == ["Paso", "Nivel", "Parámetro liberado", "Mujer", "Hombre", "Baja del chi-cuadrado", "gl", "Sig."]
    assert [f[2] for f in lib.filas] == ["Carga de com2 en compromiso", "Punto de partida (intercepto) de des1"]
    assert ("apunta_metrica", "compromiso =~ com2") in ref and ("apunta_escalar", "des1 ~1") in ref       # la prueba de puntuación de lavaan señala los mismos
    assert lib.filas[0][5] == pytest.approx(ref[("metrica", "chisq")] - ref[("metrica_parcial", "chisq")], abs=3e-3)
    assert lib.filas[0][3] > 1 and lib.filas[0][4] < 0.4 and lib.filas[1][4] - lib.filas[1][3] == pytest.approx(0.9, abs=0.05)


def test_cada_concepto_conserva_dos_preguntas_iguales(sav_demo):
    afc = mg.AFCMultigrupo(BLOQUES, [d.to_numpy(float) for d in _grupos_alterados(sav_demo).values()])
    assert len(afc.candidatos("lam", frozenset())) == 6 and len(afc.candidatos("nu", frozenset())) == 9
    q = next(q for q, (j, _) in enumerate(afc.libres) if afc.items[j] == "com2")
    resto = afc.candidatos("lam", frozenset([("lam", q)]))
    assert len(resto) == 4 and all(afc.factores[afc.libres[k][1]] != "compromiso" for _, k in resto)
    dos = mg.AFCMultigrupo({"a": ["cli1", "cli2"], "b": ["com1", "com3"]}, [d[["cli1", "cli2", "com1", "com3"]].to_numpy(float) for d in _grupos_alterados(sav_demo).values()])
    assert dos.candidatos("lam", frozenset()) == [] and dos.candidatos("nu", frozenset()) == []


def test_invarianza_parcial_por_la_api(cliente, sav_demo, tmp_path):
    df, meta = pyreadstat.read_sav(str(sav_demo))
    h = df["sexo"] == 2
    df.loc[h, "com2"] = 0.35 * df.loc[h, "com2"] + 0.65 * ((df.loc[h, "id"] * 7) % 5 + 1)
    df.loc[h, "des1"] = df.loc[h, "des1"] + 0.9
    ruta = tmp_path / "alterada.sav"
    pyreadstat.write_sav(df, str(ruta), variable_value_labels=meta.variable_value_labels)
    with open(ruta, "rb") as f:
        r = cliente.post("/api/datasets", files={"archivo": ("alterada.sav", f, "application/octet-stream")})
    assert r.status_code == 200, r.text
    s = analizar(cliente, r.json()["id"], "sem", sintaxis=MODELO, estimador="ML", grupo="sexo")
    assert not _avisos(s), _avisos(s)
    inv = bloque(s, "Invarianza de medida entre grupos")
    assert [f[0] for f in inv["filas"]][2] == "Métrica parcial" and len(inv["filas"]) == 6
    lib = bloque(s, "Invarianza parcial")
    assert [f[2] for f in lib["filas"]] == ["Carga de com2 en compromiso", "Punto de partida (intercepto) de des1"]
    titulos = [b.get("titulo") for b in s["bloques"]]
    assert titulos.index(lib["titulo"]) == titulos.index(inv["titulo"]) + 1
    assert any("completa o parcial" in n for n in bloque(s, "Relaciones por grupo")["notas"])


# ---------------------------------------------------------------- medias latentes

def _referencia_medias(caso):
    import csv
    from pathlib import Path
    with open(Path(__file__).parent / "medias_latentes_referencia.csv", encoding="utf-8") as f:
        return {(r["factor"], r["comparacion"], r["que"]): float(r["valor"]) for r in csv.DictReader(f) if r["caso"] == caso}


@pytest.mark.parametrize("grupo", ["sexo", "area"])
def test_las_medias_latentes_reproducen_a_lavaan(grupo, sav_demo):
    df, _ = pyreadstat.read_sav(str(sav_demo))
    items = [i for inds in BLOQUES.values() for i in inds]
    afc = mg.AFCMultigrupo(BLOQUES, [df.loc[df[grupo] == v, items].to_numpy(float) for v in sorted(df[grupo].unique())])
    medias = afc.medias_latentes(afc.ajustar("escalar"))
    ref = _referencia_medias(grupo)
    assert len(medias) == 3 * (1 if grupo == "sexo" else 3)
    for m in medias:
        clave = (m["factor"], f"{m['b'] + 1}-{m['a'] + 1}")
        assert m["dif"] == pytest.approx(ref[(*clave, "dif")], abs=1e-4), clave
        assert m["ee"] == pytest.approx(ref[(*clave, "ee")], abs=1e-4), clave
        va, vb = ref[(m["factor"], str(m["a"] + 1), "varianza")], ref[(m["factor"], str(m["b"] + 1), "varianza")]
        na, nb = afc.n[m["a"]], afc.n[m["b"]]
        assert m["d"] == pytest.approx(ref[(*clave, "dif")] / np.sqrt((na * va + nb * vb) / (na + nb)), abs=1e-3), clave


def test_las_medias_latentes_con_invarianza_parcial_reproducen_a_lavaan(sav_demo):
    grupos = _grupos_alterados(sav_demo)
    bloques = mg.bloques_invarianza_cb(grupos, BLOQUES)
    tabla = next(b for b in bloques if b.titulo.startswith("Medias latentes"))
    ref = _referencia_medias("parcial")
    assert [f[1] for f in tabla.filas] == ["Hombre − Mujer"] * 3
    for f in tabla.filas:
        assert f[2] == pytest.approx(ref[(f[0], "2-1", "dif")], abs=6e-4) and f[3] == pytest.approx(ref[(f[0], "2-1", "ee")], abs=6e-4)      # la tabla redondea a 3 decimales
    assert any("escalar parcial" in n for n in tabla.notas)
    # el orden: invarianza, lo liberado, medias latentes, cargas
    assert [b.titulo.split(":")[0].split(" (")[0] for b in bloques] == ["Invarianza de medida entre grupos", "Invarianza parcial", "Medias latentes", "Cargas estandarizadas por grupo"]


def test_medias_latentes_en_la_api_y_sin_invarianza_escalar(cliente, ds_id, sav_demo):
    s = analizar(cliente, ds_id, "sem", sintaxis=MODELO, estimador="ML", grupo="sexo")
    t = bloque(s, "Medias latentes")
    assert t["columnas"] == ["Constructo", "Comparación", "Diferencia", "Error típ.", "z", "Sig.", "IC 95 %", "Diferencia estandarizada (d)", "Tamaño"]
    des = next(f for f in t["filas"] if f[0] == "desempeno")
    assert des[1] == "Hombre − Mujer" and des[2] == pytest.approx(-0.158, abs=1e-3) and des[3] == pytest.approx(0.080, abs=1e-3) and des[8] == "Pequeña"
    assert any("desempeno es más bajo en Hombre que en Mujer" in n for n in t["notas"])
    # si la invarianza escalar no se alcanza (ni parcial), no hay comparación de promedios y se dice por qué
    df, _ = pyreadstat.read_sav(str(sav_demo))
    h = df["sexo"] == 2
    for v, salto in (("cli1", 2.0), ("cli2", -2.0)):      # dos de los tres puntos de partida de clima se mueven en sentidos opuestos: no quedan dos iguales
        df.loc[h, v] = df.loc[h, v] + salto
    items = [i for inds in BLOQUES.values() for i in inds]
    bloques = mg.bloques_invarianza_cb({"Mujer": df.loc[~h, items].reset_index(drop=True), "Hombre": df.loc[h, items].reset_index(drop=True)}, BLOQUES)
    assert not any(getattr(b, "titulo", "").startswith("Medias latentes") for b in bloques)
    assert any(b.tipo == "texto" and "No se comparan los promedios" in b.texto for b in bloques)
    assert any("Se buscó la invarianza escalar parcial y no se alcanzó" in n for n in bloques[0].notas)
