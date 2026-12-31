"""Consulta compartida de ESPN. No modifica la base editorial ni el archivo de GitHub."""

from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta
import json
from pathlib import Path
import re
from threading import Event, Lock, Thread
import time
from urllib.request import Request, urlopen
import weakref

from fuente import ARG, FIN, INICIO, ORIGEN, TORNEOS, goles, resumir, texto
from sincronizar import COPAS, FINAL, GRUPOS, NOMBRES, clasificar, clubes, diccionario, par

# La aplicación de Google sólo expone resultados. No contiene credenciales.
def url_respaldo():
    try:
        valor = Path(__file__).with_name("respaldo_url.txt").read_text("utf-8").strip()
    except (OSError, UnicodeError):
        return ""
    return valor if re.fullmatch(r"https://script\.google\.com/macros/s/[a-zA-Z0-9_-]+/exec", valor) else ""


URL_RESPALDO = url_respaldo()
INCIDENCIAS = {
    "POSTPON": "Postergado", "SUSPEN": "Suspendido", "CANCEL": "Cancelado",
    "ABANDON": "Suspendido", "DELAY": "Demorado", "INTERRUPT": "Interrumpido",
    "FORFEIT": "En revisión", "AWARD": "En revisión",
}
ERRORES = (ValueError, TypeError, KeyError, IndexError, AttributeError, OSError, OverflowError)


def leer_evento(codigo, ev, ahora):
    """Reutiliza la validación de los finales. Un parcial nunca se escribe en g."""
    c = ev["competitions"][0]
    status = c.get("status") or ev["status"]
    tipo = status["type"]
    nombre = str(tipo.get("name", "")).upper()
    incidencia = next((v for k, v in INCIDENCIAS.items() if k in nombre), "")
    if incidencia:
        estado = {"type": {"state": "pre", "name": "STATUS_SCHEDULED", "completed": False}}
        ev = {**ev, "competitions": [{**c, "status": estado}]}
    p = resumir(codigo, ev, ahora.date())
    if not p:
        return
    inicio = datetime.fromisoformat(ev["date"].replace("Z", "+00:00")).astimezone(ARG)
    if c.get("timeValid") is True:
        p["hora"] = inicio.strftime("%H:%M")
    if incidencia:
        p["incidencia"] = incidencia
    elif tipo["state"] == "in" and tipo.get("completed") is not True:
        if not ahora.date() - timedelta(days=1) <= inicio.date() <= ahora.date():
            return
        lados = {x["homeAway"]: x for x in c["competitors"]}
        par_actual = [lados["home"], lados["away"]]
        p["parcial"] = [goles(x["score"]) for x in par_actual]
        reloj = texto(status.get("displayClock"))
        if "HALF" in nombre and "TIME" in nombre:
            reloj = "Entretiempo"
        elif "SHOOTOUT" in nombre or "PENALTY" in nombre:
            reloj = "Penales"
        p["reloj"] = reloj[:20] or "En juego"
        if all(item.get("shootoutScore") is not None for item in par_actual):
            p["tanda"] = [goles(x["shootoutScore"]) for x in par_actual]
    return p


def consultar(tarea):
    codigo, dia, ahora = tarea
    slug = TORNEOS[codigo]
    url = f"{ORIGEN}/{slug}/scoreboard?dates={dia:%Y%m%d}"
    req = Request(url, headers={"Accept": "application/json", "User-Agent": "LigaCopas2027/2.0"})
    lote = {}
    try:
        with urlopen(req, timeout=5) as r:
            obj = json.loads(r.read(8_000_000))
        if not isinstance(obj["events"], list) or ((obj["leagues"] or obj["events"]) and
                not any(l["slug"] == slug for l in obj["leagues"])):
            return codigo, None
        for ev in obj["events"]:
            try:
                p = leer_evento(codigo, ev, ahora)
                if p:
                    lote[codigo + "-" + p["id"]] = p
            except ERRORES:
                continue
        return codigo, lote
    except ERRORES:
        return codigo, None


def recolectar(ahora, recuperar=False):
    hoy = ahora.date()
    # También cubre los partidos que cruzan medianoche y los calendarios con fecha UTC.
    offsets = [0]
    if recuperar or ahora.hour < 5 or ahora.minute % 10 == 0 or ahora.date() > FIN:
        offsets.append(-1)
    if ahora.hour >= 20 or ahora.minute % 10 == 0:
        offsets.append(1)
    dias = [hoy + timedelta(days=n) for n in offsets if INICIO <= hoy + timedelta(days=n) <= FIN]
    if hoy < INICIO:
        dias = [INICIO]
    recibidos, fallos = {}, set()
    with ThreadPoolExecutor(max_workers=8) as pool:
        for cod, lote in pool.map(consultar, [(c, d, ahora) for d in dias for c in TORNEOS]):
            if lote is None:
                fallos.add(cod)
                continue
            for clave, registro in lote.items():
                previo = recibidos.get(clave, {})
                if "g" not in previo and ("parcial" not in previo or "g" in registro or "incidencia" in registro):
                    recibidos[clave] = registro
    return recibidos, fallos


def renovar(anterior, ahora, consultar_lotes=recolectar):
    recibidos, fallos = consultar_lotes(ahora)
    piso = (ahora.date() - timedelta(days=3)).isoformat()
    # Sólo se conservan finales. Un corte de conexión quita los parciales de las tablas.
    eventos = {i: p for i, p in anterior.get("eventos", {}).items() if "g" in p and p["fecha"] >= piso}
    for i, p in recibidos.items():
        if i not in eventos or "g" in p:
            eventos[i] = p
    return dict(eventos=eventos, fallos=sorted(fallos), consulta=ahora,
                exito=ahora if not fallos else anterior.get("exito"),
                ciclos=anterior.get("ciclos", 0) + 1)


def desde_google(obj, ahora):
    """Reconstruye el mismo formato que entrega la consulta directa, sin confiar en su estado."""
    if obj.get("version") != 1 or obj.get("anio") != 2027 or not isinstance(obj["eventos"], list):
        raise ValueError("Respaldo incompatible")
    momento = datetime.fromisoformat(obj["consulta"].replace("Z", "+00:00")).astimezone(ARG)
    if not -90 <= (ahora - momento).total_seconds() <= 900:
        raise ValueError("Consulta de respaldo atrasada")
    eventos = {}
    for fila in obj["eventos"]:
        try:
            codigo = fila["t"]
            if codigo not in TORNEOS:
                continue
            leido = datetime.fromisoformat(fila["leido"].replace("Z", "+00:00")).astimezone(ARG)
            edad = (ahora - leido).total_seconds()
            if edad < -90 or edad > 4 * 86400:
                continue
            p = leer_evento(codigo, fila["ev"], ahora)
            if not p or ("g" not in p and edad > 390):
                continue
            if "parcial" in p:
                p["origen"] = "Google"
                p["leido"] = leido.isoformat(timespec="seconds")
            eventos[codigo + "-" + p["id"]] = p
        except ERRORES:
            continue
    fallos = set(TORNEOS) - set(obj["correctos"])
    fallos.update(t for t in obj["fallos"] if t in TORNEOS)
    return dict(eventos=eventos, consulta=momento, fallos=sorted(fallos),
                ciclos=int(obj["consultas"]), cantidad=len(eventos))


def leer_google(ahora):
    try:
        req = Request(URL_RESPALDO, headers={"Accept": "application/json", "User-Agent": "LigaCopas2027"})
        with urlopen(req, timeout=7) as r:
            return desde_google(json.loads(r.read(2_000_000)), ahora)
    except ERRORES:
        return {}


def con_respaldo(estado, extra, ahora):
    """ESPN directo prevalece. Google recupera ausencias si el dato sigue vigente."""
    if not extra or (ahora - extra["consulta"]).total_seconds() > 900:
        return dict(estado, google={"error": True})
    resumen = {k: v for k, v in extra.items() if k != "eventos"}
    resumen["consulta"] = resumen["consulta"].isoformat(timespec="seconds")
    eventos = dict(estado["eventos"])
    recuperados = 0
    for i, p in extra["eventos"].items():
        if i in eventos:
            continue
        if "parcial" in p:
            if p["t"] not in estado["fallos"] or (ahora - datetime.fromisoformat(p["leido"])).total_seconds() > 390:
                continue
        eventos[i] = p
        if "g" in p or "parcial" in p:
            recuperados += 1
    resumen["recuperados"] = recuperados
    return dict(estado, eventos=eventos, google=resumen)


def actualizar_monitor(estado, ahora, cache):
    if not URL_RESPALDO:
        return renovar(estado, ahora, lambda z: recolectar(z, not estado))
    consultar = not cache or (ahora-cache["intento"]).total_seconds() >= 280 or (
        estado.get("fallos") and (ahora-cache["intento"]).total_seconds() >= 60
    )
    with ThreadPoolExecutor(max_workers=1) as pool:
        tarea = pool.submit(leer_google, ahora) if consultar else None
        directo = renovar(estado, ahora, lambda z: recolectar(z, not estado))
        if tarea:
            cache.update(intento=ahora, datos=tarea.result())
    return con_respaldo(directo, cache["datos"], ahora)


class Monitor:
    """Un reloj por proceso activo, también después de que se cierre la última pestaña."""

    def __init__(self):
        self.lock = Lock()
        self.listo = Event()
        self.despertar = Event()
        self.estado = {}
        self.lectura = time.monotonic()
        Thread(target=Monitor._reloj, args=(weakref.ref(self),),
               name="liga-copas-2027", daemon=True).start()

    @staticmethod
    def _reloj(ref):
        cache = {}
        while (m := ref()) is not None:
            ahora = datetime.now(ARG)
            if ahora.date() > FIN + timedelta(days=1):
                return
            try:
                nuevo = actualizar_monitor(m.estado, ahora, cache)
            except Exception:
                nuevo = renovar(m.estado, ahora, lambda _: ({}, set(TORNEOS)))
            with m.lock:
                m.estado = nuevo
                activo = time.monotonic() - m.lectura < 100
            m.listo.set()
            vivo = any("parcial" in p for p in nuevo["eventos"].values())
            # Descanso más largo antes de la temporada y sin lectores ni actividad.
            intervalo = 300 if ahora.date() < INICIO or not (activo or vivo) else 60
            alarma = m.despertar
            del m
            alarma.wait(max(10, intervalo - (datetime.now(ARG) - ahora).total_seconds()))
            alarma.clear()

    def leer(self):
        self.listo.wait(timeout=2.5)
        with self.lock:
            if time.monotonic() - self.lectura > 100:
                self.despertar.set()
            self.lectura = time.monotonic()
            return self.estado


def compatible(anterior, nuevo):
    return all(anterior[lado][2] == nuevo[lado][2] for lado in ("local", "visita"))


def integrar(corte, estado, ahora):
    juegos = dict(corte["partidos"])
    momento = estado.get("consulta")
    caduco = not momento or (ahora - momento).total_seconds() > 150
    for i, p in estado.get("eventos", {}).items():
        viejo = juegos.get(i)
        if viejo and ("g" in viejo or not compatible(viejo, p)):
            continue
        if "parcial" in p and (caduco or (p.get("leido") and
                (ahora - datetime.fromisoformat(p["leido"])).total_seconds() > 390)):
            continue
        juegos[i] = p
    return {**corte, "partidos": juegos}


def vista_dia(d, corte, estado, ahora):
    """Proyecta sólo partidos identificados. Respeta la prioridad de las correcciones."""
    alias, cfg = diccionario(d), d["simulador"]
    liga = {(p[1], p[2]): p for p in d["liga"]["partidos"]}
    omitidos = {(t, str(i)) for t, i, _ in d["seguimiento"]["pendientes"]}
    filas = []
    for p in corte["partidos"].values():
        fase = clasificar(p)
        if not fase:
            continue
        t, k = fase
        par_clubes = clubes(p, t, k, alias, cfg)
        if not par_clubes:
            continue
        a, b = par_clubes
        fila = {"a": a, "b": b, "t": t, "k": k, "torneo": NOMBRES[t], "dia": p["fecha"]}
        for campo in ("hora", "g", "pen", "reloj", "parcial", "tanda", "incidencia", "origen", "leido"):
            if campo in p:
                fila[campo] = p[campo]
        dudoso = (p["t"], p["id"]) in omitidos
        if t == "liga":
            z = liga.get((a, b))
            if not z or k not in (-1, int(z[0] > 15)):
                continue
            fila["f"] = z[0]
            if z[3] is not None and (len(z) == 5 or z[5] in ("finalizado", "adjudicado")):
                fila = {**{j: fila[j] for j in ("t","k","a","b","dia","torneo","f")}, "g": z[3:5]}
            elif dudoso or (len(z) > 5 and z[5] not in ("programado","en_juego")):
                continue
        elif k == GRUPOS.get(t):
            fila["grupo"] = texto(p.get("grupo"))
            for grupo in d["copas"].get(COPAS[t], {}).get("grupos", []):
                z = next((x for x in grupo["partidos"] if x[1:3] == [a,b]), None)
                if z:
                    fila["grupo"] = grupo["nombre"]
                    if z[3] is not None and (len(z)==5 or z[5] in ("finalizado","adjudicado")):
                        fila["g"] = z[3:5]
        else:
            doble = t in COPAS and k < FINAL[t]
            prefijo = "super-0-" if t in ("sa","si") else f"{t}-{k}-"
            edicion = [v for clave, v in cfg["resultados"].items() if clave.startswith(prefijo)
                       and (t not in ("sa","si") or clave == prefijo + str(int(t=="si")))]
            series = edicion + cfg["automaticos"].get(f"{t}-{k}", [])
            z = next((v for v in series if {a,b} == {v["a"],v["b"]}), None)
            if z:
                inv = z["a"] != a
                if doble:
                    fila["tramo"] = "Vuelta" if inv else "Ida"
                    if inv and par(z["g"][:2]):
                        fila["ida"] = z["g"][:2][::-1]
                indice = 2 if doble and inv else 0
                if par(z["g"][indice:indice+2]):
                    fila["g"] = z["g"][indice:indice+2][::-1 if inv else 1]
                    if z.get("pen") and (not doble or inv):
                        fila["pen"] = z["pen"][::-1 if inv else 1]
            elif doble:
                fila["tramo"] = "Serie"
            if dudoso and "g" in p and not z:
                continue
        if "g" in fila:
            for key in ("parcial", "reloj", "incidencia", "tanda", "origen", "leido"):
                fila.pop(key, None)
        filas.append(fila)
    tomados, partidos = set(), []
    pares = Counter((x["t"],x["k"],x["a"],x["b"]) for x in filas if "parcial" in x)
    for fila in sorted(filas, key=lambda x: ("g" not in x,"parcial" not in x)):
        llave = fila["t"], fila["k"], fila["a"], fila["b"]
        if llave in tomados or ("parcial" in fila and pares[llave] > 1):
            continue
        tomados.add(llave)
        partidos.append(fila)
    hora = lambda z: z.astimezone(ARG).isoformat(timespec="seconds") if z else None
    return dict(hoy=str(ahora.date()), google=estado.get("google"), consulta=hora(estado.get("consulta")), exito=hora(estado.get("exito")),
                ciclos=estado.get("ciclos", 0), fallos=[NOMBRES[t] for t in estado.get("fallos", [])],
                partidos=sorted(partidos, key=lambda x: (x["dia"], x.get("hora", "99:99"), x["torneo"], x["a"])))
