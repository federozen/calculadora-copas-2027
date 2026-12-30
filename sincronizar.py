"""Transforma el corte externo al formato de la calculadora sin modificar el archivo editorial."""

from collections import Counter, defaultdict
from copy import deepcopy
from datetime import date, datetime
import json
import os
from pathlib import Path
import re
import unicodedata

from fuente import ANIO, ARG, TORNEOS, cargar

BASE = Path(__file__).resolve().parent
NOMBRES = {
    "liga": "Liga",
    "ap": "Playoffs del Apertura",
    "cl": "Playoffs del Clausura",
    "ca": "Copa Argentina",
    "lib": "Libertadores",
    "sud": "Sudamericana",
    "sa": "Supercopa Argentina",
    "si": "Supercopa Internacional",
}
COPAS = {"lib": "libertadores", "sud": "sudamericana"}
GRUPOS = {"lib": 3, "sud": 1}
FINAL = {"ap": 3, "cl": 3, "ca": 5, "lib": 7, "sud": 6, "sa": 0, "si": 0}
MAXIMOS = {
    "ap": [8, 4, 2, 1],
    "cl": [8, 4, 2, 1],
    "ca": [32, 16, 8, 4, 2, 1],
    "lib": [3, 8, 4, 96, 8, 4, 2, 1],
    "sud": [16, 96, 8, 8, 4, 2, 1],
    "sa": [1],
    "si": [1],
}
# IDs del padrón LPF. Evitan atribuir un homónimo a otro equipo.
ID = {
    "10": "Huracán",
    "10060": "Barracas Central",
    "10158": "Sarmiento",
    "11": "Independiente",
    "11972": "Gimnasia de Mendoza",
    "11989": "Central Córdoba",
    "12": "Lanús",
    "14": "Newell's Old Boys",
    "15": "Racing",
    "16": "River Plate",
    "17": "Rosario Central",
    "17702": "Deportivo Riestra",
    "18": "San Lorenzo",
    "18260": "Deportivo Madryn",
    "19": "Talleres",
    "20": "Unión",
    "21": "Vélez Sarsfield",
    "235": "Banfield",
    "2975": "Instituto",
    "3": "Argentinos Juniors",
    "4": "Belgrano",
    "5": "Boca Juniors",
    "6756": "Godoy Cruz",
    "7764": "Platense",
    "7767": "Tigre",
    "8": "Estudiantes de La Plata",
    "8950": "Defensa y Justicia",
    "9": "Gimnasia La Plata",
    "9744": "Independiente Rivadavia",
    "9785": "Atlético Tucumán",
}
# Los otros 34 participantes de Copa Argentina también están verificados por ID.
ID_COPA = {
    "10046": "Cañuelas",
    "10051": "Sacachispas",
    "10054": "Excursionistas",
    "10109": "Ferrocarril Midland",
    "10146": "Atlanta",
    "10149": "Colegiales",
    "10154": "Deportivo Morón",
    "10161": "Talleres de Remedios de Escalada",
    "10162": "Temperley",
    "10163": "Tristán Suárez",
    "10743": "Gimnasia y Tiro de Salta",
    "11927": "Cipolletti",
    "11942": "Douglas Haig",
    "11978": "Deportivo Maipú",
    "131651": "Gimnasia de Chivilcoy",
    "131652": "Atenas de Río Cuarto",
    "17349": "Berazategui",
    "17703": "Sportivo Italiano",
    "17748": "Sol de América (Formosa)",
    "17749": "Defensores de Villa Ramallo",
    "18328": "San Martín de Formosa",
    "18662": "Deportivo Camioneros",
    "19143": "Alvarado",
    "19685": "Estudiantes de Río Cuarto",
    "21799": "Ciudad de Bolívar",
    "22531": "Kimberley de Mar del Plata",
    "2635": "Arsenal",
    "2636": "Olimpo",
    "5263": "Gimnasia de Jujuy",
    "6499": "Luján",
    "7": "Colón",
    "9739": "Aldosivi",
    "9740": "Almirante Brown",
    "9743": "Ferro",
}
OTROS = {
    "Alvarado": ["Alvarado (Mar del Plata)"],
    "Colón": ["Colón (Santa Fe)"],
    "Godoy Cruz": ["Godoy Cruz Antonio Tomba"],
    "Gimnasia de Mendoza": ["Gimnasia (Mendoza)", "Gimnasia y Esgrima Mendoza"],
    "Gimnasia La Plata": ["Gimnasia y Esgrima La Plata", "Gimnasia LP"],
    "Belgrano": ["Belgrano (Córdoba)"],
    "Central Córdoba": ["Central Córdoba (Santiago del Estero)", "Central Cordoba SdE"],
    "Sarmiento": ["Sarmiento (Junín)"],
    "Talleres": ["Talleres (Córdoba)"],
    "Instituto": ["Instituto (Córdoba)"],
    "Unión": ["Unión (Santa Fe)"],
    "Racing": ["Racing Club", "Racing Club de Avellaneda"],
    "Kimberley de Mar del Plata": ["Kimberley", "Kimberley (Mar del Plata)"],
    "San Martín de Formosa": ["San Martín (Formosa)"],
    "Gimnasia de Jujuy": ["Gimnasia (Jujuy)", "Gimnasia y Esgrima (Jujuy)"],
    "Ferrocarril Midland": ["Midland", "Ferrocarril Midland"],
    "Deportivo Camioneros": ["Camioneros"],
    "Sol de América (Formosa)": ["Sol de América", "Sol de América de Formosa"],
    "Atenas de Río Cuarto": ["Sportivo Atenas", "Atenas (Río Cuarto)"],
    "Arsenal": ["Arsenal Sarandí", "Arsenal de Sarandí"],
    "Defensores de Villa Ramallo": [
        "Defensores de Belgrano (Villa Ramallo)",
        "Defensores de Belgrano (VR)",
        "Defensores de Belgrano de Villa Ramallo",
    ],
    "Gimnasia y Tiro de Salta": ["Gimnasia y Tiro", "Gimnasia y Tiro (Salta)"],
    "Talleres de Remedios de Escalada": ["Talleres de Remedios", "Talleres (RE)"],
    "Estudiantes de Río Cuarto": ["Estudiantes (Río Cuarto)", "Estudiantes Rio Cuarto"],
    "Ferro": ["Ferro Carril Oeste", "Ferrocarril Oeste"],
    "Gimnasia de Chivilcoy": ["Gimnasia (Chivilcoy)", "Gimnasia y Esgrima de Chivilcoy"],
    "Universidad Católica (Ecuador)": [
        "Universidad Católica (Quito)",
        "Universidad Catolica del Ecuador",
        "Universidad Católica-Ecuador",
    ],
    "Universidad Católica": ["Universidad Católica (Chile)", "Universidad Católica (Santiago)"],
    "Nacional": ["Nacional (Uruguay)", "Nacional (URU)", "Nacional de Montevideo"],
    "Nacional (P)": [
        "Nacional Asunción",
        "Nacional (Paraguay)",
        "Nacional (Asunción)",
        "Nacional (PAR)",
    ],
    "Libertad (ECU)": ["Libertad (Ecuador)", "Libertad FC", "Libertad (Loja)"],
    "Libertad": ["Libertad (Paraguay)", "Libertad (Asunción)"],
    "Everton": ["Everton CD", "Everton de Viña del Mar"],
    "Athletico Paranaense": ["Athletico-PR", "Atlético Paranaense", "Atletico-PR"],
    "América de Cali": ["América (Cali)"],
    "Montevideo City Torque": ["Torque", "Montevideo City"],
    "Recoleta": ["Deportivo Recoleta", "Recoleta FC"],
    "Liga de Quito": ["Liga Deportiva Universitaria de Quito", "LDU Quito", "Liga de Quito (Ecuador)"],
    "Barcelona SC": ["Barcelona Guayaquil", "Barcelona (Guayaquil)", "Barcelona Sporting Club"],
    "Racing de Montevideo": ["Racing (Montevideo)", "Racing Club de Montevideo", "Racing (Uruguay)"],
    "UCV FC": [
        "Universidad Central",
        "Universidad Central de Venezuela",
        "UCV",
        "Universidad Central de Venezuela FC",
    ],
    "Portuguesa": ["Portuguesa FC", "Portuguesa (Venezuela)"],
    "Academia Puerto Cabello": ["Puerto Cabello"],
    "Guaraní": ["Guarani (Paraguay)", "Guaraní (Asunción)"],
    "Melgar": ["FBC Melgar"],
    "Cusco FC": ["Cusco"],
    "Junior": ["Atlético Junior", "Junior (Barranquilla)", "Junior de Barranquilla"],
    "Independiente Santa Fe": ["Santa Fe"],
    "Universitario": ["Universitario de Deportes"],
    "Liverpool (URU)": ["Liverpool (Uruguay)", "Liverpool (Montevideo)", "Liverpool", "Liverpool FC"],
    "RB Bragantino": ["Red Bull Bragantino", "Bragantino"],
    "Atlético Mineiro": ["Atlético-MG", "Atletico MG"],
    "Vasco da Gama": ["Vasco", "Vasco da Gama (RJ)"],
    "Bolívar": ["Bolívar (La Paz)"],
    "Deportes La Serena": ["La Serena"],
    "Deportivo La Guaira": ["La Guaira"],
    "Deportivo Maldonado": ["Maldonado"],
}


def limpio(s):
    t = unicodedata.normalize("NFKD", s.casefold()).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", " ", t.replace("'", "")).strip()


def diccionario(d):
    cfg = d["simulador"]
    equipos = set(cfg["clubes"]) | set(d["liga"]["equipos"]) | {t for p in cfg["argentina"] for t in p}
    return {limpio(alias): nombre for nombre in equipos for alias in [nombre, *OTROS.get(nombre, [])]}


def clasificar(p):
    t = p["t"]
    f = limpio(p["fase"] or p.get("nota", ""))
    if t in ("sa", "si"):
        return t, 0
    if t == "liga":
        if "apertura" in f:
            t = "ap"
        elif "clausura" in f:
            t = "cl"
        elif f in (
            "regular season",
            "liga profesional",
            "argentine liga profesional de futbol",
            "argentine lpf",
        ):
            return "liga", -1
        else:
            return None
        if not re.search(r"final|round|octavo|playoff|cuarto|semi", f):
            return "liga", (0 if t == "ap" else 1)
    if t in COPAS:
        if "group" in f or "grupos" in f:
            return t, GRUPOS[t]
        if t == "sud" and ("playoff" in f or "play off" in f):
            return t, 2
        for n, patron in enumerate(
            [
                r"first (stage|round|qualifying)|fase 1|primera fase",
                r"second (stage|round|qualifying)|fase 2|segunda fase",
                r"third (stage|round|qualifying)|fase 3|tercera fase",
            ]
        ):
            if re.search(patron, f) and (n == 0 or t == "lib"):
                return t, n
    for resta, patron in enumerate(
        [
            r"round of 64|32avos",
            r"round of 32|16avos",
            r"round of 16|octavos",
            r"quarter ?final|cuartos",
            r"semi ?final|semifinal",
            r"\bfinals?\b",
        ]
    ):
        if re.search(patron, f):
            k = FINAL[t] - 5 + resta
            if t == "ca" or resta >= 2:
                return t, k
    return None


def clubes(p, t, k, alias, cfg):
    def resolver(ficha):
        nombre = limpio(ficha[0])
        if ficha[2] in ID:
            return ID[ficha[2]]
        if t == "ca" and ficha[2] in ID_COPA:
            return ID_COPA[ficha[2]]
        if t == "sud" and nombre in ("racing", "racing club"):
            return "Racing de Montevideo"
        if t == "lib" and nombre == "universidad catolica":
            return "Universidad Católica (Ecuador)"
        if t == "sud" and k == 0 and nombre == "libertad":
            return "Libertad (ECU)"
        return alias.get(nombre)

    a, b = (resolver(p[x]) for x in ("local", "visita"))
    if t in ("sa", "si"):
        ok = a and b and {a, b} == set(cfg["super"][int(t == "si")])
    elif t in ("ap", "cl", "liga"):
        ok = a in cfg["base"] and b in cfg["base"]
    elif t == "ca":
        ok = any(a in par for par in cfg["argentina"]) and any(b in par for par in cfg["argentina"])
    else:
        ok = a in cfg["clubes"] and b in cfg["clubes"]
    if t in ("ca", "lib", "sud") and k == 0:
        pares = cfg[{"ca": "argentina", "lib": "f1", "sud": "primera"}[t]]
        ok = any({a, b} == set(par) for par in pares)
    if ok and a != b:
        return a, b


def par(g):
    return isinstance(g, list) and len(g) == 2 and all(type(n) is int and 0 <= n <= 99 for n in g)


def formar_serie(t, k, lista):
    doble = t in COPAS and k < FINAL[t]
    por_tramo = {}
    for p in sorted(lista, key=lambda z: (z["fecha"], z["id"])):
        tramo = 1
        if doble:
            ref = p.get("tramo", "")
            if re.search(r"2nd|second|vuelta|\b2\b", ref, re.I):
                tramo = 2
            elif not re.search(r"1st|first|ida|\b1\b", ref, re.I):
                if len(lista) < 2:
                    return
                tramo = 1 if not por_tramo else 2
        if tramo in por_tramo:
            return
        por_tramo[tramo] = p
    ida = por_tramo.get(1)
    vuelta = por_tramo.get(2)
    if not ida:
        return
    a, b = ida["a"], ida["b"]
    if vuelta and (vuelta["a"] != b or vuelta["b"] != a or vuelta["fecha"] < ida["fecha"]):
        return
    if doble and ("pen" in ida or (vuelta and "g" in vuelta and "g" not in ida)):
        return
    g = list(ida.get("g", [None, None]))
    cierre = vuelta if doble else ida
    if doble:
        g += (vuelta or {}).get("g", [None, None])[::-1]
    salida = {"a": a, "b": b, "g": g}
    pen = cierre.get("pen") if cierre else None
    if None not in g:
        empate = sum(g[::2]) == sum(g[1::2])
        if empate != bool(pen) or (pen and (not par(pen) or pen[0] == pen[1])):
            return
        if pen:
            salida["pen"] = pen[::-1] if doble else pen
    elif pen:
        return
    return salida


def armar_grupo(letra, partidos):
    if len(partidos) != 12:
        return
    equipos = {x["a"] for x in partidos} | {x["b"] for x in partidos}
    if len(equipos) != 4 or len({(p["a"], p["b"]) for p in partidos}) != 12:
        return
    pendientes = sorted(partidos, key=lambda x: (x["fecha"], x["id"]))
    filas = []
    for fecha in range(1, 7):
        p = pendientes.pop(0)
        otro = next((x for x in pendientes if {x["a"], x["b"]}.isdisjoint({p["a"], p["b"]})), None)
        if not otro:
            return
        pendientes.remove(otro)
        for ev in (p, otro):
            filas.append(
                [
                    fecha,
                    ev["a"],
                    ev["b"],
                    *ev.get("g", [None, None]),
                    "finalizado" if "g" in ev else "programado",
                ]
            )
    return {"nombre": "Grupo " + letra, "partidos": filas}


def aplicar(datos, corte):
    """Fusiona por identidad, torneo y ronda. Los cierres editoriales tienen prioridad."""
    if corte.get("anio") != ANIO or datos["anio"] != ANIO or datos.get("ejemplo"):
        raise ValueError("Temporada incorrecta")
    d = deepcopy(datos)
    alias = diccionario(d)
    cfg = d["simulador"]
    partidos = {(p[1], p[2]): p for p in d["liga"]["partidos"]}
    auto = cfg["automaticos"] = {}
    llaves, grupos, regulares = defaultdict(list), defaultdict(list), defaultdict(list)
    revisar, oficiales = [], []
    cantidad, definidos = Counter(), Counter()

    def pendiente(p, motivo):
        revisar.append([p["t"], p["id"], motivo])

    def anotar(p, t, k):
        cantidad[t] += 1
        if "g" in p:
            definidos[t] += 1
            oficiales.append([p["fecha"], NOMBRES[t], p["a"], p["b"], p["g"], p.get("pen")])

    for original in corte.get("partidos", {}).values():
        p = original.copy()
        if p["t"] not in TORNEOS or date.fromisoformat(p["fecha"]).year != ANIO:
            continue
        if "g" in p and not par(p["g"]):
            pendiente(p, "Marcador incompleto")
            continue
        etapa = clasificar(p)
        if not etapa:
            pendiente(p, "Fase sin identificar")
            continue
        t, k = etapa
        par_clubes = clubes(p, t, k, alias, cfg)
        if not par_clubes:
            pendiente(p, "Revisar clubes o cruce")
            continue
        p["a"], p["b"] = a, b = par_clubes
        if t == "liga":
            regulares[(a, b)].append((p, k))
        elif k == GRUPOS.get(t):
            letra = re.search(r"\b(?:Group|Grupo)\s+([A-H])\b", p["grupo"] or p["nota"], re.I)
            if letra and "pen" not in p:
                grupos[t, letra[1].upper()].append(p)
            else:
                pendiente(p, "Grupo sin identificar")
        else:
            llaves[t, k, tuple(sorted((a, b)))].append(p)
    for pareja, filas in regulares.items():
        cerrados = [(p, k) for p, k in filas if "g" in p]
        p, k = (cerrados or filas)[0]
        fila = partidos.get(pareja)
        if (
            not fila
            or "pen" in p
            or k not in (-1, int(fila[0] > 15))
            or len({tuple(item["g"]) for item, _ in cerrados}) > 1
        ):
            pendiente(p, "Cruce, fase o resultado en conflicto")
            continue
        if "g" in p:
            estado = fila[5] if len(fila) > 5 else ("programado" if fila[3] is None else "finalizado")
            if estado not in ("programado", "en_juego"):
                if fila[3:5] != p["g"]:
                    pendiente(p, "Prevalece la carga editorial")
                continue
            fila[3:] = [*p["g"], "finalizado"]
        anotar(p, "liga", k)
    por_ronda = defaultdict(list)
    for (t, k, _), lista in sorted(llaves.items()):
        z = formar_serie(t, k, lista)
        if not z:
            for p in lista:
                pendiente(p, "Revisar ida, vuelta o definición")
        else:
            por_ronda[t, k].append((z, lista))
    for (t, k), series in por_ronda.items():
        repetidos = Counter(x for z, _ in series for x in (z["a"], z["b"]))
        for z, lista in series:
            if max(repetidos[z["a"]], repetidos[z["b"]]) > 1 or len(series) > MAXIMOS[t][k]:
                pendiente(lista[0], "Hay más de un cruce en la ronda")
                continue
            if t in ("sa", "si"):
                llave = "super-0-" + str(int(t == "si"))
                if llave in cfg["resultados"] or not any(x is not None for x in z["g"]):
                    continue
                cfg["resultados"][llave] = z
            else:
                auto.setdefault(f"{t}-{k}", []).append(z)
            for p in lista:
                anotar(p, t, k)
    for t, nombre in COPAS.items():
        if not any(tt == t for tt, _ in grupos):
            continue
        entradas = {letra: grupos[t, letra] for letra in "ABCDEFGH"}
        completos = [armar_grupo(letra, ps) for letra, ps in entradas.items()]
        actuales = d["copas"].get(nombre, {}).get("grupos", [])
        if (
            not actuales
            and all(completos)
            and len({p["a"] for ps in entradas.values() for p in ps}) == 32
        ):
            d["copas"][nombre] = {"grupos": completos}
            for ps in entradas.values():
                for p in ps:
                    anotar(p, t, GRUPOS[t])
        else:
            buscar = {(p[1], p[2]): p for grupo in actuales for p in grupo["partidos"]}
            for ps in entradas.values():
                for p in ps:
                    fila = buscar.get((p["a"], p["b"]))
                    if fila and "g" in p and fila[3] is None:
                        fila[3:] = [*p["g"], "finalizado"]
                    elif not fila and "g" in p:
                        pendiente(p, "Aún falta completar el fixture de grupos")
                    if fila and fila[3:5] != p.get("g", [None, None]):
                        continue
                    anotar(p, t, GRUPOS[t])
    guardado = corte.get("guardado", d["actualizado"])
    if datetime.fromisoformat(guardado) > datetime.fromisoformat(d["actualizado"]):
        d["actualizado"] = guardado
    fallas = corte.get("sin_acceso", [])
    d["seguimiento"] = dict(
        guardado=guardado,
        pendientes=revisar,
        cobertura=[
            [
                n,
                cantidad[t],
                definidos[t],
                ("Sin acceso" if ("liga" if t in ("ap", "cl") else t) in fallas else "Disponible"),
            ]
            for t, n in NOMBRES.items()
        ],
        ultimos=sorted(oficiales, reverse=True)[:20],
    )
    d["estadoFuente"] = (
        "GitHub Actions consulta ESPN cada 15 minutos, aun con la aplicación cerrada. "
        "El último guardado cambia al recibir novedades o al realizar el control diario. "
        "Los resultados confirmados y las correcciones de la redacción tienen prioridad."
    )
    return d


if __name__ == "__main__":
    d = aplicar(json.loads((BASE / "datos_2027.json").read_text("utf8")), cargar())
    estado = d["seguimiento"]
    print("Cobertura", estado["cobertura"])
    if estado["pendientes"]:
        print("::warning::Hay eventos para revisar", estado["pendientes"][:12])
    if os.getenv("GITHUB_STEP_SUMMARY"):
        with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf8") as f:
            print("\n### Control de identidades y rondas\n", file=f)
            for t, n, c, _ in estado["cobertura"]:
                print(f"- {t} · {n} vinculados al fixture · {c} finales", file=f)
            print(f"\n{len(estado['pendientes'])} eventos para revisar.", file=f)
            for codigo, id_, razon in estado["pendientes"][:30]:
                print(f"- {codigo} · evento {id_} · {razon}", file=f)
