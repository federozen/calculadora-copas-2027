"""Liga y Copas 2027. Ejecutar con python -m streamlit run app.py."""

from datetime import datetime
import json
import os
from pathlib import Path
from urllib.request import Request, urlopen

from fuente import ARG, ARCHIVO as MARCADORES, cargar
from jornada import Monitor, integrar, vista_dia
from sincronizar import aplicar

import streamlit as st
from streamlit.components.v1 import declare_component

BASE = Path(__file__).resolve().parent
ARCHIVO = BASE / "datos_2027.json"
LECTOR = BASE / "lector"

st.set_page_config(
    page_title="Liga y Copas 2027", page_icon="⚽", layout="wide", initial_sidebar_state="collapsed"
)
st.html("""<style>
[data-testid="stMainBlockContainer"] {padding:0 0 1rem; max-width:none}
[data-testid="stHeader"] {background:transparent; height:0}
[data-testid="stAppViewContainer"], [data-testid="stApp"] {background:#f6f7f4}
[data-testid="stMainBlockContainer"] [data-testid="stVerticalBlock"] {gap:0}
</style>""")
lector = declare_component("liga_y_copas_2027", path=str(LECTOR))


def leer():
    """Lee el corte editorial. Las predicciones personales viven en el navegador."""
    data = json.loads(ARCHIVO.read_text(encoding="utf-8"))
    if (
        data.get("anio") != 2027
        or data.get("version") != 1
        or data.get("ejemplo") is not False
        or data.get("historico")
    ):
        raise ValueError("Se necesita el corte activo de 2027.")
    liga, sim = data["liga"], data["simulador"]
    equipos = set(liga["equipos"])
    if (
        sim.get("anio") != 2027
        or sim.get("version") != 1
        or len(equipos) != 30
        or len(liga["partidos"]) != 450
        or set(sim["base"]) != equipos
        or len(sim["fechas"]) != 30
    ):
        raise ValueError("Revisá las fechas y los clubes del simulador.")
    if data.get("cuadros") and data["cuadros"].get("anio") != 2027:
        raise ValueError("Las actas deben corresponder a 2027.")
    return data


URL_CORTE = (
    "https://raw.githubusercontent.com/federozen/calculadora-copas-2027/main/marcadores_2027.json"
)


@st.cache_data(ttl=120, show_spinner=False, max_entries=1)
def remoto():
    """Recupera los cambios de la rama principal incluso si se demoró la sincronización local."""
    try:
        with urlopen(Request(URL_CORTE, headers={"Accept": "application/json"}), timeout=4) as r:
            d = json.loads(r.read(2_000_000))
        if d.get("version") == 1 and d.get("anio") == 2027 and isinstance(d.get("partidos"), dict):
            return d
    except (ValueError, TypeError, AttributeError, OSError):
        pass
    return None


@st.cache_data(ttl=300, show_spinner=False, max_entries=1)
def ultima_ejecucion():
    """Hora de la última tarea correcta, aunque el archivo no haya cambiado."""
    url = (
        "https://api.github.com/repos/federozen/calculadora-copas-2027/actions/"
        "workflows/resultados.yml/runs?branch=main&status=success&per_page=1"
    )
    try:
        with urlopen(
            Request(
                url, headers={"Accept": "application/vnd.github+json", "User-Agent": "LigaCopas2027"}
            ),
            timeout=3,
        ) as r:
            item = json.loads(r.read(180_000))["workflow_runs"][0]
        if item["conclusion"] == "success":
            return datetime.fromisoformat(item["updated_at"].replace("Z", "+00:00")).astimezone(ARG)
    except (OSError, ValueError, TypeError, KeyError, IndexError, AttributeError):
        pass
    return None


@st.cache_resource(show_spinner=False)
def monitor():
    return Monitor()


def con_marcadores(base):
    if os.getenv("LPF_AUTO", "1") == "0":
        base["estadoFuente"] = "Modo editorial. Sólo se utiliza la carga de la redacción."
        return base
    candidatos = [st.session_state.get("ultimo_corte"), remoto()]
    try:
        candidatos.append(cargar(MARCADORES))
    except (ValueError, OSError, TypeError, AttributeError):
        pass
    ordenados = sorted(
        (c for c in candidatos if c and c.get("guardado")),
        key=lambda c: str(c["guardado"]),
        reverse=True,
    )
    estado = monitor().leer()
    for corte in ordenados:
        try:
            ahora = datetime.now(ARG)
            ampliado = integrar(corte, estado, ahora)
            d = aplicar(base, ampliado)
            d["jornada"] = vista_dia(d, ampliado, estado, ahora)
            ejecucion = ultima_ejecucion()
            d["estadoFuente"] = (
                "GitHub tiene programada la consulta de ESPN cada 15 minutos con la app cerrada o abierta. "
                "GitHub puede demorarla. El archivo se guarda ante novedades y en el control diario."
            )
            if ejecucion:
                d[
                    "estadoFuente"
                ] += f" Última ejecución correcta en la nube el {ejecucion:%d/%m a las %H:%M} (hora argentina)."
                if (ahora - ejecucion).total_seconds() > 3600:
                    d["estadoFuente"] += " Pasó más de una hora desde esa ejecución."
            if (ahora - datetime.fromisoformat(corte["guardado"])).total_seconds() > 36 * 3600:
                d["estadoFuente"] += " Atención, el último guardado tiene más de 36 horas."
            d["estadoFuente"] += (
                " El segundo control corre en Streamlit mientras el servidor esté activo, "
                "incluso sin lectores. Durante la temporada revisa cada minuto con actividad y "
                "cada cinco minutos en reposo. Los parciales sólo se utilizan en En vivo."
            )
            st.session_state.ultimo_corte = corte
            return d
        except (ValueError, KeyError, IndexError, TypeError, AttributeError):
            continue
    base["estadoFuente"] = "No se pudo leer el corte automático. Se conserva la carga de la redacción."
    return base


@st.fragment(run_every="30s")
def mostrar():
    try:
        datos = con_marcadores(leer())
    except (OSError, ValueError, KeyError, TypeError, AttributeError, IndexError):
        st.error("No se pudo leer la temporada. Revisá los datos antes de publicar.")
        return
    campos = ("vista", "torneo", "equipo", "objetivo", "fecha", "cuadro", "hasta", "partido")
    inicio = {k: st.query_params.get(k, "") for k in campos}
    lector(datos=datos, inicio=inicio, key="liga_copas_2027", default=None)


mostrar()
