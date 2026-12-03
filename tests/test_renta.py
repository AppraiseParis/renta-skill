import os
import sys
import unittest

ICI = os.path.dirname(os.path.abspath(__file__))
SKILL = os.path.join(os.path.dirname(ICI), "renta")
sys.path.insert(0, os.path.join(SKILL, "scripts"))
import yaml  # noqa: E402
import renta  # noqa: E402

with open(os.path.join(SKILL, "bareme", "fiscalite.yaml"), encoding="utf-8") as f:
    F = yaml.safe_load(f)

PROJET = {"achat": {"prix": 200000, "travaux": 0, "meubles": 0, "frais_notaire": 15000},
          "financement": {"apport": 215000, "taux": 0.0, "duree_ans": 20, "assurance_taux": 0},
          "location": {"loyer_mensuel_hc": 1000, "vacance_mois": 0, "entretien_pct": 0},
          "fiscalite": {"regime": "foncier_micro", "tmi": 0.0},
          "projection": {"horizon": 10, "appreciation": {"ct": 0, "mt": 0, "lt": 0}, "revalorisation_loyer": 0,
                         "inflation_charges": 0, "frais_vente": 0}}


class TestRenta(unittest.TestCase):
    def test_tri_simple(self):
        self.assertAlmostEqual(renta.tri([-100, 110]), 0.10, places=4)

    def test_sans_credit_rendement(self):
        ind, ann, _, _ = renta.calculer(PROJET, F)
        self.assertAlmostEqual(ind["rendement_brut"], 0.06, places=4)
        self.assertEqual(ann[0]["cash_flow"], 12000 - round(12000 * 0.7 * 0.172))

    def test_plus_value_exoneree_apres_30_ans(self):
        pv = renta.impot_plus_value(F, 400000, 200000, 15000, 0, 0, 0, 30, "foncier_micro")
        self.assertEqual(pv["impot"], 0)

    def test_plus_value_ir_exoneree_a_22_ans(self):
        pv = renta.impot_plus_value(F, 400000, 200000, 15000, 0, 0, 0, 22, "foncier_micro")
        self.assertEqual(pv["abattement_ir"], 1.0)
        self.assertGreater(pv["impot"], 0)

    def test_reintegration_lmnp(self):
        a = renta.impot_plus_value(F, 300000, 200000, 15000, 0, 0, 0, 10, "lmnp_reel")
        b = renta.impot_plus_value(F, 300000, 200000, 15000, 0, 0, 40000, 10, "lmnp_reel")
        self.assertGreater(b["impot"], a["impot"])

    def test_plafond_micro(self):
        p = dict(PROJET, location={"loyer_mensuel_hc": 2000, "vacance_mois": 0})
        _, _, alertes, _ = renta.calculer(p, F)
        self.assertTrue(alertes)



class TestEtudeMarche(unittest.TestCase):
    NOTE = {"texte": "La vacance locative atteint 6,2 % [1].",
            "sources": [{"titre": "Recensement", "url": "https://exemple.org/c", "date": "2026-06"}]}

    def lancer(self, marche=None):
        import json
        import subprocess
        import tempfile
        tmp = tempfile.mkdtemp()
        with open(os.path.join(tmp, "projet.json"), "w", encoding="utf-8") as f:
            json.dump(PROJET, f)
        if marche is not None:
            with open(os.path.join(tmp, "marche.json"), "w", encoding="utf-8") as f:
                json.dump(marche, f)
        r = subprocess.run([sys.executable, os.path.join(SKILL, "scripts", "renta.py"), os.path.join(tmp, "projet.json"),
                            "--sortie", os.path.join(tmp, "s")], capture_output=True, text=True)
        if r.returncode:
            return r, None
        with open(os.path.join(tmp, "s", "rapport.json"), encoding="utf-8") as f:
            return r, json.load(f)

    def test_rubrique_presente_ou_omise(self):
        _, sans = self.lancer()
        self.assertNotIn("marche_locatif", sans["sections"])
        _, avec = self.lancer(self.NOTE)
        self.assertEqual(avec["sections"]["marche_locatif"]["titre"], "Marché locatif et immobilier")

    def test_note_sans_source_refusee(self):
        r, _ = self.lancer({**self.NOTE, "sources": []})
        self.assertNotEqual(r.returncode, 0)


if __name__ == "__main__":
    unittest.main()
