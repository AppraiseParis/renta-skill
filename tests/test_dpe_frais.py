"""Mode d'achat et DPE recalculé : valeurs de l'application renta.immo 1.55.0, figées."""
import copy
import json
import os
import sys
import unittest

ICI = os.path.dirname(os.path.abspath(__file__))
SKILL = os.path.join(os.path.dirname(ICI), "renta")
sys.path.insert(0, os.path.join(SKILL, "scripts"))
import yaml  # noqa: E402
import dossier  # noqa: E402
import dpe_reclassement as DR  # noqa: E402
import frais_achat as FA  # noqa: E402
import renta  # noqa: E402

with open(os.path.join(SKILL, "bareme", "fiscalite.yaml"), encoding="utf-8") as f:
    F = yaml.safe_load(f)
with open(os.path.join(SKILL, "exemples", "projet-exemple.json"), encoding="utf-8") as f:
    PROJET = json.load(f)


def projet(achat=None, bien=None):
    p = copy.deepcopy(PROJET)
    p["achat"].update(achat or {})
    p["bien"].update(bien or {})
    return p


class TestFraisAchat(unittest.TestCase):
    def test_amiable_sans_supplement(self):
        for mode in ("amiable", None, ""):
            self.assertEqual(FA.frais_mode_achat(mode, 250000, 9999, 0.05)["total"], 0)

    def test_baremes(self):
        self.assertAlmostEqual(FA.par_tranches(200000, FA.EMOL_VENTE), 251.55 + 167.58 + 457.52 + 1118.6, places=2)
        self.assertAlmostEqual(FA.par_tranches(200000, FA.EMOL_ADJUDICATION), 503.1 + 335.16 + 915.47 + 2235.8, places=2)
        self.assertEqual(FA.par_tranches(-5, FA.EMOL_VENTE), 0)

    def test_encheres_difference_et_frais_prealables(self):
        ecart = (FA.par_tranches(200000, FA.EMOL_ADJUDICATION) - FA.par_tranches(200000, FA.EMOL_VENTE)) * 1.2
        r = FA.frais_mode_achat("encheres", 200000)
        self.assertAlmostEqual(r["total"], ecart + 4800, places=2)
        self.assertAlmostEqual(sum(x[2] for x in r["lignes"]), r["total"], places=2)
        self.assertAlmostEqual(FA.frais_mode_achat("encheres", 200000, frais_prealables_pct=0)["total"], ecart, places=2)

    def test_interactive(self):
        self.assertEqual(FA.frais_mode_achat("interactive", 250000, 8000)["total"], 8000)
        r = FA.frais_mode_achat("interactive", 250000, 0)
        self.assertEqual((r["total"], r["estime"]), (0, False))
        r = FA.frais_mode_achat("interactive", 200000)
        self.assertTrue(r["estime"])
        self.assertAlmostEqual(r["total"], (45735 * 0.05 + (200000 - 45735) * 0.025) * 1.2, places=2)

    def test_cout_total_de_l_application(self):
        """Mêmes saisies dans l'application : coût total à l'euro."""
        for achat, cout in (({}, 335050), ({"mode": "interactive"}, 345122), ({"mode": "interactive", "negociation_notaire": 8000}, 343050),
                            ({"mode": "encheres"}, 345265), ({"mode": "encheres", "frais_prealables_pct": 0.01}, 341205)):
            ind = renta.calculer(projet(achat), F)[0]
            self.assertEqual(ind["cout_total"], cout, achat)
            self.assertEqual(ind["cout_total"] - ind["frais_mode_achat"], 335050)

    def test_agence_ignoree_hors_vente_amiable(self):
        self.assertEqual(renta.calculer(projet({"mode": "encheres", "frais_agence": 9000}), F)[0]["cout_total"], 345265)
        self.assertEqual(renta.calculer(projet({"frais_agence": 9000}), F)[0]["cout_total"], 344050)

    def test_refus(self):
        for achat, bien in (({"mode": "viager"}, {}), ({"mode": "encheres"}, {"pays": "Portugal"}), ({}, {"dpe": "Z"}),
                            ({}, {"dpe_energie": "gaz"}), ({}, {"dpe_base": 2.0}), ({}, {"dpe_part_elec": 60})):
            with self.assertRaises(dossier.Refus, msg=f"{achat} {bien}"):
                dossier.preparer(projet(achat, bien), F)


class TestDpe(unittest.TestCase):
    def r(self, classe, energie="elec", base=1.9, **k):
        return DR.reclasser(classe, energie, base, 1.7, surface=k.pop("surface", 50), **k)

    def test_facteur_selon_la_date(self):
        self.assertIsNone(DR.facteur_a_la_date("2021-06-30"))
        for jour, f in (("2021-07-01", 2.3), ("2025-12-31", 2.3), ("2026-01-01", 1.9), ("2026-12-31", 1.9), ("2027-01-01", 1.7)):
            self.assertEqual(DR.facteur_a_la_date(jour)[1], f)
        self.assertEqual(DR.facteur_connu(1.901), 1.9)
        self.assertIsNone(DR.facteur_connu(2.05))

    def test_classes_de_dpe_reels(self):
        for etiquette, cep, eges, s in (("C", 221, 8, 14.8), ("G", 622, 24, 14.8), ("D", 277, 10, 14.4), ("F", 410, 16, 24.8), ("D", 169, 35, 20.1),
                                        ("G", 491, 19.7, 23.8), ("F", 378, 15, 32.7), ("C", 147, 5, 38.7), ("F", 409, 15, 70.7), ("B", 82, 4, 47.5)):
            self.assertEqual(DR.classe(cep, eges, s), etiquette)

    def test_sans_information_rien_ne_change(self):
        for energie, base in (("autre", 2.3), (None, 2.3), ("elec", None), ("elec", 1.7)):
            r = self.r("F", energie, base, cep=400, eges=13)
            self.assertEqual((r["applicable"], r["classe"]), (False, "F"))

    def test_valeurs_du_dpe(self):
        for classe, base, cep, eges, surface, cep2, attendu in (("F", 1.9, 400, 13, 50, 357.9, "F"), ("E", 1.9, 270, 9, 50, 241.6, "D"),
                                                               ("F", 2.3, 400, 13, 50, 295.7, "E"), ("F", 1.9, 400, 13, 20, 357.9, "E"),
                                                               ("F", 1.9, 360, 75, 50, 322.1, "F")):
            r = self.r(classe, base=base, cep=cep, eges=eges, surface=surface)
            self.assertEqual((r["methode"], r["cep_recalcule"], r["classe"]), ("valeurs", cep2, attendu))

    def test_plage_retient_le_plus_defavorable(self):
        for classe, base, retenue, mini in (("F", 1.9, "F", "E"), ("F", 2.3, "E", "D"), ("G", 2.3, "G", "E")):
            r = self.r(classe, base=base)
            self.assertEqual((r["methode"], r["classe"], r["classe_min"]), ("plage", retenue, mini))
        r = self.r("F", base=2.3, cep=200, eges=5)       # valeurs incohérentes avec l'étiquette
        self.assertEqual((r["methode"], len(r["alertes"])), ("plage", 1))

    def test_part_electrique(self):
        r = self.r("F", "elec_mixte", cep=360, eges=20)
        self.assertEqual((r["classe"], r["classe_min"]), ("F", "E"))
        for part, cep2, attendu in ((0.6, 337.3, "F"), (0.9, 325.9, "E")):
            r = self.r("F", "elec_mixte", cep=360, eges=20, part_elec=part)
            self.assertEqual((r["cep_recalcule"], r["classe"]), (cep2, attendu))

    def test_calendrier_de_l_application(self):
        jour = "2026-12-30"
        e = DR.etat({"dpe": "F", "dpe_energie": "elec", "dpe_base": 2.3, "dpe_cep": 400, "dpe_eges": 13, "surface": 28}, {}, 20, jour)
        self.assertEqual((e["libelle"], e["risque"], e["echeance"]), ("E (recalculé, DPE F)", "interdit_during", 2034))
        e = DR.etat({"dpe": "G", "dpe_energie": "elec_mixte", "dpe_base": 1.9, "dpe_cep": 493, "dpe_eges": 35, "dpe_part_elec": 0.84, "surface": 28}, {}, 20, jour)
        self.assertEqual((e["libelle"], e["risque"], e["echeance"]), ("G", "interdit_now", 2025))
        e = DR.etat({"dpe": "F"}, {}, 20, jour)
        self.assertEqual((e["libelle"], e["risque"], e["echeance"]), ("F", "interdit_during", 2028))
        self.assertIsNone(DR.etat({}, {}, 20, jour)["classe"])

    def test_valeurs_ademe_seulement_pour_sa_propre_classe(self):
        pub = {"dpe": {"etat": "ok", "valeur": "F", "detail": {"reclassement": {"dpe_energie": "elec", "dpe_base": 2.3, "dpe_cep": 400, "dpe_eges": 13}}}}
        self.assertEqual(DR.etat({"surface": 50}, pub, 20, "2026-12-30")["classe_calendrier"], "E")
        self.assertEqual(DR.etat({"surface": 50, "dpe": "F"}, pub, 20, "2026-12-30")["classe_calendrier"], "F")

    def test_details_ademe(self):
        d = DR.details_ademe({"conso_5_usages_ef": 10000, "conso_5_usages_ep": 19000, "type_energie_n1": "Électricité",
                              "conso_5_usages_ef_energie_n1": 10000, "type_energie_principale_chauffage": "Électricité",
                              "conso_5_usages_par_m2_ep": 380, "emission_ges_5_usages_par_m2": 12})
        self.assertEqual((d["dpe_energie"], d["dpe_base"], d["dpe_cep"], d["dpe_eges"], d["dpe_part_elec"]), ("elec", 1.9, 380, 12, 1))


if __name__ == "__main__":
    unittest.main()
