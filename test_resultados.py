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
    lados = [dict(homeAway=lado, team=dict(id=str(i+1), displayName=equipo), score=str(goles[i]))
             for i, (lado, equipo) in enumerate([("home", "Racing Club"), ("away", "Godoy Cruz")])]
    if pen is not None:
        for item, v in zip(lados, pen):
            item["shootoutScore"] = v
    return dict(id="120", date=f"{anio}-01-25T02:30Z", season=dict(year=anio, slug=fase),
                competitions=[dict(competitors=lados[::-1], status=dict(type=dict(
                    state="post", name=estado, completed=True)))])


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
            actualizar(AHORA, ruta, lambda c,*_: (c, [parcial], None))
            self.assertEqual(ruta.read_bytes(), previo)
            with self.assertRaises(RuntimeError):
                actualizar(AHORA, ruta, lambda c,*_: (c, [], "TimeoutError"))
            self.assertEqual(ruta.read_bytes(), previo)
            actualizar(AHORA, ruta, lambda c,*_: (c, [ejemplo(goles=(3, 1))], None))
            self.assertEqual(cargar(ruta)["partidos"]["liga-120"]["g"], [3, 1])


if __name__ == "__main__":
    unittest.main()
