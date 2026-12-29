"""Repère de prix : les ventes proches, comme l'application renta.immo. Ventes fictives, sans réseau."""
import json
import os
import sys
import tempfile
import unittest
from unittest import mock

ICI = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [ICI, os.path.join(os.path.dirname(ICI), "renta", "scripts")]
import ventes_proches as V  # noqa: E402
from fixtures import LAT, LON, ligne  # noqa: E402
from immo_commun.selection import ChoixRefuse  # noqa: E402
from moteur_app.js import date_parse  # noqa: E402

NOW = date_parse("2026-01-01")
BIEN = {"lat": LAT, "lon": LON, "type": "appartement", "surface": 60, "code_commune": "75111"}


def ventes(n, pas=0.0003, prix=10000, lat=LAT, nom="V", surface=60):
    return [ligne(f"{nom}{i}", "2025-06-15", (prix + 100 * i) * surface, "Appartement", surface, 3, lat + pas * (i + 1), LON, f"{nom}{i}")
            for i in range(n)]


class TestVentesProches(unittest.TestCase):
    def test_douze_plus_proches(self):
        r = V.comparer(BIEN, "x", ventes(20), maintenant_ms=NOW)
        self.assertEqual((r["repere"], r["n"]), ("proches", 12))
        self.assertEqual({c["id_mutation"] for c in r["comparables"]}, {f"V{i}" for i in range(12)})
        self.assertEqual(r["mediane"], 10550)              # médiane de 10 000 à 11 100, sans actualisation
        self.assertEqual(r["periode"], ["06/2025", "06/2025"])

    def test_surface_hors_bande_ecartee(self):
        r = V.comparer(BIEN, "x", ventes(6) + ventes(6, nom="G", surface=80, prix=5000), maintenant_ms=NOW)
        self.assertEqual({c["id_mutation"][0] for c in r["comparables"]}, {"V"})

    def test_moins_de_cinq_ventes(self):
        self.assertIsNone(V.comparer(BIEN, "x", ventes(4), maintenant_ms=NOW))     # hors ligne : aucun repère
        rep = {"data": [{"libelle_geo": "Commune fictive", "med_prix_m2_whole_appartement": 2069, "nb_ventes_whole_appartement": 331}]}
        with mock.patch.object(V, "collecter", return_value=[]), mock.patch.object(V.D, "_get_json", return_value=rep):
            r = V.comparer(BIEN, "x", maintenant_ms=NOW)
        self.assertEqual((r["repere"], r["mediane"], r["n"], r["commune"]), ("commune", 2069, 331, "Commune fictive"))

    def test_hors_paris(self):
        r = V.comparer({**BIEN, "lat": 45.76, "code_commune": "69383"}, "x", ventes(8, lat=45.76), maintenant_ms=NOW)
        self.assertEqual((r["repere"], r["n"]), ("proches", 8))

    def test_choix_de_l_utilisateur(self):
        L = ventes(14)
        r = V.comparer(BIEN, "x", L, {"exclure": {"V0": "vente en famille"}, "inclure": ["V13"]}, maintenant_ms=NOW)
        ids = {c["id_mutation"] for c in r["comparables"]}
        self.assertNotIn("V0", ids)
        self.assertIn("V13", ids)
        with self.assertRaises(ChoixRefuse):
            V.comparer(BIEN, "x", L, {"exclure": ["ABSENTE"]}, maintenant_ms=NOW)

    def test_fichier_rejoue_les_memes_ventes(self):
        with tempfile.TemporaryDirectory() as tmp:
            f = os.path.join(tmp, "comparables.json")
            a = V.comparer(BIEN, "x", ventes(12), fichier=f, maintenant_ms=NOW)
            with open(f, encoding="utf-8") as h:
                self.assertEqual(len(json.load(h)["retenues"]), 12)
            b = V.comparer(BIEN, "x", [], fichier=f, maintenant_ms=NOW)
            self.assertEqual(a["comparables"], b["comparables"])


if __name__ == "__main__":
    unittest.main()
