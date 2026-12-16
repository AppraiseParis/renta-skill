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
          "location": {"loyer_mensuel_hc": 1000, "vacance_mois": 0, "entretien_pct": 0, "impayes_pct": 0, "gli_pct": 0,
                       "capex_pct": 0, "relocation_mois": 0},
          "fiscalite": {"regime": "foncier_micro", "tmi": 0.0},
          "projection": {"horizon": 10, "appreciation": {"ct": 0, "mt": 0, "lt": 0}, "revalorisation_loyer": 0,
                         "inflation_charges": 0, "frais_vente": 0}}


class TestRenta(unittest.TestCase):
    def test_lmnp_reintegre_le_bati_seul(self):
        """Appli 1.48.0 : la plus-value réintègre la part du bâti dans l'amortissement déduit, pas le mobilier."""
        p = {**PROJET, "achat": dict(PROJET["achat"], meubles=7000), "location": dict(PROJET["location"], loyer_mensuel_hc=3000),
             "fiscalite": {"regime": "lmnp_reel", "tmi": 0.3}}
        _, ann, _, _ = renta.calculer(p, F)
        bati_an = 215000 * (1 - 0.15) / 30          # (prix + notaire) hors terrain, 30 ans ; loyer assez haut pour tout déduire
        self.assertAlmostEqual(ann[9]["amortissements_cumules"], round(bati_an * 10), delta=1)
        self.assertAlmostEqual(ann[9]["plus_value"]["amortissements_reintegres"], round(bati_an * 10), delta=1)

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

    def test_parite_appli_annee_1(self):
        """Projet d'exemple saisi tel quel dans l'appli Renta (réglages par défaut) : mêmes coût, crédit,
        NOI, DSCR et cash-flow. Appli : coût 335 050 €, emprunt 295 050 €, mensualité 1 770 €, NOI 8 678 €,
        DSCR 0,41, cash-flow −1 047 €/mois. L'euro d'écart sur le NOI vient de la vacance : 0,5 mois ici,
        4,17 % saisis dans l'appli."""
        import json
        sys.path.insert(0, os.path.join(SKILL, "scripts"))
        import app_renta
        with open(os.path.join(SKILL, "exemples", "projet-exemple.json"), encoding="utf-8") as f:
            p = json.load(f)
        v = app_renta.indicateurs(p, F, renta.calculer)
        self.assertEqual(v["ind"]["cout_total"], 335050)
        self.assertEqual(v["ind"]["emprunt"], 295050)
        self.assertEqual(v["ind"]["mensualite"] + v["ind"]["assurance_mensuelle"], 1770)
        self.assertAlmostEqual(v["noi"], 8678, delta=1)
        self.assertEqual(round(v["dscr"], 2), 0.41)
        self.assertEqual(v["cf_m"], -1047)
        # Scénarios (computeScenarios) : Prudent 6 646 € / 0,29 / −15 976 € ; Optimiste 10 165 € / 0,50 / −10 180 €.
        pr = app_renta.scenario(p, F, renta.calculer, 0.90, 0.0075, 0.10)
        op = app_renta.scenario(p, F, renta.calculer, 1.10, -0.005, 0.03)
        self.assertEqual((round(pr["noi"]), round(pr["dscr"], 2), round(pr["cf_an"])), (6646, 0.29, -15976))
        self.assertEqual((round(op["noi"]), round(op["dscr"], 2), round(op["cf_an"])), (10165, 0.50, -10180))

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

    def test_taxe_fonciere_estimee_et_zone_tendue(self):
        pub = {"taxe_fonciere": {"etat": "ok", "valeur": 20.0, "detail": {}, "source": "DGFiP", "url": "https://exemple.org/tf",
                                 "millesime": "exercice 2025", "consulte_le": "2026-12-01"},
               "zonage_tlv": {"etat": "ok", "valeur": True, "detail": {"zonage": "Zone tendue"}, "source": "TLV",
                              "url": "https://exemple.org/tlv", "millesime": "zonage en vigueur", "consulte_le": "2026-12-01"}}
        p = {**PROJET, "bien": {"surface": 40, "type": "appartement"}, "location": dict(PROJET["location"]), "donnees_publiques": pub}
        _, notes = renta.donnees_publiques(p, F, False)
        self.assertEqual(p["location"]["taxe_fonciere"], 600)  # 40 m² × 150 € × 50 % × 20 %
        self.assertIn("hors avis d'imposition", p["location"]["taxe_fonciere_estimation"])
        self.assertTrue(any("zone tendue" in n for n in notes))
        p3 = {**p, "location": dict(PROJET["location"], loyer_mensuel_hc=1300), "donnees_publiques": {**pub, "encadrement": {
            "etat": "ok", "valeur": True, "detail": {"plafond": 30.0, "quartier": "Q", "territoire": "Paris"}, "source": "Paris",
            "url": "https://exemple.org/enc", "millesime": "arrêté 2025", "consulte_le": "2026-12-01"}}}
        _, n4 = renta.donnees_publiques(p3, F, False)
        self.assertTrue(any("loyer légal plafonne à 1 200" in n for n in n4), n4)
        # appli 1.49.0 : manque à gagner annuel, (1 300 − 1 200) × 12
        self.assertTrue(any("1 200 € par an de moins" in n and "novembre 2028" in n for n in n4), n4)
        # le loyer de référence saisi prime sur celui des données publiques, et vaut sans elles
        p5 = {**p3, "location": dict(p3["location"], loyer_reference_majore_m2=31.0), "donnees_publiques": {}}
        _, n5 = renta.donnees_publiques(p5, F, False)
        self.assertTrue(any("31,0 €/m², saisi" in n and "720 € par an de moins" in n for n in n5), n5)
        # dans la tolérance de 0,5 % : pas d'alerte
        p6 = {**p5, "location": dict(p5["location"], loyer_reference_majore_m2=32.4)}
        self.assertFalse(any("par an de moins" in n for n in renta.donnees_publiques(p6, F, False)[1]))
        # un montant saisi n'est jamais remplacé
        p2 = {**p, "location": {**PROJET["location"], "taxe_fonciere": 900}}
        renta.donnees_publiques(p2, F, False)
        self.assertEqual(p2["location"]["taxe_fonciere"], 900)
        # sans données ni montant : le dossier le dit
        _, n3 = renta.donnees_publiques({**PROJET, "location": dict(PROJET["location"])}, F, False)
        self.assertTrue(any("compte pour zéro" in n for n in n3))

    def test_type_non_couvert(self):
        import json
        import subprocess
        import tempfile
        tmp = tempfile.mkdtemp()
        with open(os.path.join(tmp, "p.json"), "w", encoding="utf-8") as f:
            json.dump({**PROJET, "bien": {"type": "commerce"}}, f)
        r = subprocess.run([sys.executable, os.path.join(SKILL, "scripts", "renta.py"), os.path.join(tmp, "p.json"),
                            "--sortie", os.path.join(tmp, "s")], capture_output=True, text=True)
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("non couvert par cette version", r.stderr)

    def test_rapport_au_format_de_l_appli(self):
        _, rap = self.lancer()
        app = rap["app"]
        self.assertEqual(app["gabarit"], "renta")
        cles = [x["cle"] for x in app["sections"]]
        self.assertEqual(cles[:3], ["synthese", "validation", "analyse"])  # MANIF de l'appli
        self.assertEqual(cles[-2:], ["glossaire", "sources"])
        notation = next(x for x in app["sections"] if x["cle"] == "notation")
        self.assertEqual(sum(c["max"] for c in notation["cats"]), 100)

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
