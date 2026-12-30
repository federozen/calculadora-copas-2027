"""Marcadores de control en carpetas temporales. No se publican resultados de prueba."""

from contextlib import redirect_stdout
from datetime import datetime
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from fuente import ARG, TORNEOS, actualizar, cargar, resumir

AHORA = datetime(2027, 3, 12, 20, tzinfo=ARG)


def ejemplo(estado="STATUS_FULL_TIME", goles=(1, 0), pen=None, anio=2027, fase="apertura"):
    lados = [
        dict(homeAway=lado, team=dict(id=str(i + 1), displayName=equipo), score=str(goles[i]))
        for i, (lado, equipo) in enumerate([("home", "Racing Club"), ("away", "Godoy Cruz")])
    ]
    if pen is not None:
        for item, v in zip(lados, pen):
            item["shootoutScore"] = v
    return dict(
        id="120",
        date=f"{anio}-01-25T02:30Z",
        season=dict(year=anio, slug=fase),
        competitions=[
            dict(
                competitors=lados[::-1],
                status=dict(type=dict(state="post", name=estado, completed=True)),
            )
        ],
    )


class Proveedor(unittest.TestCase):
    def leer(self, ev):
        return resumir("liga", ev, AHORA.date())

    def test_hora_argentina_y_localia(self):
        p = self.leer(ejemplo())
        self.assertEqual((p["fecha"], p["g"], p["local"][0]), ("2027-01-24", [1, 0], "Racing Club"))

    def test_excluye_temporadas_y_cierres_futuros(self):
        self.assertIsNone(self.leer(ejemplo(anio=2026)))
        e = ejemplo()
        e["date"] = "2027-12-25T14:00Z"
        self.assertIsNone(self.leer(e))

    def test_no_toma_parciales_ni_suspendidos(self):
        e = ejemplo()
        e["competitions"][0]["status"]["type"].update(state="in", completed=False)
        self.assertNotIn("g", self.leer(e))
        for status in ("STATUS_CANCELED", "STATUS_INTERRUPTED", "STATUS_POSTPONED", "STATUS_SUSPENDED"):
            self.assertIsNone(self.leer(ejemplo(status)))

    def test_penales_separados_del_marcador(self):
        e = ejemplo("STATUS_FINAL_PEN", (0, 0), (2, 4), fase="clausura---final")
        for codigo in TORNEOS:
            p = resumir(codigo, e, AHORA.date())
            self.assertEqual((p["g"], p["pen"]), ([0, 0], [2, 4]))
        for v in (None, [2, 2], [2, None]):
            with self.assertRaises(ValueError):
                self.leer(ejemplo("STATUS_FINAL_PEN", (1, 1), v))

    def test_conserva_ceros_alargue_y_rechaza_goles_incompletos(self):
        self.assertEqual(self.leer(ejemplo(goles=(0, 0)))["g"], [0, 0])
        self.assertEqual(self.leer(ejemplo("STATUS_FINAL_AET", (2, 1)))["g"], [2, 1])
        for x in ("", -1, None, "2-1"):
            with self.assertRaises(ValueError):
                self.leer(ejemplo(goles=(x, 1)))

    def test_persistencia_sin_navegador_y_sin_duplicacion(self):
        def enviar(codigo, hoy, completa):
            return codigo, [ejemplo(), ejemplo()], None

        with TemporaryDirectory() as tmp, redirect_stdout(StringIO()):
            ruta = Path(tmp) / "corte.json"
            actualizar(AHORA, ruta, enviar)
            previo = ruta.read_bytes()
            self.assertEqual(len(cargar(ruta)["partidos"]), len(TORNEOS))
            actualizar(AHORA.replace(minute=15), ruta, enviar)
            self.assertEqual(ruta.read_bytes(), previo)
            parcial = ejemplo()
            parcial["competitions"][0]["status"]["type"].update(state="in", completed=False)
            actualizar(AHORA, ruta, lambda c, *_: (c, [parcial], None))
            self.assertEqual(ruta.read_bytes(), previo)
            with self.assertRaises(RuntimeError):
                actualizar(AHORA, ruta, lambda c, *_: (c, [], "TimeoutError"))
            self.assertEqual(ruta.read_bytes(), previo)
            actualizar(AHORA, ruta, lambda c, *_: (c, [ejemplo(goles=(3, 1))], None))
            self.assertEqual(cargar(ruta)["partidos"]["liga-120"]["g"], [3, 1])


from sincronizar import aplicar, BASE, clasificar, ID
import json


def partido(competencia, etapa, a, b, goles=None, tramo="", pen=None, grupo="", n=1):
    valor = dict(
        t=competencia,
        fase=etapa,
        fecha=f"2027-02-{n%28+1:02d}",
        local=[a, a, str(90000 + n), "A"],
        visita=[b, b, str(95000 + n), "B"],
        tramo=tramo,
        grupo=grupo,
        id=str(n),
    )
    if goles is not None:
        valor["g"] = goles
    if pen is not None:
        valor["pen"] = pen
    return valor


class Integracion(unittest.TestCase):
    def setUp(self):
        self.d = json.loads((BASE / "datos_2027.json").read_text("utf-8"))

    def aplicar(self, *ps):
        corte = {"anio": 2027, "partidos": dict(enumerate(ps))}
        return aplicar(self.d, corte)

    def test_padrón_y_criterio_de_liga(self):
        self.assertEqual(set(ID.values()), set(self.d["liga"]["equipos"]))
        ev = partido("liga", "torneo-apertura", "Racing Club", "Godoy Cruz Antonio Tomba", [2, 0])
        self.assertEqual(self.aplicar(ev)["liga"]["partidos"][1][3:], [2, 0, "finalizado"])
        ev["fase"] = "clausura---final"
        resultado = self.aplicar(ev)
        self.assertEqual(resultado["liga"], self.d["liga"])
        self.assertEqual(resultado["simulador"]["automaticos"]["cl-3"][0]["g"], [2, 0])

    def test_cierre_editorial_y_conflicto(self):
        a = partido("liga", "torneo-apertura", "Racing", "Godoy Cruz", [1, 0])
        b = partido("liga", "torneo-apertura", "Racing", "Godoy Cruz", [3, 1], n=2)
        self.assertEqual(self.aplicar(a, b)["liga"], self.d["liga"])
        self.d["liga"]["partidos"][1][3:] = [0, 1, "adjudicado"]
        self.assertEqual(self.aplicar(a)["liga"], self.d["liga"])
        self.assertEqual(
            self.aplicar(dict(a, local=b["visita"], visita=b["local"]))["liga"], self.d["liga"]
        )

    def test_ambos_playoffs_y_fases(self):
        for tipo, torneo in [("apertura", "ap"), ("clausura", "cl")]:
            for k, ronda in enumerate(["round-of-16", "quarterfinals", "semifinals", "final"]):
                p = partido(
                    "liga", tipo + "---" + ronda, "Boca Juniors", "River Plate", [1, 1], pen=[5, 4]
                )
                d = self.aplicar(p)
                self.assertEqual(d["liga"], self.d["liga"])
                self.assertEqual(d["simulador"]["automaticos"][torneo + "-" + str(k)][0]["pen"], [5, 4])

    def test_supercopas_separadas(self):
        sa = partido("sa", "2026-supercopa", "Boca Juniors", "River Plate", [0, 1])
        si = partido("si", "supercopa-internacional", "River Plate", "Boca Juniors", [2, 2], pen=[3, 4])
        r = self.aplicar(sa, si)["simulador"]["resultados"]
        self.assertEqual(r["super-0-0"]["g"], [0, 1])
        self.assertEqual(r["super-0-1"]["pen"], [3, 4])
        self.assertEqual(len(r), 2)

    def test_copa_argentina_y_clubes_ambiguos(self):
        a = partido("ca", "round-of-64", "Talleres de Remedios", "Banfield", [0, 0], pen=[5, 4])
        b = partido("ca", "round-of-64", "Huracán", "Gimnasia desconocido", [1, 2])
        c = self.aplicar(a, b)
        self.assertEqual(len(c["seguimiento"]["pendientes"]), 1)
        self.assertEqual(
            c["simulador"]["automaticos"]["ca-0"][0]["a"], "Talleres de Remedios de Escalada"
        )

    def test_serie_con_penales_y_vuelta_invertida(self):
        for torneo, a, b, k in [
            ("lib", "Real Potosí", "Melgar", 0),
            ("sud", "Nacional Potosí", "Aurora", 0),
            ("sud", "Lanús", "Boca Juniors", 2),
            ("lib", "River Plate", "Flamengo", 4),
        ]:
            fase = {0: "first-stage", 2: "knockout-round-playoffs", 4: "round-of-16"}[k]
            uno = partido(torneo, fase, a, b, [1, 0], "1", n=1)
            dos = partido(torneo, fase, b, a, [2, 1], "2", [5, 3], n=2)
            key = torneo + "-" + str(k)
            self.assertEqual(
                self.aplicar(uno)["simulador"]["automaticos"][key][0]["g"], [1, 0, None, None]
            )
            z = self.aplicar(dos, uno)["simulador"]["automaticos"][key][0]
            self.assertEqual(z, {"a": a, "b": b, "g": [1, 0, 1, 2], "pen": [3, 5]})
            self.assertFalse(self.aplicar(dos)["simulador"]["automaticos"])
            self.assertFalse(self.aplicar(uno, dict(dos, g=[4, 1]))["simulador"]["automaticos"])

    def test_final_libertadores_y_sudamericana(self):
        a = partido("lib", "final", "Boca Juniors", "River Plate", [2, 1])
        b = partido("sud", "final", "Lanús", "Corinthians", [0, 0], pen=[4, 5])
        r = self.aplicar(a, b)["simulador"]["automaticos"]
        self.assertEqual(r["lib-7"][0]["g"], [2, 1])
        self.assertEqual(r["sud-6"][0]["pen"], [4, 5])

    def test_ocho_grupos_que_no_se_mezclan(self):
        jugadores = self.d["simulador"]["lib"] + ["Melgar", "Santos", "Everton", "The Strongest"]
        juegos = []
        for i, letra in enumerate("ABCDEFGH"):
            ts = jugadores[4 * i : 4 * i + 4]
            for a in ts:
                for b in ts:
                    if a != b:
                        juegos.append(
                            partido(
                                "lib",
                                "group-stage",
                                a,
                                b,
                                [1, 0] if not juegos else None,
                                grupo="2027 CONMEBOL Libertadores - Group " + letra,
                                n=len(juegos),
                            )
                        )
        d = self.aplicar(*juegos)
        self.assertEqual(len(d["copas"]["libertadores"]["grupos"]), 8)
        self.assertEqual(d["seguimiento"]["cobertura"][4][1:3], [96, 1])
        self.assertNotIn("libertadores", self.aplicar(*juegos[:-1])["copas"])

    def test_sin_confundir_grupos_y_cruces(self):
        for torneo, fases in [
            (
                "lib",
                [
                    "first-stage",
                    "second-stage",
                    "third-stage",
                    "group-stage",
                    "round-of-16",
                    "quarterfinals",
                    "semifinals",
                    "final",
                ],
            ),
            (
                "sud",
                [
                    "first-stage",
                    "group-stage",
                    "knockout-round-playoffs",
                    "round-of-16",
                    "quarterfinals",
                    "semifinals",
                    "final",
                ],
            ),
            (
                "ca",
                ["round-of-64", "round-of-32", "round-of-16", "quarterfinals", "semifinals", "final"],
            ),
        ]:
            for i, fase in enumerate(fases):
                self.assertEqual(clasificar({"t": torneo, "fase": fase}), (torneo, i))


if __name__ == "__main__":
    unittest.main()
