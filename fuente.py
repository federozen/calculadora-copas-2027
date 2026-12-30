"""Corte de marcadores de Liga y Copas 2027. No depende de Streamlit ni de una sesión."""
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta
from pathlib import Path
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import Request, urlopen
from zoneinfo import ZoneInfo
import argparse
import json
import os
import re
import time

ARG = ZoneInfo("America/Argentina/Buenos_Aires")
ANIO = 2027
ORIGEN = "https://site.api.espn.com/apis/site/v2/sports/soccer"
TORNEOS = {
    "liga": "arg.1", "ca": "arg.copa", "lib": "conmebol.libertadores",
    "sud": "conmebol.sudamericana", "sa": "arg.supercopa",
    "si": "arg.supercopa.internacional",
}
ARCHIVO = Path(__file__).resolve().with_name("marcadores_2027.json")
INICIO, FIN = date(ANIO, 1, 1), date(ANIO, 12, 31)


def consultar(codigo, desde, hasta):
    if (hasta-desde).days >= 21:
        eventos = {}
        while desde <= hasta:
            limite = min(hasta, desde + timedelta(days=20))
            for ev in consultar(codigo, desde, limite):
                eventos[str(ev["id"])] = ev
            desde = limite + timedelta(days=1)
        return list(eventos.values())
    slug = TORNEOS[codigo]
    params = urlencode({"dates": f"{desde:%Y%m%d}-{hasta:%Y%m%d}", "limit": 160})
    req = Request(f"{ORIGEN}/{slug}/scoreboard?{params}", headers={
        "Accept": "application/json", "User-Agent": "LigaCopas2027/1.0 (marcadores deportivos)"})
    for intento in range(3):
        try:
            with urlopen(req, timeout=18) as r:
                datos = json.loads(r.read(24_000_000))
            if not isinstance(datos, dict) or not isinstance(datos.get("events"), list):
                raise ValueError("Respuesta incompleta")
            ligas = datos.get("leagues", [])
            if ligas and not any(x.get("slug") == slug for x in ligas):
                raise ValueError("Torneo incorrecto")
            if not ligas and datos["events"]:
                raise ValueError("Falta la identidad del torneo")
            return datos["events"]
        except (OSError, ValueError) as e:
            if intento == 2 or (isinstance(e, HTTPError) and e.code < 500):
                raise
            time.sleep(1 + intento * 2)


def texto(s):
    return " ".join(str(s or "").split())[:160]


def goles(v):
    if isinstance(v, dict):
        v = v.get("displayValue", v.get("value"))
    if isinstance(v, float) and v.is_integer():
        v = int(v)
    if not re.fullmatch("[0-9]{1,2}", str(v)):
        raise ValueError("Falta el marcador")
    return int(v)


def ficha(x):
    t = x["team"]
    nombre = texto(t.get("displayName") or t.get("name"))
    if not nombre or not str(t.get("id", "")).isdigit():
        raise ValueError("Equipo sin identificar")
    return [nombre, texto(t.get("shortDisplayName")), str(t["id"]), texto(t.get("abbreviation"))]


def resumir(codigo, ev, hoy, anio=ANIO):
    """Guarda sólo las identidades, fase, fecha y marcadores. Nunca publica parciales."""
    c = ev["competitions"][0]
    temporada = ev.get("season") or {}
    fecha = datetime.fromisoformat(ev["date"].replace("Z", "+00:00")).astimezone(ARG).date()
    if fecha.year != anio or (codigo not in ("sa", "si") and int(temporada.get("year", anio)) != anio):
        return
    evento = str(ev["id"])
    if not evento.isdigit() or len(c["competitors"]) != 2:
        return
    lados = {x["homeAway"]: x for x in c["competitors"]}
    l, v = lados["home"], lados["away"]
    estado = (c.get("status") or ev["status"])["type"]
    nombre = estado.get("name", "")
    if re.search("CANCEL|ABANDON|SUSPEN|POSTPON|AWARD|FORFEIT|DELAY|INTERRUPT", nombre):
        return
    cerrado = (estado.get("completed") is True and estado.get("state") == "post"
               and (nombre in {"STATUS_FULL_TIME", "STATUS_END_OF_REGULATION"}
                    or re.fullmatch(r"STATUS_FINAL(?:_PEN|_AET|_ET|_OT)?", nombre)) and fecha <= hoy)
    if not cerrado and estado.get("state") not in ("pre", "in"):
        return
    # Los fixtures de las copas permiten conocer los grupos y los cruces antes del primer gol.
    grupo = c.get("groups") or c.get("group") or ev.get("group") or {}
    if isinstance(grupo, list):
        grupo = grupo[0] if grupo else {}
    if isinstance(grupo, dict):
        grupo = grupo.get("name") or grupo.get("shortName") or grupo.get("abbreviation")
    p = dict(t=codigo, id=evento, fecha=fecha.isoformat(), fase=texto(temporada.get("slug")),
             nota=texto(c.get("altGameNote")), grupo=texto(grupo),
             tramo=texto(c.get("leg") or ev.get("leg")), local=ficha(l), visita=ficha(v))
    if p["local"][2] == p["visita"][2]:
        raise ValueError("Mismo equipo")
    if not cerrado:
        return p
    p["g"] = [goles(x.get("score")) for x in (l, v)]
    pen = [x.get("shootoutScore") for x in (l, v)]
    if "PEN" in nombre or any(x is not None for x in pen):
        if all(x is not None for x in pen) and goles(pen[0]) != goles(pen[1]):
            p["pen"] = list(map(goles, pen))
        elif "PEN" in nombre:
            raise ValueError("Tanda incompleta")
    return p


def criterio_error(e):
    return "HTTP " + str(e.code) if isinstance(e, HTTPError) else type(e).__name__


def historial(codigo):
    """Prueba de lectura por torneo con partidos anteriores, sin mezclarlos con 2027."""
    año = 2025
    try:
        muestras = {"liga": [(2,1), (5,12), (11,22)], "ca": [(2,1), (8,1), (10,27)],
                    "lib": [(2,1), (2,22), (4,1), (8,10), (11,15)],
                    "sud": [(3,1), (4,1), (7,10), (8,10), (11,10)],
                    "sa": [(9,1), (5,1)], "si": [(7,1)]}
        evs = []
        for m,dia in muestras[codigo]:
            inicio = date(año,m,dia)
            evs.extend(consultar(codigo,inicio,inicio+timedelta(days=20)))
        tipos, total, tandas = {}, 0, 0
        for ev in evs:
            try:
                p = resumir(codigo, ev, date(año,12,31), año)
            except (TypeError, KeyError, IndexError, AttributeError, ValueError):
                continue
            if not p or "g" not in p:
                continue
            total += 1
            tandas += int("pen" in p)
            tipos.setdefault(p["fase"], (p["nota"], p["grupo"], p["tramo"]))
        return f"{codigo} | {len(evs)} consultados, {total} finales, {tandas} por penales | {str(tipos)[:1300]}"
    except Exception as e:
        return f"{codigo} | Sin acceso al histórico ({criterio_error(e)})"


def cargar(ruta=ARCHIVO):
    if not ruta.exists():
        return {"anio": ANIO, "version": 1, "partidos": {}, "control": {}}
    datos = json.loads(ruta.read_text("utf-8"))
    if datos.get("anio") != ANIO or datos.get("version") != 1 or not isinstance(datos.get("partidos"), dict):
        raise ValueError("El corte anterior no es compatible. Se conserva en el repositorio.")
    return datos


def ventana(codigo, hoy, completa):
    desde, hasta = max(INICIO, hoy - timedelta(days=6)), min(FIN, hoy + timedelta(days=12))
    if completa or hoy < INICIO or hoy > FIN:
        desde, hasta = INICIO, min(FIN, max(hoy, INICIO) + timedelta(days=63))
    try:
        eventos = consultar(codigo, desde, hasta)
        if completa and hoy >= INICIO and hoy <= FIN and not eventos:
            # Una respuesta anual puede estar truncada. Cubrir siempre el tramo en curso.
            recientes = consultar(codigo, max(INICIO, hoy - timedelta(days=6)), min(FIN, hoy + timedelta(days=12)))
            eventos = list({str(x["id"]): x for x in eventos + recientes}.values())
        return codigo, eventos, None
    except Exception as e:
        return codigo, [], criterio_error(e)


def actualizar(ahora, ruta=ARCHIVO, consultar_tramo=ventana, forzar=False):
    hoy = ahora.astimezone(ARG).date()
    corte = cargar(ruta)
    if hoy > FIN + timedelta(days=10):
        print("Terminó la cobertura de 2027.")
        return
    completa = forzar or corte.get("barrido") != str(hoy)
    juegos = corte["partidos"]
    antes = json.dumps(juegos, sort_keys=True)
    observaciones, fallos = [], []
    with ThreadPoolExecutor(max_workers=3) as pool:
        respuestas = pool.map(lambda c: consultar_tramo(c, hoy, completa), TORNEOS)
        for codigo, eventos, error in respuestas:
            if error:
                fallos.append(codigo)
                observaciones.append(f"{codigo} | {error}. Se mantienen los resultados previos.")
                continue
            descartados = 0
            for ev in eventos:
                try:
                    p = resumir(codigo, ev, hoy)
                except (ValueError, TypeError, IndexError, KeyError, AttributeError):
                    descartados += 1
                    continue
                if not p:
                    continue
                k = codigo + "-" + p["id"]
                previo = juegos.get(k)
                if previo and "g" in previo:
                    if "g" not in p:
                        continue
                    if (p["local"][2], p["visita"][2]) != (previo["local"][2], previo["visita"][2]):
                        descartados += 1
                        continue
                    if "pen" in previo and "pen" not in p and p["g"] == previo["g"]:
                        continue
                juegos[k] = p
            de_copa = [p for p in juegos.values() if p["t"] == codigo]
            observaciones.append(f'{codigo} | {len(eventos)} consultados, {len(de_copa)} registrados, '
                                 f'{sum("g" in p for p in de_copa)} finales, {descartados} para revisar')
            corte["control"][codigo] = str(hoy)
    for obs in observaciones:
        print(obs)
    if len(fallos) == len(TORNEOS):
        raise RuntimeError("No respondió ninguna fuente. Se conserva el archivo anterior.")
    if fallos:
        print("::warning::Consulta incompleta en " + ", ".join(fallos))
    if (antes != json.dumps(juegos, sort_keys=True) or corte.get("barrido") != str(hoy)
            or corte.get("sin_acceso") != fallos):
        corte.update(barrido=str(hoy), sin_acceso=fallos,
                     guardado=ahora.astimezone(ARG).isoformat(timespec="seconds"))
        tmp = ruta.with_suffix(".tmp")
        tmp.write_text(json.dumps(corte, ensure_ascii=False, sort_keys=True, indent=1) + "\n", "utf8")
        tmp.replace(ruta)
        print("Nuevo corte guardado.")
    else:
        print("Sin cambios de marcadores o de fixture.")


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--control", action="store_true")
    args = cli.parse_args()
    detalle = []
    if args.control:
        with ThreadPoolExecutor(max_workers=3) as pool:
            detalle = list(pool.map(historial, TORNEOS))
        for linea in detalle:
            print(linea)
        for lugar, url in [
            ("ESPN del día", ORIGEN+"/arg.1/scoreboard"),
            ("Promiedos del día","https://api.promiedos.com.ar/games/today"),
            ("FotMob por jornada","https://www.fotmob.com/api/data/matches?date=20250402&timezone=UTC"),
        ]:
            try:
                with urlopen(Request(url,headers={"Accept": "application/json"}),timeout=10) as r:
                    val=json.loads(r.read(8_000_000))
                print(lugar, "campos", list(val)[:6])
                if isinstance(val.get("leagues"), list) and val["leagues"]:
                    liga=next((v for v in val["leagues"] if any(z in str(v.get('name','')).lower() for z in ('libertad','sudamericana','argenti'))),val["leagues"][0])
                    juego=(liga.get("games") or liga.get("matches") or [{}])[0]
                    print(lugar, texto(liga.get("name")), list(juego)[:34])
            except Exception as e:
                print(lugar, criterio_error(e))
    actualizar(datetime.now(ARG), forzar=args.control)
    datos = cargar()
    if os.getenv("GITHUB_STEP_SUMMARY"):
        with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf8") as out:
            print("## Resultados 2027\n", datetime.now(ARG).isoformat(timespec="minutes"), "\n",file=out)
            for codigo, slug in TORNEOS.items():
                partidos = [p for p in datos["partidos"].values() if p["t"] == codigo]
                print(f'- {slug} · {len(partidos)} registrados · {sum("g" in p for p in partidos)} finales · '
                      f'{"sin acceso" if codigo in datos.get("sin_acceso", []) else "consulta correcta"}',file=out)
            if detalle:
                print("\n### Control histórico de 2025 sin publicar esos marcadores\n",file=out)
                for texto_control in detalle:
                    print("    "+texto_control,file=out)
                print("\n### Identificación de equipos 2027\n",file=out)
                for codigo in TORNEOS:
                    todos = [p for p in datos["partidos"].values() if p["t"] == codigo]
                    nombres = {q[k][0] for q in todos for k in ["local","visita"]}
                    print("    "+codigo+" "+str(sorted(nombres)),file=out)
