"""Dossier d'investisseur : types de biens de rapport, hors de France, comparaison, scénarios."""
import copy
import json
import os
import subprocess
import sys
import tempfile
import unittest

ICI = os.path.dirname(os.path.abspath(__file__))
RACINE = os.path.dirname(ICI)
SKILL = os.path.join(RACINE, "renta")
sys.path.insert(0, os.path.join(SKILL, "scripts"))
import yaml  # noqa: E402
import dossier as D  # noqa: E402
import renta  # noqa: E402

with open(os.path.join(SKILL, "bareme", "fiscalite.yaml"), encoding="utf-8") as f:
    F = yaml.safe_load(f)


def exemple(nom):
    with open(os.path.join(SKILL, "exemples", f"dossier-investisseur-{nom}.json"), encoding="utf-8") as f:
        return json.load(f)


def lancer(projet):
    tmp = tempfile.mkdtemp()
    ch = os.path.join(tmp, "projet.json")
    with open(ch, "w", encoding="utf-8") as f:
        json.dump(projet, f)
    r = subprocess.run([sys.executable, os.path.join(SKILL, "scripts", "renta.py"), ch, "--sortie", os.path.join(tmp, "s")],
                       capture_output=True, text=True)
    if r.returncode:
        return r, None, None
    lus = []
    for n in ("resultat.json", "rapport.json"):
        with open(os.path.join(tmp, "s", n), encoding="utf-8") as f:
            lus.append(json.load(f))
    return r, lus[0], lus[1]


def scenario(res, nom):
    return next(x for x in res["scenarios"] if x["nom"] == nom)


def ligne(comparaison, cle):
    return next(x for x in comparaison if x["cle"] == cle)


def sections(rap):
    return {x["cle"]: x for x in rap["app"]["sections"]}


class TestExemples(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.r = {}
        for n in ("immeuble", "commerce", "etranger"):
            r, res, rap = lancer(exemple(n))
            assert r.returncode == 0, r.stderr
            cls.r[n] = (res, rap)

    def dossier(self, n):
        return self.r[n][0]

    def test_moteur_identique_a_expertisia(self):
        r = subprocess.run([sys.executable, os.path.join(RACINE, "outils", "synchro_moteur.py")], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)

    def test_murs_de_commerce(self):
        """Terme et réversion refaits à la main : valeur locative au taux, surloyer actualisé sur quatre ans."""
        val = self.dossier("commerce")["valeur_revenu"]["valeur"]
        vl, taux = 260 * (45 + 25 * 0.9 + 25 * 0.25), 0.0675
        sur = sum((22200 - vl) * 1.02 ** k / (1 + taux) ** k for k in range(1, 5))
        self.assertAlmostEqual(val, vl / taux + sur, delta=1)

    def test_sans_taux_pas_de_valeur(self):
        v = self.dossier("immeuble")["valeur_revenu"]
        self.assertNotIn("valeur", v)
        self.assertIn("taux_implicite", v)

    def test_lots_vacants_hors_du_loyer(self):
        s = self.dossier("immeuble")
        self.assertEqual(scenario(s, "Calcul principal")["loyer_annuel"], 2865 * 12)
        self.assertEqual(scenario(s, "Lots vacants reloués")["loyer_annuel"], (2865 + 460) * 12)

    def test_dossier_plus_favorable_signale(self):
        for n in ("immeuble", "etranger"):
            c = self.dossier(n)["comparaison"]
            for cle in ("rendement_net", "cash_flow_mensuel", "tri"):
                self.assertIn("plus favorable", ligne(c, cle)["lecture"], (n, cle))
            self.assertIn("invérifiable", ligne(c, "valeur_marche")["lecture"])

    def test_les_aleas_degradent_le_resultat(self):
        for n in self.r:
            s = self.dossier(n)
            base = scenario(s, "Calcul principal")["gain_net"]
            for nom in ("Départ du locataire", "Crédit plus cher", "Tous ces aléas à la fois"):
                self.assertLess(scenario(s, nom)["gain_net"], base, (n, nom))
            self.assertEqual(min(x["gain_net"] for x in s["scenarios"]), scenario(s, "Tous ces aléas à la fois")["gain_net"])

    def test_hors_de_france(self):
        res, rap = self.r["etranger"]
        txt = json.dumps(rap["app"], ensure_ascii=False)
        self.assertIn("Aucune vente comparable", " ".join(res["reserve"]))
        self.assertNotIn(" €", txt)
        for mot in ("DVF", "DHUP", "notaire"):
            self.assertNotIn(mot, txt)

    def test_pas_de_note_hors_logement(self):
        for n in self.r:
            self.assertIsNone(sections(self.r[n][1])["synthese"]["score"])

    def test_pages_du_dossier_citees(self):
        self.assertIn("p. 3", json.dumps(self.dossier("immeuble")["origines"], ensure_ascii=False))


class TestRegles(unittest.TestCase):
    def refus(self, p, mot):
        with self.assertRaises(D.Refus) as e:
            D.preparer(p, F)
        self.assertIn(mot, str(e.exception))

    def test_adresse_demandee_jamais_deduite(self):
        p = exemple("immeuble")
        del p["bien"]["adresse"]
        self.refus(p, "adresse")

    def test_loyer_jamais_invente(self):
        p = exemple("commerce")
        del p["location"]["loyer_mensuel_hc"]
        self.refus(p, "loyer manquant")

    def test_regimes_incompatibles(self):
        p = exemple("commerce")
        p["fiscalite"]["regime"] = "lmnp_reel"
        self.refus(p, "LMNP")
        p = exemple("etranger")
        p["fiscalite"] = {"regime": "foncier_reel"}
        self.refus(p, "hors de France")

    def test_pourcentage_en_decimal(self):
        p = exemple("commerce")
        p["dossier_vendeur"]["chiffres"]["rendement_brut"] = 7.16
        r, _, _ = lancer(p)
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("décimal", r.stderr)

    def test_pieds_carres(self):
        p = exemple("etranger")
        D.preparer(p, F)
        self.assertAlmostEqual(p["bien"]["surface"], 134.7, delta=0.05)

    def test_depart_de_locataire(self):
        """Douze mois vides en année 3 : aucun loyer cette année-là, le nouveau loyer ensuite."""
        p = exemple("commerce")
        D.preparer(p, F)
        a = renta.calculer(copy.deepcopy(p), F)[1]
        p["location"]["evenements"] = [{"annee": 3, "vacance_mois": 12, "nouveau_loyer_mensuel": 1000}]
        b = renta.calculer(p, F)[1]
        self.assertEqual([x["cash_flow"] for x in a[:2]], [x["cash_flow"] for x in b[:2]])
        self.assertLess(b[2]["cash_flow"], a[2]["cash_flow"] - 15000)
        self.assertLess(b[3]["cash_flow"], a[3]["cash_flow"])

    def test_prix_au_m2_et_ecart_sur_la_meme_base(self):
        """495 000 € pour 320 m² : 1 547 €/m², soit +23,8 % sur 1 250 €/m². Le coût total au m² a son propre libellé."""
        import app_renta
        p = exemple("immeuble")
        prep = D.preparer(p, F)
        app = app_renta.construire(p, F, renta.calculer, {}, {"mediane": 1250, "n": 10}, prep=prep)
        txt = json.dumps(app, ensure_ascii=False).replace("\u202f", " ").replace("\u00a0", " ")
        self.assertIn("1 547 € (+23,8 % par rapport à la médiane DVF", txt)
        self.assertIn('["Coût total / m²", "1 842 €"]', txt)
        self.assertNotIn("Prix / m²", txt)

    def test_logement_ordinaire_sans_section_ajoutee(self):
        with open(os.path.join(SKILL, "exemples", "projet-exemple.json"), encoding="utf-8") as f:
            _, res, rap = lancer(json.load(f))
        self.assertNotIn("scenarios", res)
        self.assertFalse({"reserve", "comparaison", "scenariosDossier", "pieces"} & set(sections(rap)))
        self.assertIsNotNone(sections(rap)["synthese"]["score"])


if __name__ == "__main__":
    unittest.main()
