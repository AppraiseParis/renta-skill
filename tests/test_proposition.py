"""Proposition lue dans un PDF : recalculs, alertes, citations, rapport. Tous les dossiers sont fictifs."""
import copy
import json
import os
import subprocess
import sys
import tempfile
import unittest

SKILL = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "renta")
sys.path.insert(0, os.path.join(SKILL, "scripts"))
import proposition as P  # noqa: E402


def exemple(nom):
    with open(os.path.join(SKILL, "exemples", f"proposition-{nom}.json"), encoding="utf-8") as f:
        return json.load(f)


def etude(d, pieces=None):
    E = P.Etude(copy.deepcopy(d), pieces).analyser()
    return E, {k["cle"]: k for k in E.kpi}, " | ".join(p["titre"] for p in E.points)


class Montage(unittest.TestCase):
    def test_tri(self):
        self.assertAlmostEqual(P.tri([-100, 10, 110]), 0.10, 5)
        f = [-100, 8, -1, 8, 108]                                           # une année négative ne rend pas le taux ambigu
        self.assertAlmostEqual(sum(x / (1 + P.tri(f)) ** i for i, x in enumerate(f)), 0, 6)
        self.assertIsNone(P.tri([-100, 0, 0]))
        self.assertIsNone(P.tri([-100, 230, -132]))                         # deux taux conviennent

    def test_partage_refait_a_la_main(self):
        E, k, _ = etude(exemple("montage"))
        a = E.R["ans"]
        self.assertAlmostEqual(a[0]["cash"], 66000 - 53839)
        self.assertAlmostEqual(a[0]["arriere"], 25000 - 12161)
        self.assertAlmostEqual(a[1]["priorite"], 30161)                     # tout le flux de l'année 2 rattrape le manque
        self.assertAlmostEqual(a[2]["arriere"], 75000 - 12161 - 30161 - 32261)
        self.assertAlmostEqual(a[3]["priorite"], 25000 + 417)
        self.assertAlmostEqual(a[3]["surplus"], (88250 - 53839 - 25417) * 0.7)
        net = 90450 / 0.056 * 0.98 - 690000
        self.assertAlmostEqual(E.R["net"], net)
        self.assertAlmostEqual(E.R["vente_investisseurs"], 500000 + (net - 500000) * 0.7)
        total = sum(x["cash"] for x in a) + net
        self.assertAlmostEqual(E.R["total"] + E.R["promoteur"], total)      # rien ne se perd entre les deux parties
        self.assertEqual(k["levee"]["statut"], "juste")
        self.assertEqual(k["prix_vente"]["statut"], "juste")

    def test_alertes(self):
        _, k, t = etude(exemple("montage"))
        for attendu in ("moyenne simple", "ne sont pas couverts chaque année", "se termine avant la vente", "hausse de revenu de l'année 2",
                        "dépassent le marché", "revenu futur", "ne met pas d'argent", "taux de sortie n'est pas embelli"):
            self.assertIn(attendu, t)
        self.assertEqual(k["rendement_moyen"]["statut"], "juste, mais ce n'est pas un TRI")
        self.assertLess(k["tri"]["recalcul"], k["rendement_moyen"]["recalcul"])

    def test_chiffre_faux_signale(self):
        d = exemple("montage")
        d["annonces"]["rendement_total"] = 1.1
        E, k, t = etude(d)
        self.assertEqual(k["rendement_total"]["statut"], "écart")
        self.assertIn("Rendement total : le recalcul ne donne pas", t)
        self.assertNotIn("tombent juste", E.bilan())

    def test_tri_annonce_ne_declenche_pas_la_moyenne(self):
        d = exemple("montage")
        d["annonces"]["tri"] = 0.13
        self.assertNotIn("moyenne simple", etude(d)[2])

    def test_scenarios(self):
        E, _, _ = etude(exemple("montage"))
        s = {x["nom"]: x for x in E.scen}
        self.assertEqual(s["Revente au prix d'achat"]["prix_vente"], 1200000)
        self.assertLess(s["Les deux aléas ensemble"]["tri"], s["Pas de saut en année 2"]["tri"])
        self.assertLess(s["Pas de saut en année 2"]["tri"], s["Dossier pris au mot"]["tri"])

    def test_pret_jour_reel(self):
        """Capital restant dû en base Actual/360 : plus élevé qu'en mois égaux."""
        d = exemple("montage")
        a = etude(d)[1]["capital_du_achat"]["recalcul"]
        d["pret"]["base"] = "actual/360"
        self.assertGreater(etude(d)[1]["capital_du_achat"]["recalcul"], a + 500)


class MursEtProgramme(unittest.TestCase):
    def test_murs(self):
        E, k, t = etude(exemple("murs"))
        self.assertAlmostEqual(k["rendement_net"]["recalcul"], 58000 / (780000 * 1.075))
        self.assertIn("dépasse la seule offre écrite", t)
        self.assertIn("n'est assuré que 1,5 an", t)
        self.assertIn("1 ligne fausse", t)                                  # 785 000 au lieu de 770 764 à 7 %
        self.assertTrue(all(x["tri"] is not None for x in E.scen))
        self.assertLess(E.scen[2]["tri"], E.scen[1]["tri"])

    def test_programme_sans_rendement(self):
        E, k, t = etude(exemple("programme"))
        self.assertEqual(k["programme_total"]["recalcul"], 8 * 420000 + 2 * 1560000)
        self.assertIn("Aucun rendement ne peut être calculé", t)
        self.assertNotIn("TRI", E.bilan())
        self.assertNotIn("tri", k)


class Lecture(unittest.TestCase):
    PIECE = [{"doc": "d.pdf", "texte": "[[page 1]]\nPrix d'acquisition : 1 200 000 €\n[[page 2]]\nPrix d'acquisition : 1 200 000 €\n[[page 3]]\ntaux fixe de 4 %"}]

    def test_citations(self):
        d = exemple("montage")
        d["pret"]["taux"]["page"] = 9
        E = etude(d, self.PIECE)[0]
        self.assertEqual(E.P["acquisition"]["prix"]["page"], 2)              # présente en pages 1 et 2 : celle de l'assistant reste
        self.assertEqual(E.P["pret"]["taux"]["page"], 3)                     # mauvaise page corrigée
        self.assertEqual(E.P["partage"]["priorite"]["statut"], "non vérifiée")
        self.assertIn("citation non retrouvée", json.dumps(E.rapport(), ensure_ascii=False))

    def test_refus(self):
        base = exemple("montage")
        for chemin, valeur, motif in ((("vente", "taux"), 5.6, "décimal"), (("annonces", "magie"), 1, "inconnu"), (("bidule",), {}, "bloc inconnu"),
                                      (("constats",), [{"cote": "solide", "titre": "a", "texte": "b"}], "sans page"),
                                      (("acquisition", "prix"), "1 200 000", "nombre")):
            d = copy.deepcopy(base)
            o = d
            for c in chemin[:-1]:
                o = o[c]
            o[chemin[-1]] = valeur
            with self.assertRaisesRegex(P.Refus, motif):
                etude(d)

    def test_annonce_jamais_perdue(self):
        d = exemple("programme")
        d["annonces"] = {"rendement_brut": 0.09}
        self.assertEqual(etude(d)[1]["rendement_brut"]["statut"], "non vérifiable")


class Rapport(unittest.TestCase):
    def test_bout_en_bout(self):
        """Commande, mise en page de l'application et Excel, pour les trois exemples."""
        from immo_commun import rapport as R, rapport_app
        for nom in ("montage", "murs", "programme"):
            tmp = tempfile.mkdtemp()
            r = subprocess.run([sys.executable, os.path.join(SKILL, "scripts", "proposition.py"), os.path.join(SKILL, "exemples", f"proposition-{nom}.json"), "--sortie", tmp],
                               capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stderr)
            with open(os.path.join(tmp, "rapport.json"), encoding="utf-8") as f:
                rap = json.load(f)
            html = rapport_app.document(rap["app"], {})
            self.assertIn("Analyse critique d&#39;une proposition", html)
            self.assertIn("Fiche de synthèse critique", html)
            self.assertNotIn("None", html.split("</style>")[1])
            if nom == "programme":
                self.assertNotIn("€", json.dumps(rap, ensure_ascii=False))
            x = os.path.join(tmp, "e.xlsx")
            R.xlsx(rap, {}, {}, x)
            import openpyxl
            self.assertIn("Détail des indicateurs", openpyxl.load_workbook(x).sheetnames)


if __name__ == "__main__":
    unittest.main()
