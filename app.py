"""Liga y Copas 2027. Ejecutar con python -m streamlit run app.py."""
from copy import deepcopy
from datetime import date, datetime, timedelta
import json
import os
from pathlib import Path
import re
import unicodedata
from urllib.parse import urlencode
from urllib.request import Request, urlopen
from zoneinfo import ZoneInfo

import streamlit as st
from streamlit.components.v1 import declare_component

BASE = Path(__file__).resolve().parent
ARCHIVO = BASE / "datos_2027.json"
LECTOR = BASE / "lector"

st.set_page_config(page_title="Liga y Copas 2027", page_icon="⚽", layout="wide",
                   initial_sidebar_state="collapsed")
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
    if (data.get("anio") != 2027 or data.get("version") != 1
            or data.get("ejemplo") is not False or data.get("historico")):
        raise ValueError("Se necesita el corte activo de 2027.")
    liga, sim = data["liga"], data["simulador"]
    equipos = set(liga["equipos"])
    if (sim.get("anio") != 2027 or sim.get("version") != 1 or len(equipos) != 30
            or len(liga["partidos"]) != 450 or set(sim["base"]) != equipos
            or len(sim["fechas"]) != 30):
        raise ValueError("Revisá las fechas y los clubes del simulador.")
    if data.get("cuadros") and data["cuadros"].get("anio") != 2027:
        raise ValueError("Las actas deben corresponder a 2027.")
    return data


# Identidades usadas por el proveedor. Nunca se busca por coincidencia parcial.
ALIAS = {
    'Argentinos Juniors': ['argentinos', 'argentinos jrs', 'aa argentinos juniors'],
    'Atlético Tucumán': ['atl tucuman', 'atletico tucuman', 'tucuman', 'ca tucuman'],
    'Banfield': ['banfield', 'ca banfield'],
    'Barracas Central': ['barracas', 'barracas central'],
    'Belgrano': ['belgrano', 'ca belgrano'],
    'Boca Juniors': ['boca', 'boca jrs', 'boca juniors', 'ca boca juniors'],
    'Central Córdoba': ['central cordoba', 'central cordoba sde', 'ca central cordoba'],
    'Defensa y Justicia': ['defensa', 'defensa y justicia'],
    'Deportivo Madryn': ['dep madryn', 'madryn'],
    'Deportivo Riestra': ['riestra', 'deportivo riestra'],
    'Estudiantes de La Plata': ['estudiantes', 'estudiantes lp', 'estudiantes de la plata', 'edlp', 'estudiantes (la plata)', 'estudiantes (lp)'],
    'Gimnasia La Plata': ['gimnasia', 'gimnasia lp', 'gimnasia y esgrima la plata', 'gelp', 'gimnasia la plata', 'gimnasia (la plata)', 'gimnasia y esgrima'],
    'Gimnasia de Mendoza': ['gimnasia m', 'gimnasia (m)', 'gimnasia y esgrima de mendoza', 'gimnasia mendoza', 'gimnasia mza', 'gimnasia (mza)', 'gimnasia (mza )', 'gimnasia de mza', 'gimnasia y esgrima mendoza', 'gimnasia y esgrima (mendoza)', 'gimnasia de mendoza', 'gimnasia (mendoza)'],
    'Godoy Cruz': ['godoy cruz', 'godoy'],
    'Huracán': ['huracan', 'ca huracan'],
    'Independiente': ['independiente', 'ca independiente'],
    'Independiente Rivadavia': ['independiente riv', 'independiente rivadavia', 'ind rivadavia', 'sportivo independiente rivadavia', 'ind. rivadavia mza.', 'independiente rivadavia de mendoza'],
    'Instituto': ['instituto', 'instituto atletico central cordoba'],
    'Lanús': ['lanus', 'ca lanus'],
    "Newell's Old Boys": ['newells', 'newell s old boys', 'newells old boys', 'noob'],
    'Platense': ['platense', 'ca platense'],
    'Racing': ['racing', 'racing club'],
    'River Plate': ['river', 'river plate', 'ca river plate'],
    'Rosario Central': ['central', 'rosario central', 'ca rosario central'],
    'San Lorenzo': ['san lorenzo', 'san lorenzo de almagro'],
    'Sarmiento': ['sarmiento', 'sarmiento junin'],
    'Talleres': ['talleres', 'talleres cordoba'],
    'Tigre': ['tigre', 'ca tigre'],
    'Unión': ['union', 'union santa fe'],
    'Vélez Sarsfield': ['velez', 'velez sarsfield', 'ca velez sarsfield'],
}


def clave(nombre):
    texto = unicodedata.normalize('NFD', nombre.casefold())
    return ' '.join(re.sub('[.()]', ' ', ''.join(
        c for c in texto if not unicodedata.combining(c) and c not in "'’")).split())


NOMBRES = {clave(v): n for n, otros in ALIAS.items() for v in [n, *otros]}


def club(nombre):
    limpio = nombre.strip()
    if not limpio:
        raise ValueError('Falta un nombre de equipo.')
    return NOMBRES.get(clave(limpio), limpio)


ARG = ZoneInfo("America/Argentina/Buenos_Aires")
URL = "https://site.api.espn.com/apis/site/v2/sports/soccer/arg.1/scoreboard"
CERRADOS = {"adjudicado", "finalizado"}


def agenda(datos, hoy):
    """Tramos de hasta 21 días. No se mezclan ventanas de playoffs con la liga."""
    if datos.get('ejemplo') or not datos.get('simulador') or hoy.year != datos['anio']:
        return []
    dias = [date.fromisoformat(f) for f in datos['simulador']['fechas']]
    tramos = []
    for inicio, fin in ((dias[0], dias[14]), (dias[15], dias[29])):
        a, b = inicio - timedelta(days=5), min(hoy, fin + timedelta(days=4))
        while a <= b:
            hasta = min(a + timedelta(days=20), b)
            tramos.append((a, hasta))
            a = hasta + timedelta(days=1)
    return tramos


def descargar(desde, hasta):
    parametros = urlencode({'dates': f'{desde:%Y%m%d}-{hasta:%Y%m%d}', 'limit': 200})
    req = Request(URL+'?'+parametros, headers={'Accept': 'application/json'})
    with urlopen(req, timeout=5) as resp:
        obj = json.loads(resp.read(6_000_000))
    if not isinstance(obj, dict) or not isinstance(obj.get('events'), list):
        raise ValueError('Formato de resultados desconocido.')
    return obj['events']


def normalizar(eventos, equipos):
    """Los empates a cero requieren un cierre inequívoco. Se excluyen los penales."""
    for ev in eventos:
        try:
            c = ev['competitions'][0]
            estado = (c.get('status') or ev['status'])['type']
            if estado.get('completed') is not True or estado.get('state') != 'post':
                continue
            if estado.get('name') not in ('STATUS_FULL_TIME', 'STATUS_FINAL', 'STATUS_END_OF_REGULATION'):
                continue
            if c.get('neutralSite') or any(x.get('shootoutScore') is not None for x in c['competitors']):
                continue
            cs = {x['homeAway']: x for x in c['competitors']}
            actores = []
            for lado in ['home', 'away']:
                x = cs[lado]
                alias = {club(x['team'][k]) for k in ('displayName', 'shortDisplayName', 'name')
                         if x['team'].get(k)}
                # Preferir la denominación larga en los homónimos de Mendoza y La Plata.
                primario = club(x['team']['displayName'])
                candidatos = alias & equipos
                if primario in equipos:
                    t = primario
                elif len(candidatos) == 1:
                    t = next(iter(candidatos))
                else:
                    raise ValueError('Identidad ambigua.')
                if not str(x['score']).isdigit() or int(x['score']) > 99:
                    raise ValueError('Marcador incompleto.')
                actores.append((t, int(x['score'])))
            dia = datetime.fromisoformat(ev['date'].replace('Z', '+00:00')).astimezone(ARG).date()
            yield dia, actores[0][0], actores[1][0], actores[0][1], actores[1][1]
        except (ValueError, KeyError, IndexError, AttributeError, TypeError):
            continue


def integrar(datos, eventos, ahora):
    """Nunca reasigna localías ni sustituye un fallo o un resultado editorial."""
    d = deepcopy(datos)
    if d.get('ejemplo') or not d.get('simulador'):
        return d, 0
    fechas = [date.fromisoformat(x) for x in d['simulador']['fechas']]
    partidos = {(p[1], p[2]): p for p in d['liga']['partidos']}
    if len(partidos) != len(d['liga']['partidos']):
        raise ValueError('Hay más de un partido con la misma localía.')
    candidatos = {}
    for dia, l, v, gl, gv in normalizar(eventos, set(d['liga']['equipos'])):
        p = partidos.get((l, v))
        if not p or dia > ahora.astimezone(ARG).date() or abs((dia-fechas[p[0]-1]).days) > 5:
            continue
        estado = p[5] if len(p) > 5 else ('programado' if p[3] is None else 'finalizado')
        if estado not in ('programado', 'en_juego'):
            continue
        candidatos.setdefault((l, v), set()).add((gl, gv))
    cantidad = 0
    for k, goles in candidatos.items():
        if len(goles) == 1:
            partidos[k][3:] = [*next(iter(goles)), 'finalizado']
            cantidad += 1
    if cantidad:
        d['actualizado'] = ahora.astimezone(ARG).isoformat(timespec='seconds')
    return d, cantidad


@st.cache_data(ttl=90, show_spinner=False, max_entries=24)
def recientes(desde, hasta):
    return descargar(desde, hasta)


@st.cache_data(ttl=6 * 3600, show_spinner=False, max_entries=40)
def archivo(desde, hasta):
    return descargar(desde, hasta)


def con_marcadores(base):
    if not base.get('simulador'):
        return base
    ahora = datetime.now(ARG)
    ventanas = agenda(base, ahora.date())
    if os.getenv('LPF_AUTO', '1') == '0':
        base['estadoFuente'] = 'Modo editorial. Sólo se utilizan los archivos de la redacción.'
        return base
    if not ventanas:
        base['estadoFuente'] = 'La consulta automática de resultados de liga se activa en la semana de la primera fecha.'
        return base
    # No se escriben resultados automáticos en el repositorio ni en la sesión de otro lector.
    sello = (base['anio'], base['actualizado'])
    if st.session_state.get('sello_fixture') != sello:
        st.session_state.sello_fixture = sello
        st.session_state.eventos_liga = {}
        st.session_state.corte_auto = (None, None)
    cache = st.session_state.eventos_liga
    error = False
    for a, b in reversed(ventanas):
        try:
            obtener = recientes if b == ahora.date() else archivo
            cache[a.isoformat()] = obtener(a, b)
        except (ValueError, OSError, TypeError):
            error = True
            break
    d, total = integrar(base, (ev for tramo in cache.values() for ev in tramo), ahora)
    if total:
        esc = [(p[0], p[1], p[3], p[4]) for p in d['liga']['partidos'] if p[3] is not None]
        if st.session_state.corte_auto[0] != esc:
            st.session_state.corte_auto = (esc, d['actualizado'])
        d['actualizado'] = st.session_state.corte_auto[1]
    resumen = '1 resultado agregado' if total == 1 else f'{total} resultados agregados'
    d['estadoFuente'] = f'Liga · {resumen} desde ESPN. Las copas se actualizan con las actas cargadas.'
    if error:
        d['estadoFuente'] += ' Falló una consulta. Se mantiene la última información disponible.'
    return d


@st.fragment(run_every="60s")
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
