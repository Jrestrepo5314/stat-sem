"""El diccionario de datos: la plantilla de Excel, su carga, y las respuestas de texto a números."""
import io

import pandas as pd
from openpyxl import load_workbook


def _subir_csv(cliente, texto: str, nombre="encuesta.csv") -> str:
    r = cliente.post("/api/datasets", files={"archivo": (nombre, texto.encode("utf-8"), "text/csv")})
    assert r.status_code == 200, r.text
    return r.json()["id"]


CSV = ("cli1,cli2,edad,opinion,ciudad\n4,5,30,De acuerdo,Medellin\n2,1,41,En desacuerdo,Lima\n"
       "5,5,28,Totalmente de acuerdo,Lima\n3,,35,No responde,Cali\n1,2,50,Totalmente en desacuerdo,Medellin\n")


def test_plantilla_trae_las_variables_y_lo_que_ya_se_sabe(cliente):
    id = cliente.post("/api/datasets/ejemplo/encuesta_demo").json()["id"]
    r = cliente.get(f"/api/datasets/{id}/diccionario")
    assert r.status_code == 200 and "spreadsheetml" in r.headers["content-type"]
    wb = load_workbook(io.BytesIO(r.content))
    filas = list(wb["Diccionario"].iter_rows(values_only=True))
    assert list(filas[0]) == ["variable", "enunciado", "valores", "perdidos", "medida"]
    assert len(filas) == 16
    sexo = next(f for f in filas if f[0] == "sexo")
    assert sexo[2] == "1 = Mujer; 2 = Hombre" and sexo[4] == "nominal"
    assert next(f for f in filas if f[0] == "satisfaccion")[3] == "9"
    assert "Cómo llenarlo" in wb.sheetnames


def test_subir_el_diccionario_pone_enunciados_valores_perdidos_y_medida(cliente):
    id = _subir_csv(cliente, CSV)
    dic = pd.DataFrame({
        "Variable": ["cli1", "CLI2", "edad", "no_existe", "ciudad"],
        "Enunciado": ["Mi jefe me apoya", "Tengo los recursos", "Edad en años", "x", ""],
        "Valores": ["1 = Nunca; 5 = Siempre", "1: Nunca\n5: Siempre", "", "", "esto no es una lista"],
        "Perdidos": ["9", "", "", "", ""],
        "Medida": ["ordinal", "Ordinal", "escala", "", "categorica"],
    })
    buf = io.BytesIO()
    dic.to_excel(buf, index=False)
    r = cliente.post(f"/api/datasets/{id}/diccionario", files={"archivo": ("dic.xlsx", buf.getvalue(), "application/octet-stream")})
    assert r.status_code == 200, r.text
    res = r.json()
    assert res["actualizadas"] == ["cli1", "cli2", "edad"]
    assert res["no_encontradas"] == ["no_existe"]
    assert len(res["avisos"]) == 2                        # valores ilegibles y medida desconocida, en ciudad
    assert "opinion" in res["sin_enunciado"] and "cli1" not in res["sin_enunciado"]
    vs = {v["nombre"]: v for v in cliente.get(f"/api/datasets/{id}").json()["variables"]}
    assert vs["cli1"]["etiqueta"] == "Mi jefe me apoya"
    assert vs["cli1"]["etiquetas_valores"] == {"1": "Nunca", "5": "Siempre"}
    assert vs["cli1"]["perdidos"] == [9.0] and vs["cli1"]["medida"] == "ordinal"
    assert vs["cli2"]["etiquetas_valores"] == {"1": "Nunca", "5": "Siempre"}     # nombre sin distinguir mayúsculas; valores uno por línea
    assert vs["edad"]["medida"] == "escala"


def test_diccionario_sin_columna_variable_se_rechaza_con_explicacion(cliente):
    id = _subir_csv(cliente, CSV)
    r = cliente.post(f"/api/datasets/{id}/diccionario", files={"archivo": ("dic.csv", "pregunta,texto\ncli1,hola\n".encode(), "text/csv")})
    assert r.status_code == 400 and "variable" in r.json()["detail"]


def test_respuestas_de_texto_se_proponen_y_se_convierten_en_numeros(cliente):
    id = _subir_csv(cliente, CSV)
    porv = {c["variable"]: c for c in cliente.get(f"/api/datasets/{id}/texto_a_numero").json()}
    assert set(porv) == {"opinion", "ciudad"}
    op = porv["opinion"]
    assert op["reconocida"] is True
    numeros = {r["texto"]: r["numero"] for r in op["respuestas"]}
    assert numeros == {"De acuerdo": 4, "En desacuerdo": 2, "Totalmente de acuerdo": 5, "Totalmente en desacuerdo": 1, "No responde": None}
    assert next(r for r in op["respuestas"] if r["texto"] == "No responde")["sin_respuesta"] is True
    assert porv["ciudad"]["reconocida"] is False

    r = cliente.post(f"/api/datasets/{id}/texto_a_numero", json=[{"variable": "opinion", "mapa": numeros}])
    assert r.status_code == 200, r.text
    assert r.json()["convertidas"] == [{"variable": "opinion", "casos": 4}]
    v = next(x for x in cliente.get(f"/api/datasets/{id}").json()["variables"] if x["nombre"] == "opinion")
    assert v["tipo"] == "numerica" and v["medida"] == "ordinal"
    assert v["etiquetas_valores"] == {"1": "Totalmente en desacuerdo", "2": "En desacuerdo", "4": "De acuerdo", "5": "Totalmente de acuerdo"}
    filas = cliente.get(f"/api/datasets/{id}/filas?inicio=0&n=10").json()["filas"]
    assert [f[3] for f in filas] == [4, 2, 5, None, 1]
    # ya no es candidata, y entra al diagnóstico del SEM como cualquier numérica
    assert "opinion" not in {c["variable"] for c in cliente.get(f"/api/datasets/{id}/texto_a_numero").json()}
    assert cliente.get(f"/api/datasets/{id}/diagnostico").json()["variables"]["opinion"]["perdidos"] == 1


def test_dos_respuestas_no_pueden_llevar_el_mismo_numero(cliente):
    id = _subir_csv(cliente, CSV)
    r = cliente.post(f"/api/datasets/{id}/texto_a_numero", json=[{"variable": "ciudad", "mapa": {"Medellin": 1, "Lima": 1, "Cali": 2}}])
    assert r.status_code == 400 and "mismo número" in r.json()["detail"]
