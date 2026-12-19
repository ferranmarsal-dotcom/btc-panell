"""Proves bàsiques: python3 -m unittest discover -s tests"""
import os
import sys
import unittest

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from sistema import regles  # noqa: E402
from sistema.risc import pla_risc  # noqa: E402


def barres(tancaments):
    return [{"data": f"2024-{1 + i // 28:02d}-{1 + i % 28:02d}", "o": c, "h": c + 1, "l": c - 1, "c": c}
            for i, c in enumerate(tancaments)]


class Regles(unittest.TestCase):
    def test_sma(self):
        self.assertEqual(regles.sma([1, 2, 3, 4], 2), [None, 1.5, 2.5, 3.5])

    def test_rsi_extrems(self):
        self.assertGreater(regles.rsi(list(range(1, 40)))[-1], 99)
        self.assertLess(regles.rsi(list(range(40, 1, -1)))[-1], 1)

    def test_ruptura_entra_i_surt(self):
        b = barres([100] * 25 + [110] * 5 + [80] * 3)
        p = regles.pos_ruptura(b)
        self.assertEqual(p[24], 0)
        self.assertEqual(p[25], 1)      # supera el màxim de 20 dies
        self.assertEqual(p[30], 0)      # perd el mínim de 10 dies
        self.assertEqual(regles.accio(p[:26]), "COMPRA")
        self.assertEqual(regles.accio(p[:31]), "VENDA")

    def test_backtest_sense_mirar_el_futur(self):
        b = barres([100, 100, 200, 200])
        self.assertAlmostEqual(regles.backtest(b, [0, 1, 1, 1], "2024-01-01", comissio_pb=0)["rendiment"], 1.0)
        # entrar el dia de la pujada no en cobra el guany
        self.assertAlmostEqual(regles.backtest(b, [0, 0, 1, 1], "2024-01-01", comissio_pb=0)["rendiment"], 0.0)

    def test_risc_fa_servir_la_banda_mes_ampla(self):
        b = barres([100] * 30)
        base = pla_risc(b, 10000, 1)
        ampla = pla_risc(b, 10000, 1, {"q10": [80, 70], "antiga": False})
        antiga = pla_risc(b, 10000, 1, {"q10": [80, 70], "antiga": True})
        self.assertEqual(ampla["stop"], 70)
        self.assertLess(ampla["unitats"], base["unitats"])
        self.assertEqual(antiga["stop"], base["stop"])
        self.assertAlmostEqual(ampla["perdua_max"], 100, places=6)


if __name__ == "__main__":
    unittest.main()
