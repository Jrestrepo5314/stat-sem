"""Rutas HTTP: datasets, filas, variables, exportación y análisis."""
from __future__ import annotations

import inspect
import tempfile
from pathlib import Path
from typing import Any

import httpx
import pandas as pd
from fastapi import APIRouter, Header, HTTPException, Query, UploadFile
from fastapi.responses import HTMLResponse, Response
from pydantic import BaseModel

from .almacen import almacen
from . import edicion as ed
from . import suscriptores as sus
from . import diccionario as dic
from .analisis import CALCULADORAS, PROCEDIMIENTOS
from .io_datos import a_json_seguro, escribir_csv, escribir_sav, leer_archivo
from .modelos import EdicionCelda, PaginaFilas, ResumenDataset, Salida, Variable, BloqueTexto

router = APIRouter(prefix="/api")


# Cada navegador manda su identificador en X-Cliente; solo ve sus propios conjuntos de datos.
Cliente = Header(default="anon", alias="X-Cliente")
MAX_BYTES = 100 * 1024 * 1024


def _ds(id: str, cliente: str):
    try:
        return almacen.obtener(id, cliente)
    except KeyError:
        raise HTTPException(404, "Dataset no encontrado")


@router.get("/datasets", response_model=list[ResumenDataset])
def listar(cliente: str = Cliente):
    return almacen.listar(cliente)


@router.post("/datasets", response_model=ResumenDataset)
async def subir(archivo: UploadFile, cliente: str = Cliente):
    sufijo = Path(archivo.filename or "datos.csv").suffix.lower()
    if sufijo not in (".sav", ".csv", ".txt", ".xlsx", ".xls"):
        raise HTTPException(400, f"Formato no soportado: {sufijo}")
    contenido = await archivo.read()
    if len(contenido) > MAX_BYTES:
        raise HTTPException(413, "El archivo supera los 100 MB")
    with tempfile.NamedTemporaryFile(suffix=sufijo, delete=False) as tmp:
        tmp.write(contenido)
        ruta = Path(tmp.name)
    try:
        df, variables = leer_archivo(ruta)
    except Exception as e:
        raise HTTPException(400, f"No se pudo leer el archivo: {e}")
    finally:
        ruta.unlink(missing_ok=True)
    ds = almacen.crear(archivo.filename or "datos", df, variables, cliente)
    return ds.resumen()


class ImportarURL(BaseModel):
    url: str


# Solo se descargan datos de sitios propios o de repositorios conocidos: el servidor
# no debe convertirse en un descargador genérico.
HOSTS_PERMITIDOS = {
    "sem.jarestrepo.com", "estadistica.jarestrepo.com", "tutor.jarestrepo.com", "jarestrepo.com",
    "localhost", "127.0.0.1", "zenodo.org", "raw.githubusercontent.com",
}


@router.post("/datasets/importar", response_model=ResumenDataset)
def importar(cuerpo: ImportarURL, cliente: str = Cliente):
    """Abre un archivo de datos por URL (lo usa el tutor del libro con sus conjuntos de datos)."""
    from urllib.parse import urlparse

    u = urlparse(cuerpo.url)
    if u.scheme not in ("http", "https") or u.hostname not in HOSTS_PERMITIDOS:
        raise HTTPException(400, "Solo se pueden abrir datos desde los sitios del autor o de Zenodo")
    nombre = Path(u.path).name or "datos.csv"
    sufijo = Path(nombre).suffix.lower()
    if sufijo not in (".sav", ".csv", ".txt", ".xlsx", ".xls"):
        raise HTTPException(400, f"Formato no soportado: {sufijo}")
    try:
        with httpx.Client(follow_redirects=True, timeout=30) as h:
            r = h.get(cuerpo.url)
            r.raise_for_status()
            contenido = r.content
    except httpx.HTTPError as e:
        raise HTTPException(502, f"No se pudo descargar el archivo: {e}")
    if len(contenido) > MAX_BYTES:
        raise HTTPException(413, "El archivo supera los 100 MB")
    with tempfile.NamedTemporaryFile(suffix=sufijo, delete=False) as tmp:
        tmp.write(contenido)
        ruta = Path(tmp.name)
    try:
        df, variables = leer_archivo(ruta)
    except Exception as e:
        raise HTTPException(400, f"No se pudo leer el archivo: {e}")
    finally:
        ruta.unlink(missing_ok=True)
    return almacen.crear(nombre, df, variables, cliente).resumen()


# ---------------------------------------------------------------------------
# Datos de ejemplo con un clic. La encuesta de demostración existía desde el
# principio (backend/data/ejemplos), pero solo la usaban las pruebas: el
# estudiante llegaba a una pantalla vacía sin nada que abrir.
# ---------------------------------------------------------------------------
CARPETA_EJEMPLOS = Path(__file__).resolve().parent.parent / "data" / "ejemplos"

EJEMPLOS = {
    "encuesta_demo": {
        "archivo": "encuesta_demo.sav",
        "titulo": "Encuesta de clima laboral",
        "descripcion": "400 empleados; tres constructos con tres ítems cada uno "
                       "(clima, compromiso y desempeño) más sexo, área, antigüedad y salario.",
        # El modelo con el que se generaron los datos: sirve de ejemplo guiado.
        "modelo": "clima =~ cli1 + cli2 + cli3\n"
                  "compromiso =~ com1 + com2 + com3\n"
                  "desempeno =~ des1 + des2 + des3\n"
                  "compromiso ~ clima\n"
                  "desempeno ~ compromiso",
    },
    "gar03": {
        "archivo": "GAR03_datos_practica.sav",
        "titulo": "Taller GAR-03: 120 mipymes",
        "descripcion": "120 empresas: sector, tamaño, ventas en línea, años, empleados, ventas, madurez digital, "
                       "satisfacción de los clientes y acceso a crédito. Base de práctica del taller de análisis de datos.",
        "modelo": "",
    },
}


@router.get("/ejemplos")
def listar_ejemplos():
    """Conjuntos de datos de ejemplo que trae la aplicación, con su modelo SEM sugerido."""
    return [{"clave": k, **{c: v for c, v in e.items() if c != "archivo"}} for k, e in EJEMPLOS.items()]


@router.post("/datasets/ejemplo/{clave}", response_model=ResumenDataset)
def abrir_ejemplo(clave: str, cliente: str = Cliente):
    """Abre uno de los conjuntos de ejemplo como un dataset nuevo del cliente."""
    e = EJEMPLOS.get(clave)
    if not e:
        raise HTTPException(404, f"No hay un ejemplo llamado {clave}")
    ruta = CARPETA_EJEMPLOS / e["archivo"]
    if not ruta.exists():
        raise HTTPException(500, f"Falta el archivo de ejemplo {e['archivo']}")
    df, variables = leer_archivo(ruta)
    return almacen.crear(e["archivo"], df, variables, cliente).resumen()


@router.post("/datasets/nuevo", response_model=ResumenDataset)
def nuevo(nombre: str = "Sin título", filas: int = 0, cliente: str = Cliente):
    df = pd.DataFrame(index=range(filas))
    return almacen.crear(nombre, df, [], cliente).resumen()


@router.get("/datasets/{id}")
def detalle(id: str, cliente: str = Cliente) -> dict[str, Any]:
    ds = _ds(id, cliente)
    return {"resumen": ds.resumen(), "variables": ds.variables, "peso": getattr(ds, "peso", None)}


@router.get("/datasets/{id}/diagnostico")
def diagnostico(id: str, cliente: str = Cliente) -> dict[str, Any]:
    """Lo que el asistente del SEM revisa antes de estimar: por cada variable numérica, cuántos
    casos válidos y perdidos tiene, cuántos valores distintos y su desviación típica. Así el
    estudiante se entera de un ítem constante o lleno de vacíos antes de que falle el estimador."""
    ds = _ds(id, cliente)
    numericas = [v.nombre for v in ds.variables if v.tipo == "numerica" and v.nombre in ds.df.columns]
    df = ds.perdidos_como_nan(numericas) if numericas else ds.df[[]]
    out: dict[str, Any] = {}
    for nombre in numericas:
        s = pd.to_numeric(df[nombre], errors="coerce")
        validos = int(s.notna().sum())
        de = float(s.std()) if validos > 1 else None
        out[nombre] = {
            "validos": validos,
            "perdidos": int(len(s) - validos),
            "distintos": int(s.nunique(dropna=True)),
            "minimo": float(s.min()) if validos else None,
            "maximo": float(s.max()) if validos else None,
            "desviacion": de if de is not None and de == de else None,
        }
    return {"n": int(len(ds.df)), "variables": out}


@router.get("/datasets/{id}/diccionario")
def descargar_diccionario(id: str, cliente: str = Cliente, cliente_q: str | None = Query(default=None, alias="cliente")):
    """La plantilla de Excel del diccionario de datos, con las variables ya escritas."""
    ds = _ds(id, cliente_q or cliente)       # la descarga no puede mandar cabeceras: el cliente va en la URL
    base = Path(ds.nombre).stem or "datos"
    return Response(dic.plantilla(ds.variables),
                    media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                    headers={"Content-Disposition": f'attachment; filename="diccionario_{dic.nombre_archivo(base)}.xlsx"'})


@router.post("/datasets/{id}/diccionario")
async def subir_diccionario(id: str, archivo: UploadFile, cliente: str = Cliente) -> dict[str, Any]:
    """Aplica el diccionario que el estudiante llenó: enunciados, etiquetas de valor, perdidos y medida."""
    ds = _ds(id, cliente)
    contenido = await archivo.read()
    if len(contenido) > 10 * 1024 * 1024:
        raise HTTPException(413, "El diccionario supera los 10 MB")
    try:
        tabla = dic.leer_tabla(contenido, archivo.filename or "diccionario.xlsx")
        resultado = dic.aplicar(ds.variables, tabla)
    except ValueError as e:
        raise HTTPException(400, str(e))
    except Exception as e:
        raise HTTPException(400, f"No se pudo leer el diccionario: {e}")
    almacen.guardar(ds)
    return resultado


@router.get("/datasets/{id}/texto_a_numero")
def candidatas_texto(id: str, cliente: str = Cliente) -> list[dict[str, Any]]:
    """Variables escritas con palabras («De acuerdo») que conviene pasar a números."""
    ds = _ds(id, cliente)
    return dic.candidatas(ds.df, ds.variables)


class Recodificacion(BaseModel):
    variable: str
    mapa: dict[str, float | None]


@router.post("/datasets/{id}/texto_a_numero")
def recodificar_texto(id: str, cambios: list[Recodificacion], cliente: str = Cliente) -> dict[str, Any]:
    ds = _ds(id, cliente)
    hechas = []
    for c in cambios:
        try:
            v = ds.variable(c.variable)
        except KeyError:
            raise HTTPException(404, f"No existe la variable {c.variable}")
        if v.tipo != "texto":
            raise HTTPException(400, f"{c.variable} ya es numérica")
        try:
            casos = dic.recodificar(ds.df, v, c.mapa)
        except ValueError as e:
            raise HTTPException(400, f"{c.variable}: {e}")
        hechas.append({"variable": c.variable, "casos": casos})
    almacen.guardar(ds)
    return {"convertidas": hechas}


@router.delete("/datasets/{id}")
def borrar(id: str, cliente: str = Cliente):
    _ds(id, cliente)
    almacen.borrar(id)
    return {"ok": True}


@router.get("/datasets/{id}/filas", response_model=PaginaFilas)
def filas(id: str, inicio: int = 0, n: int = 200, cliente: str = Cliente):
    ds = _ds(id, cliente)
    bloque = ds.df.iloc[inicio: inicio + n]
    return PaginaFilas(total=len(ds.df), inicio=inicio,
                       filas=[[a_json_seguro(x) for x in fila] for fila in bloque.itertuples(index=False)])


@router.put("/datasets/{id}/celda")
def editar_celda(id: str, ed: EdicionCelda, cliente: str = Cliente):
    ds = _ds(id, cliente)
    if ed.variable not in ds.df.columns:
        raise HTTPException(400, "Variable inexistente")
    if ed.fila >= len(ds.df):
        # escribir por debajo del final añade filas vacías, como en SPSS
        ds.df = ds.df.reindex(range(ed.fila + 1))
    v = ds.variable(ed.variable)
    valor = ed.valor
    if v.tipo == "numerica":
        if valor in ("", None):
            valor = float("nan")
        else:
            try:
                valor = float(str(valor).replace(",", "."))
            except ValueError:
                raise HTTPException(400, "La variable es numérica")
        if not pd.api.types.is_float_dtype(ds.df[ed.variable]):
            ds.df[ed.variable] = ds.df[ed.variable].astype(float)
    ds.df.iat[ed.fila, ds.df.columns.get_loc(ed.variable)] = valor
    almacen.guardar(ds)
    return {"ok": True, "n_filas": len(ds.df)}


@router.put("/datasets/{id}/variables")
def guardar_variables(id: str, variables: list[Variable], cliente: str = Cliente):
    """Reemplaza la Vista de Variables completa; renombra, añade y quita columnas según haga falta."""
    ds = _ds(id, cliente)
    nombres = [v.nombre for v in variables]
    if len(set(nombres)) != len(nombres):
        raise HTTPException(400, "Hay nombres de variable repetidos")
    viejos = [v.nombre for v in ds.variables]
    # renombrados por posición: el frontend manda la lista en el mismo orden
    renombres = {vo: vn for vo, vn in zip(viejos, nombres) if vo != vn and vo in ds.df.columns}
    ds.df = ds.df.rename(columns=renombres)
    for v in variables:
        if v.nombre not in ds.df.columns:
            ds.df[v.nombre] = float("nan") if v.tipo == "numerica" else None
        elif v.tipo == "texto" and pd.api.types.is_numeric_dtype(ds.df[v.nombre]):
            ds.df[v.nombre] = ds.df[v.nombre].astype(object).where(ds.df[v.nombre].notna(), None)
        elif v.tipo == "numerica" and not pd.api.types.is_numeric_dtype(ds.df[v.nombre]):
            ds.df[v.nombre] = pd.to_numeric(ds.df[v.nombre], errors="coerce")
    sobrantes = [c for c in ds.df.columns if c not in nombres]
    ds.df = ds.df.drop(columns=sobrantes)[nombres]
    ds.variables = variables
    almacen.guardar(ds)
    return {"ok": True}


@router.post("/datasets/{id}/filas/insertar")
def insertar_fila(id: str, posicion: int, cliente: str = Cliente):
    ds = _ds(id, cliente)
    vacia = pd.DataFrame([[float("nan")] * len(ds.df.columns)], columns=ds.df.columns)
    ds.df = pd.concat([ds.df.iloc[:posicion], vacia, ds.df.iloc[posicion:]], ignore_index=True)
    almacen.guardar(ds)
    return {"ok": True, "n_filas": len(ds.df)}


@router.delete("/datasets/{id}/filas/{posicion}")
def borrar_fila(id: str, posicion: int, cliente: str = Cliente):
    ds = _ds(id, cliente)
    ds.df = ds.df.drop(index=ds.df.index[posicion]).reset_index(drop=True)
    almacen.guardar(ds)
    return {"ok": True, "n_filas": len(ds.df)}


def _descarga(nombre: str) -> str:
    """Cabecera de descarga que admite tildes y eñes en el nombre del archivo (RFC 5987), con un nombre ASCII de respaldo."""
    from unicodedata import normalize
    from urllib.parse import quote
    plano = normalize("NFKD", nombre).encode("ascii", "ignore").decode() or "datos"
    plano = plano.replace('"', "").replace("\\", "")
    return f"attachment; filename=\"{plano}\"; filename*=UTF-8''{quote(nombre)}"


@router.get("/datasets/{id}/exportar")
def exportar(id: str, formato: str = "sav", cliente: str = Cliente,
             cliente_q: str | None = Query(default=None, alias="cliente")):
    # la descarga abre una pestaña nueva y no puede mandar cabeceras: el cliente va en la URL
    ds = _ds(id, cliente_q or cliente)
    base = Path(ds.nombre).stem or "datos"
    if formato == "csv":
        return Response(escribir_csv(ds.df), media_type="text/csv",
                        headers={"Content-Disposition": _descarga(f"{base}.csv")})
    with tempfile.NamedTemporaryFile(suffix=".sav", delete=False) as tmp:
        ruta = Path(tmp.name)
    try:
        escribir_sav(ds.df, ds.variables, ruta)
        datos = ruta.read_bytes()
    except Exception as e:
        raise HTTPException(400, f"No se pudo escribir el .sav: {e}")
    finally:
        ruta.unlink(missing_ok=True)
    return Response(datos, media_type="application/octet-stream",
                    headers={"Content-Disposition": _descarga(f"{base}.sav")})


@router.post("/datasets/{id}/analisis/{procedimiento}", response_model=Salida)
def analizar(id: str, procedimiento: str, parametros: dict[str, Any], cliente: str = Cliente):
    ds = _ds(id, cliente)
    fn = PROCEDIMIENTOS.get(procedimiento)
    if fn is None:
        raise HTTPException(404, f"Procedimiento desconocido: {procedimiento}")
    if not ed.permitido(procedimiento):
        raise HTTPException(403, ed.mensaje_bloqueo(procedimiento))
    permitidos = set(inspect.signature(fn).parameters) - {"ds"}
    extra = set(parametros) - permitidos
    if extra:
        raise HTTPException(400, f"Parámetros no reconocidos: {', '.join(sorted(extra))}")
    try:
        peso = getattr(ds, "peso", None)
        if peso and peso in ds.df.columns:
            if str(parametros.get("guardar_como") or "").strip():
                raise HTTPException(400, "Con la base ponderada no se puede guardar una variable nueva: quite la ponderación (Datos → Ponderar casos), guarde el conglomerado y vuelva a ponderar.")
            from .transformar import base_ponderada
            copia, nota = base_ponderada(ds)
            salida = fn(copia, **parametros)
            salida.bloques.insert(0, BloqueTexto(texto=nota, nivel="aviso"))
            return salida
        salida = fn(ds, **parametros)
        if str(parametros.get("guardar_como") or "").strip():      # el análisis añadió una variable a la base
            almacen.guardar(ds)
        return salida
    except HTTPException:
        raise
    except (KeyError, ValueError, TypeError) as e:
        raise HTTPException(400, f"No se pudo ejecutar el análisis: {e}")


@router.post("/calculadoras/{procedimiento}", response_model=Salida)
def calcular(procedimiento: str, parametros: dict[str, Any], cliente: str = Cliente):
    """Bayes y Montecarlo: análisis que no necesitan una base de datos abierta."""
    fn = CALCULADORAS.get(procedimiento)
    if fn is None:
        raise HTTPException(404, f"Calculadora desconocida: {procedimiento}")
    if not ed.permitido(procedimiento):
        raise HTTPException(403, ed.mensaje_bloqueo(procedimiento))
    extra = set(parametros) - set(inspect.signature(fn).parameters)
    if extra:
        raise HTTPException(400, f"Parámetros no reconocidos: {', '.join(sorted(extra))}")
    try:
        return fn(**parametros)
    except (KeyError, ValueError, TypeError) as e:
        raise HTTPException(400, f"No se pudo ejecutar el cálculo: {e}")


@router.post("/datasets/{id}/transformar/{accion}")
def transformar(id: str, accion: str, parametros: dict[str, Any], cliente: str = Cliente) -> dict[str, Any]:
    """Calcular variable, recodificar y ordenar cambian la base; seleccionar casos crea una base nueva con el filtro."""
    from . import transformar as tr
    ds = _ds(id, cliente)
    acciones = {"calcular_variable": tr.calcular_variable, "recodificar": tr.recodificar, "ordenar_casos": tr.ordenar_casos, "seleccionar_casos": tr.seleccionar_casos,
                "agregar": tr.agregar, "fundir": tr.fundir, "ponderar_casos": tr.ponderar_casos}
    fn = acciones.get(accion)
    if fn is None:
        raise HTTPException(404, f"Transformación desconocida: {accion}")
    if not ed.permitido(accion):
        raise HTTPException(403, ed.mensaje_bloqueo(accion))
    base = ds.nombre.rsplit(".", 1)[0]
    if accion == "fundir":      # la otra base llega por su identificador y debe ser del mismo usuario
        parametros = dict(parametros)
        parametros["otra"] = _ds(str(parametros.pop("otra_base", "")), cliente)
    extra = set(parametros) - (set(inspect.signature(fn).parameters) - {"ds"})
    if extra:
        raise HTTPException(400, f"Parámetros no reconocidos: {', '.join(sorted(extra))}")
    try:
        if accion in ("agregar", "fundir"):
            salida, df_nuevo, vars_nuevas = fn(ds, **parametros)
            nuevo = almacen.crear(f"{base} ({'agregado' if accion == 'agregar' else 'fundido'}).sav", df_nuevo, vars_nuevas, cliente)
            return {"salida": salida, "dataset_id": nuevo.id}
        if accion == "seleccionar_casos":
            salida, sub = fn(ds, **parametros)
            nuevo = almacen.crear(f"{base} (filtrado).sav", sub, [v.model_copy(deep=True) for v in ds.variables], cliente)
            return {"salida": salida, "dataset_id": nuevo.id}
        salida = fn(ds, **parametros)
    except (KeyError, ValueError, TypeError) as e:
        raise HTTPException(400, f"No se pudo hacer la transformación: {e}")
    almacen.guardar(ds)
    return {"salida": salida, "dataset_id": ds.id}


# ---------------------------------------------------------------- edición, registro y baja
@router.get("/edicion")
def edicion():
    """Edición que corre (libre o institucional), si pide registro, qué procedimientos ofrece y cómo donar."""
    return ed.resumen()


class Registro(BaseModel):
    correo: str
    nombre: str = ""
    acepta: bool = False


@router.post("/registro")
def registro(datos: Registro, cliente: str = Cliente):
    """Registro de la edición libre: correo y autorización de datos (incluye el boletín)."""
    if not ed.resumen()["registro"]:
        return {"ok": True}
    try:
        return sus.registrar(datos.correo, datos.nombre, datos.acepta, cliente)
    except ValueError as e:
        raise HTTPException(400, str(e))


@router.get("/autorizacion")
def autorizacion():
    return {"version": sus.VERSION_AUTORIZACION, "texto": sus.TEXTO_AUTORIZACION}


@router.get("/baja", response_class=HTMLResponse)
def baja(correo: str = Query(...), firma: str = Query(...)):
    """Enlace de cada correo del boletín: da de baja sin pedir cuenta ni clave."""
    try:
        ok = sus.dar_de_baja(correo, firma)
    except ValueError:
        ok = False
    texto = ("Listo: su correo se dio de baja y no recibirá más el boletín." if ok
             else "El enlace no es válido. Escríbanos a jrestrepo@tdea.edu.co y lo damos de baja a mano.")
    return f"<!doctype html><meta charset='utf-8'><title>Baja del boletín</title><body style='font-family:sans-serif;max-width:560px;margin:60px auto;line-height:1.5'><h2>Estadística · SEM</h2><p>{texto}</p></body>"
