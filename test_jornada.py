"""Pruebas del monitor y la vista de partidos. No requieren conexión."""
from datetime import datetime, timedelta
import json
from pathlib import Path
import unittest

from fuente import ARG, TORNEOS
from jornada import integrar, leer_evento, renovar, vista_dia
from sincronizar import aplicar
from test_resultados import ejemplo, partido

AHORA = datetime(2027, 1, 24, 23, 55, tzinfo=ARG)


def en_juego(goles=(1, 0), estado="STATUS_IN_PROGRESS"):
    ev = ejemplo(estado=estado, goles=goles)
    comp = ev["competitions"][0]
    comp["timeValid"] = True
    comp["status"].update(displayClock="32'")
    comp["status"]["type"].update(state="in", completed=False)
    return ev


class Jornada(unittest.TestCase):
    def setUp(self):
        self.base = json.loads(Path(__file__).with_name("datos_2027.json").read_text("utf-8"))
        self.corte = dict(anio=2027, partidos={})

    def datos(self, *eventos):
        estado = dict(eventos={str(i): p for i, p in enumerate(eventos)}, consulta=AHORA)
        ampliado = integrar(self.corte, estado, AHORA)
        d = aplicar(self.base, ampliado)
        return d, vista_dia(d, ampliado, estado, AHORA)["partidos"]

    def test_parcial_no_se_guarda_ni_suma_puntos(self):
        p = leer_evento("liga", en_juego((0, 0)), AHORA)
        self.assertEqual((p["fecha"], p["hora"], p["reloj"]), ("2027-01-24", "23:30", "32'"))
        self.assertEqual(p["parcial"], [0, 0])
        self.assertNotIn("g", p)
        d, filas = self.datos(p)
        self.assertEqual(filas[0]["parcial"], [0, 0])
        self.assertEqual(d["liga"], self.base["liga"])
        self.assertFalse(self.corte["partidos"])

    def test_medianoche_y_suspension(self):
        ahora = AHORA + timedelta(minutes=40)
        self.assertEqual(leer_evento("liga", en_juego(), ahora)["parcial"], [1, 0])
        for tipo in ["STATUS_SUSPENDED", "STATUS_DELAYED", "STATUS_CANCELED"]:
            p = leer_evento("liga", en_juego(estado=tipo), ahora)
            self.assertIn("incidencia", p)
            self.assertNotIn("parcial", p)
            self.assertNotIn("g", p)

    def test_fallo_y_caducidad(self):
        parcial = leer_evento("liga", en_juego(), AHORA)
        final = leer_evento("liga", ejemplo(), AHORA)
        estado = renovar({}, AHORA, lambda _: ({"p": parcial, "f": final}, set()))
        nuevo = renovar(estado, AHORA, lambda _: ({}, set(TORNEOS)))
        self.assertEqual(nuevo["eventos"], {"f": final})
        self.assertEqual(nuevo["exito"], AHORA)
        tardio = integrar(self.corte, estado, AHORA + timedelta(minutes=3))
        self.assertEqual(tardio["partidos"], {"f": final})

    def test_final_reemplaza_vivo_y_respeta_correccion(self):
        parcial = leer_evento("liga", en_juego(), AHORA)
        final = leer_evento("liga", ejemplo(goles=(2, 2)), AHORA)
        vivo = renovar({}, AHORA, lambda _: ({"a": parcial}, set()))
        cierre = renovar(vivo, AHORA, lambda _: ({"a": final}, set()))
        self.assertEqual(cierre["eventos"]["a"]["g"], [2, 2])
        self.assertNotIn("parcial", cierre["eventos"]["a"])
        self.corte["partidos"]["a"] = dict(final, g=[1, 2])
        self.assertEqual(integrar(self.corte, cierre, AHORA)["partidos"]["a"]["g"], [1, 2])
        self.base["liga"]["partidos"][1][3:] = [0, 3, "adjudicado"]
        d, filas = self.datos(parcial)
        self.assertEqual(filas[0]["g"], [0, 3])
        self.assertNotIn("parcial", filas[0])

    def test_playoff_y_tanda_aislados(self):
        ev = en_juego((1, 1), "STATUS_SHOOTOUT")
        ev["season"]["slug"] = "clausura---final"
        for lado in ev["competitions"][0]["competitors"]:
            lado["shootoutScore"] = 4 if lado["homeAway"] == "home" else 3
        p = leer_evento("liga", ev, AHORA)
        d, filas = self.datos(p)
        self.assertEqual(filas[0]["t"], "cl")
        self.assertEqual(filas[0]["tanda"], [4, 3])
        self.assertEqual(filas[0]["parcial"], [1, 1])
        self.assertEqual(d["liga"], self.base["liga"])
        self.assertNotIn("pen", filas[0])
        self.assertEqual(d["simulador"]["automaticos"]["cl-3"][0]["g"], [None, None])

    def test_global_en_orden_del_partido_actual(self):
        ida = partido("lib", "first-stage", "Real Potosí", "Melgar", [1, 0], "1")
        vuelta = partido("lib", "first-stage", "Melgar", "Real Potosí", tramo="2", n=2)
        d, filas = self.datos(ida, dict(vuelta, parcial=[2, 0], reloj="52'"))
        self.assertEqual(filas[1]["ida"], [0, 1])
        self.assertEqual(filas[1]["tramo"], "Vuelta")
        self.assertEqual(d["simulador"]["automaticos"]["lib-0"][0]["g"], [1, 0, None, None])

    def test_no_acepta_partidos_futuros_en_juego_o_cruces_desconocidos(self):
        ev = en_juego()
        ev["date"] = "2027-01-26T01:00Z"
        self.assertIsNone(leer_evento("liga", ev, AHORA))
        p = leer_evento("liga", en_juego(), AHORA)
        p["local"] = ["Otro", "", "90001", ""]
        self.assertEqual(self.datos(p)[1], [])


class Continuidad(unittest.TestCase):
    def test_reloj_del_servidor_sin_lector(self):
        # Dos ciclos completos sin llamar a leer() ni a ninguna función de Streamlit.
        from threading import Event, Lock
        from types import SimpleNamespace
        from unittest.mock import patch
        from jornada import Monitor

        class Reloj:
            def __init__(self):
                self.intervalos = []

            def wait(self, segundos):
                self.intervalos.append(segundos)

            def clear(self):
                pass

        proceso = SimpleNamespace(lock=Lock(), estado={}, listo=Event(), despertar=Reloj(), lectura=0)
        refs = iter([proceso, proceso, None])
        with patch("jornada.datetime") as hora, patch("jornada.time.monotonic", return_value=900), \
                patch("jornada.recolectar", return_value=({}, set())) as datos:
            hora.now.return_value = AHORA
            Monitor._reloj(lambda: next(refs))
        self.assertEqual(datos.call_count, 2)
        self.assertEqual(proceso.estado["ciclos"], 2)
        self.assertEqual(proceso.despertar.intervalos, [300, 300])

    def test_activo_sin_lectores_mantiene_el_minuto(self):
        from threading import Event, Lock
        from types import SimpleNamespace
        from unittest.mock import patch, Mock
        from jornada import Monitor

        vivo = leer_evento("liga", en_juego(), AHORA)
        proceso = SimpleNamespace(lock=Lock(), estado={}, listo=Event(), despertar=Mock(), lectura=0)
        refs = iter([proceso, None])
        with patch("jornada.datetime") as hora, patch("jornada.time.monotonic", return_value=900), \
                patch("jornada.recolectar", return_value=({"liga-120": vivo}, set())):
            hora.now.return_value = AHORA
            Monitor._reloj(lambda: next(refs))
        self.assertEqual(proceso.estado["ciclos"], 1)
        proceso.despertar.wait.assert_called_once_with(60)
