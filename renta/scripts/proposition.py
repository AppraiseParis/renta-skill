"""Proposition d'investissement lue dans un PDF : recalcul, critique et détail des indicateurs.

    python scripts/proposition.py proposition.json --pieces dossier.pdf --sortie sortie/

L'assistant lit le PDF et écrit proposition.json (champs : references/fiche-proposition.md). Le script refait les
calculs bloc par bloc, compare aux chiffres annoncés, vérifie que chaque citation se trouve dans le PDF et prépare
rapport.json (PDF et Excel par immo_commun.rapport).

Quatre situations, cumulables : montage avec partage des gains (acquisition, pret, exploitation, vente, partage),
murs loués (revenu, bail), programme neuf (programme), et tout chiffre annoncé (annonces).

Règles : aucun loyer, taux ou prix n'est proposé. Une hypothèse d'étude est nommée comme telle. Aucun scénario n'est
présenté comme probable. Un chiffre qu'on ne sait pas refaire est dit « non vérifiable ».
"""
import argparse
import datetime as dt
import json
import os
import re
import sys

ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ICI)
from dossier import DEVISES, PIED2, Refus, en_devise, generique  # noqa: E402
from immo_commun.extraction import _norm, charger_pieces, verifier_citations  # noqa: E402
from immo_commun.rapport import euros, nombre, pct  # noqa: E402
from immo_commun.app_format import date_longue  # noqa: E402

BLOCS = {"nom", "etude", "bien", "acquisition", "pret", "exploitation", "loyers", "vente", "partage", "valeurs", "revenu", "bail",
         "programme", "annonces", "autres_chiffres", "constats", "manques", "questions", "lecture"}
COTES = ("solide", "fragile", "contradiction")
ANNONCES = {  # clé → (libellé, format, tolérance relative, ou absolue pour les pourcentages)
    "prix_m2": ("Prix au m²", "eur"), "prix_lot": ("Prix par logement", "eur"), "levee": ("Montant à lever", "eur"),
    "loyer_m2": ("Loyer annuel au m²", "eur"), "rendement_brut": ("Rendement brut", "pct"), "rendement_net": ("Rendement net, frais compris", "pct"),
    "cout_total": ("Coût d'acquisition, frais compris", "eur"), "taux_entree": ("Revenu net ÷ prix (cap rate), année 1", "pct"),
    "taux_entree_2": ("Revenu net ÷ prix (cap rate), année 2", "pct"), "mensualite": ("Mensualité du prêt", "eur"),
    "service_dette": ("Service annuel de la dette", "eur"), "capital_du_achat": ("Capital restant dû à l'achat", "eur"),
    "capital_du_fin": ("Capital restant dû à l'échéance", "eur"), "couverture_1": ("Couverture de la dette (DSCR), année 1", "x"),
    "couverture_2": ("Couverture de la dette (DSCR), année 2", "x"), "prix_vente": ("Prix de vente projeté", "eur"),
    "produit_vente": ("Produit net de la vente, prêt remboursé", "eur"), "total_investisseurs": ("Total reçu par les investisseurs", "eur"),
    "profit_investisseurs": ("Gain des investisseurs", "eur"), "rendement_total": ("Rendement total", "pct"),
    "rendement_moyen": ("Rendement annuel affiché", "pct"), "multiple": ("Multiple du capital", "x"), "tri": ("TRI (IRR)", "pct"),
}


NOMS = {"bien.surface": "Surface", "bien.lots": "Nombre de logements", "acquisition.prix": "Prix", "pret.capital_initial": "Capital emprunté au départ",
        "pret.taux": "Taux du prêt", "pret.mensualite": "Mensualité du prêt", "pret.echeance": "Échéance du prêt", "pret.capital_echeance": "Capital dû à l'échéance",
        "loyers.base_mensuel": "Loyers de base en place, par mois", "loyers.total_mensuel": "Recettes actuelles, par mois",
        "loyers.base_marche_mensuel": "Loyers de marché cités, par mois", "loyers.base_projete_mensuel": "Loyers de base projetés, par mois",
        "loyers.total_projete_mensuel": "Recettes projetées, par mois", "vente.taux": "Taux de sortie (cap rate)", "vente.frais_pct": "Frais de vente",
        "vente.capital_restant": "Prêt remboursé à la vente", "vente.date": "Date de vente", "partage.capital": "Capital des investisseurs",
        "partage.priorite": "Rendement prioritaire", "partage.part_investisseurs": "Part des investisseurs au-delà", "partage.mise_promoteur": "Apport du promoteur",
        "revenu.loyer_annuel": "Loyer annuel", "revenu.revenu_net": "Revenu net retenu", "revenu.charges_annuelles": "Charges annuelles", "revenu.prix": "Prix ou valeur centrale",
        "revenu.offre": "Offre reçue", "revenu.frais_pct": "Frais d'acquisition", "revenu.frais_fixes": "Honoraires fixes", "bail.debut": "Début du bail",
        "bail.fin": "Fin du bail", "bail.premiere_sortie": "Première sortie possible"}


def insecables(o):
    """Espaces insécables avant la ponctuation double et dans « p. 12 » : rien ne reste seul en début de ligne."""
    if isinstance(o, str):
        return re.sub(r" (?=[?!:;»%])|(?<=«) |(?<=\bp\.) (?=\d)", "\u00a0", o)
    if isinstance(o, dict):
        return {k: insecables(v) for k, v in o.items()}
    return [insecables(v) for v in o] if isinstance(o, list) else o


def nettoyer(o):
    """Retire les nulls : un champ absent et un champ vide se traitent pareil."""
    if isinstance(o, dict):
        return {k: nettoyer(v) for k, v in o.items() if v is not None}
    return [nettoyer(v) for v in o] if isinstance(o, list) else o


def tri(flux):
    """Taux de rendement interne annuel ; None quand il n'existe pas ou quand plusieurs taux conviennent."""
    def van(t):
        return sum(f / (1 + t) ** i for i, f in enumerate(flux))
    grille = [-0.95 + k * 0.01 for k in range(396)]
    bornes = [(a, b) for a, b in zip(grille, grille[1:]) if van(a) * van(b) <= 0]
    if len(bornes) != 1:
        return None
    lo, hi = bornes[0]
    for _ in range(80):
        m = (lo + hi) / 2
        lo, hi = (lo, m) if van(lo) * van(m) <= 0 else (m, hi)
    return (lo + hi) / 2


def _court(v, dec):
    """Nombre sans zéros inutiles : 5,00 devient 5 ; 5,40 devient 5,4."""
    t = nombre(abs(v), dec)
    return ("−" if v < 0 and t.strip("0,") else "") + (t.rstrip("0").rstrip(",") if "," in t else t)


def pluriel(n, un, plusieurs):
    return f"{n} {un if n < 2 else plusieurs}"


def fmt(v, f):
    if v is None:
        return "—"
    return {"eur": lambda: euros(v), "pct": lambda: _court(v * 100, 2 if abs(v) < 0.1 else 1) + " %", "x": lambda: _court(v, 2), "nb": lambda: _court(v, 1),
            "txt": lambda: str(v)}[f]()


def jour(x, champ):
    try:
        return dt.date.fromisoformat(str(x)[:10])
    except ValueError:
        raise Refus(f"date illisible dans {champ} : « {x} » (attendu AAAA-MM-JJ)")


class Etude:
    def __init__(self, P, pieces=None):
        P = nettoyer(P)
        inconnus = [k for k in P if k not in BLOCS and not k.startswith("_")]
        if inconnus:
            raise Refus(f"bloc inconnu : « {inconnus[0]} » (admis : {', '.join(sorted(BLOCS))})")
        if not P.get("nom"):
            raise Refus("nom de la proposition manquant (nom)")
        self.P, self.points, self.manques, self.kpi, self.tables, self.scen = P, [], [], [], [], []
        self.notes, self.origine, self.questions = [], [], list(P.get("questions") or [])
        self.date = jour(P.get("etude", {}).get("date") or dt.date.today(), "etude.date")
        self.annonces = P.get("annonces") or {}
        mauvais = [k for k in self.annonces if k not in ANNONCES]
        if mauvais:
            raise Refus(f"annonces.{mauvais[0]} : chiffre inconnu (admis : {', '.join(ANNONCES)} ; sinon autres_chiffres)")
        self._sources(pieces)
        self.d = DEVISES.get(str(P.get("bien", {}).get("devise") or "").upper(), P.get("bien", {}).get("devise")) or "€"

    # ── lecture : valeur et provenance ──────────────────────────────────────
    def _sources(self, pieces):
        """Toute feuille {"valeur"|"texte", "page", "citation"} est recherchée dans le PDF ; la page retrouvée fait foi."""
        feuilles = {}

        def visiter(o, chemin):
            if isinstance(o, dict):
                if o.get("page") is not None or o.get("citation"):
                    feuilles[chemin] = o
                for k, v in o.items():
                    visiter(v, f"{chemin}.{k}" if chemin else k)
            elif isinstance(o, list):
                for i, v in enumerate(o):
                    visiter(v, f"{chemin}[{i + 1}]")
        visiter(self.P, "")
        self.lu = bool(pieces)
        if pieces:
            seul = pieces[0]["doc"] if len(pieces) == 1 else None
            for x in feuilles.values():
                x.setdefault("doc", seul)
            dites = {k: v.get("page") for k, v in feuilles.items()}
            verifier_citations({"_sources": {k: v for k, v in feuilles.items() if v.get("citation")}}, pieces)
            for k, x in feuilles.items():      # citée sur plusieurs pages : on garde celle que l'assistant a indiquée
                if x.get("verifiee") and dites[k] and dites[k] != x["page"]:
                    t = next((q.get("texte") for q in pieces if q["doc"] == x["doc"]), "") or ""
                    page = t.split(f"[[page {dites[k]}]]")[-1].split("[[page ")[0] if f"[[page {dites[k]}]]" in t else ""
                    if _norm(x["citation"]) in _norm(page):
                        x["page"] = dites[k]
        self.feuilles = feuilles

    def v(self, chemin, defaut=None):
        o = self.P
        for k in chemin.split("."):
            if not isinstance(o, dict) or k not in o:
                return defaut
            o = o[k]
        return o.get("valeur", defaut) if isinstance(o, dict) else o

    def nb(self, chemin):
        x = self.v(chemin)
        if x is not None and (isinstance(x, bool) or not isinstance(x, (int, float))):
            raise Refus(f"{chemin} : un nombre est attendu, reçu « {x} »")
        return x

    def taux(self, chemin):
        x = self.nb(chemin)
        if x is not None and abs(x) >= 1:
            raise Refus(f"{chemin} : écrivez un pourcentage en décimal (0.0575 pour 5,75 %)")
        return x

    @staticmethod
    def ou(o):
        """« p. 12 », suivi d'un avertissement quand la citation n'a pas été retrouvée."""
        if not isinstance(o, dict) or not o.get("page"):
            return ""
        s = f"p. {o['page']}"
        return s + {"non vérifiée": " (citation non retrouvée)", "zone indiquée par la lecture visuelle": " (lu sur l'image)"}.get(o.get("statut"), "")

    # ── résultats ───────────────────────────────────────────────────────────
    def point(self, cote, titre, texte, page="", poids=2):
        self.points.append({"cote": cote, "titre": titre, "texte": texte, "page": page, "poids": poids})

    def manque(self, titre, pourquoi, poids=2):
        self.manques.append({"titre": titre, "texte": pourquoi, "poids": poids})

    def mesure(self, groupe, cle, recalcul, formule, lib=None, f=None, avis=None):
        """Une ligne du détail des indicateurs. Annoncé et refait : juste ou écart ; refait seul : non annoncé."""
        lib0, f0 = ANNONCES.get(cle, (lib, f))
        lib, f = lib or lib0, f or f0
        a = self.annonces.get(cle)
        val = a.get("valeur") if isinstance(a, dict) else a
        if val is not None and f == "pct" and abs(val) >= 5:
            raise Refus(f"annonces.{cle} : écrivez un pourcentage en décimal (0.171 pour 17,1 %)")
        if recalcul is None and val is None:
            return
        if recalcul is None:
            statut = "non vérifiable"
        elif val is None:
            statut = "calculé"
        else:
            tol = {"pct": 0.0006 if abs(val) < 0.1 else 0.0011, "x": 0.011}.get(f, abs(recalcul) * 0.005)
            statut = "juste" if abs(val - recalcul) <= tol else "écart"
            if statut == "écart":
                self.point("contradiction", f"{lib} : le recalcul ne donne pas le chiffre annoncé",
                           f"Le dossier annonce {fmt(val, f)}. Avec ses propres données, on obtient {fmt(recalcul, f)} ({formule}).", self.ou(a), 3)
        if avis and statut == "juste":
            statut = avis
        self.kpi.append({"groupe": groupe, "cle": cle, "lib": lib, "annonce": val, "recalcul": recalcul, "f": f, "formule": formule, "page": self.ou(a), "statut": statut})

    def table(self, titre, colonnes, lignes, note=None, brut=None, largeurs=None):
        t = {"type": "tableau", "titre": titre, "colonnes": colonnes, "lignes": lignes}
        for k, x in (("note", note), ("brut", brut), ("largeurs", largeurs)):
            if x:
                t[k] = x
        self.tables.append(t)

    # ── acquisition et prêt ─────────────────────────────────────────────────
    def acquisition(self):
        prix = self.prix = self.nb("acquisition.prix") or self.nb("revenu.prix")
        surface = self.nb("bien.surface")
        if surface and str(self.v("bien.surface_unite") or "m2").lower() in ("sqft", "pi2", "pieds2"):
            surface = surface * PIED2
        self.surface, lots = surface, self.nb("bien.lots")
        if prix and surface:
            centrale = self.nb("revenu.offre") and not self.nb("acquisition.prix")
            self.mesure("Prix", "prix_m2", prix / surface, "valeur centrale ÷ surface" if centrale else "prix ÷ surface", "Valeur centrale au m²" if centrale else None)
        if prix and lots:
            self.mesure("Prix", "prix_lot", prix / lots, "prix ÷ nombre de logements")
        emplois = self.P.get("acquisition", {}).get("emplois") or []
        if not emplois:
            return
        lignes, total, promoteur = [], 0, 0
        for e in emplois:
            m = e.get("montant")
            if not isinstance(m, (int, float)):
                raise Refus(f"acquisition.emplois : montant manquant pour « {e.get('libelle')} »")
            total += m
            promoteur += m if e.get("promoteur") else 0
            lignes.append([e.get("libelle", "—"), euros(m), fmt(m / prix, "pct") if prix else "—", self.ou(e) or "—"])
        self.frais_promoteur = promoteur
        self.levee = total
        self.table("Composition du montant à lever", ["Poste", "Montant", "Part du prix", "Page"],
                   lignes + [["Total refait", euros(total), fmt(total / prix, "pct") if prix else "—", ""]],
                   "Les ressources (prêt repris) sont en négatif.", brut=[[e["libelle"], e["montant"]] for e in emplois] + [["Total refait", total]])
        self.mesure("Prix", "levee", total, "prix + réserve + frais − prêt")

    def pret(self):
        p = self.P.get("pret")
        if not p:
            return
        t, c0, n = self.taux("pret.taux"), self.nb("pret.capital_initial"), self.nb("pret.amortissement_mois")
        men = self.nb("pret.mensualite")
        calc = None
        if t and c0 and n:
            q = t / 12
            calc = c0 * q / (1 - (1 + q) ** -n)
            self.mesure("Prêt", "mensualite", calc, f"{euros(c0)} à {fmt(t, 'pct')} sur {nombre(n / 12)} ans")
        men = men or calc
        self.dette_an = self.nb("pret.service_annuel") or (men * 12 if men else None)
        if men:
            self.mesure("Prêt", "service_dette", men * 12, "mensualité × 12")
        ech = self.v("pret.echeance")
        if t and c0 and men and self.v("pret.debut"):
            debut = jour(self.v("pret.debut"), "pret.debut")
            exact = str(self.v("pret.base") or "").lower() in ("actual/360", "act/360")

            def du(fin):
                c, x = c0, debut
                while x < fin:
                    y = dt.date(x.year + x.month // 12, x.month % 12 + 1, x.day if x.day < 29 else 28)
                    c -= men - c * t * ((y - x).days / 360 if exact else 1 / 12)
                    x = y
                return c
            base = "intérêts au jour réel sur 360" if exact else "amortissement mensuel"
            if self.v("acquisition.date"):
                self.mesure("Prêt", "capital_du_achat", du(jour(self.v("acquisition.date"), "acquisition.date")), base)
            if ech:
                self.mesure("Prêt", "capital_du_fin", du(jour(ech, "pret.echeance")), base)
        if ech and self.v("vente.date"):
            e, s = jour(ech, "pret.echeance"), jour(self.v("vente.date"), "vente.date")
            mois = (s.year - e.year) * 12 + s.month - e.month
            if mois > 0:
                self.point("fragile", "Le prêt se termine avant la vente prévue",
                           f"Échéance le {e.strftime('%d/%m/%Y')}, vente prévue {'fin ' + str(s.year) if s.month == 12 else 'le ' + s.strftime('%d/%m/%Y')}, soit {mois} mois "
                           "plus tard. Il faudra rembourser, prolonger ou refinancer entre-temps, au taux du moment. Le dossier compte pourtant "
                           "une année pleine à l'ancienne mensualité.", self.ou(p.get("echeance")), 3)
        if self.v("pret.taux_fixe"):
            self.point("solide", "Le taux du prêt est fixe", f"{fmt(t, 'pct')}" + (f" jusqu'au {jour(ech, 'pret.echeance').strftime('%d/%m/%Y')}" if ech else "")
                       + " : la charge de la dette est connue d'avance.", self.ou(p.get("taux")), 2)

    # ── montage : exploitation, vente, partage ──────────────────────────────
    def montage(self):
        ex = self.P.get("exploitation") or []
        if not ex:
            return
        noi = []
        for a in ex:
            r = a.get("revenu_net")
            if isinstance(r, dict):
                r = r.get("valeur")
            if not isinstance(r, (int, float)):
                raise Refus(f"exploitation : revenu_net manquant pour l'année {a.get('annee', '?')}")
            noi.append(r)
        self.noi, self.annees = noi, [a.get("annee", i) for i, a in enumerate(ex, 1)]
        dette = getattr(self, "dette_an", None) or 0
        prix, n = self.prix, len(noi)
        if prix:
            self.mesure("Revenu", "taux_entree", noi[0] / prix, "revenu net de l'année 1 ÷ prix")
            if n > 1:
                self.mesure("Revenu", "taux_entree_2", noi[1] / prix, "revenu net de l'année 2 ÷ prix")
        if dette:
            self.mesure("Revenu", "couverture_1", noi[0] / dette, "revenu net ÷ service de la dette")
            if n > 1:
                self.mesure("Revenu", "couverture_2", noi[1] / dette, "revenu net ÷ service de la dette")
            marge = 1 - dette / noi[0]
            self.mesure("Revenu", "marge_dette", marge, "1 − dette ÷ revenu net de l'année 1", "Baisse de revenu supportable avant de ne plus payer le prêt", "pct")
            if noi[0] / dette < 1.2:
                self.point("fragile", "Peu de marge au-dessus du prêt la première année",
                           f"Le revenu net couvre {nombre(noi[0] / dette, 2)} fois la dette. Une baisse de {fmt(marge, 'pct')} du revenu net suffit à "
                           "ne plus la couvrir.", self.ou(ex[0].get("revenu_net") if isinstance(ex[0].get("revenu_net"), dict) else ex[0]), 2)
        ecarts = []
        for a, r in zip(ex, noi):
            f = a.get("flux")
            f = f.get("valeur") if isinstance(f, dict) else f
            if f is not None and abs(r - dette - f) > max(2, abs(f) * 0.005):
                ecarts.append(f"{a.get('annee')} : {euros(f)} annoncé, {euros(r - dette)} refait")
        if ecarts:
            self.point("contradiction", "Le flux annuel ne correspond pas au revenu moins la dette", " ; ".join(ecarts) + ".", "", 3)
        self._loyers()
        self._vente_partage(dette)

    def _loyers(self):
        L, noi = self.P.get("loyers") or {}, self.noi
        total, projete = self.nb("loyers.total_mensuel"), self.nb("loyers.total_projete_mensuel")
        base, base_p, marche = (self.nb(f"loyers.{k}") for k in ("base_mensuel", "base_projete_mensuel", "base_marche_mensuel"))
        saut = noi[1] / noi[0] - 1 if len(noi) > 1 else 0
        if len(noi) > 1:
            self.mesure("Revenu", "hausse_an2", saut, "revenu net année 2 ÷ année 1 − 1", "Hausse du revenu net en année 2", "pct")
        if saut > 0.1:
            t = f"Le revenu net passe de {euros(noi[0])} à {euros(noi[1])} en un an, soit {pct(saut, 0)}."
            if total and projete:
                t += f" Les recettes doivent monter de {pct(projete / total - 1, 1, False)}."
                if noi[1] - noi[0] > (projete - total) * 12:
                    t += (f" Le revenu net gagne {euros(noi[1] - noi[0])} alors que les recettes gagnent {euros((projete - total) * 12)} : "
                          "aucune charge n'augmente dans ce calcul.")
            self.point("fragile", "La rentabilité repose sur la hausse de revenu de l'année 2", t, self.ou(L.get("total_projete_mensuel")), 3)
        if base_p and marche:
            self.mesure("Revenu", "loyer_vs_marche", base_p / marche - 1, "loyers projetés ÷ loyer de marché du vendeur − 1",
                        "Loyers projetés face au marché indiqué dans le dossier", "pct")
            if base_p > marche * 1.01:
                self.point("fragile", "Les loyers prévus dépassent le marché cité par le dossier",
                           f"{euros(base_p)} par mois en année 2, contre {euros(marche)} de loyer de marché selon le dossier lui-même, soit "
                           f"{pct(base_p / marche - 1, 1)}.", self.ou(L.get("base_marche_mensuel")), 3)
        if base and marche and base < marche:
            self.point("solide", "Les loyers actuels sont sous le marché cité", f"{euros(base)} par mois en place pour {euros(marche)} de marché : "
                       f"une hausse de {pct(marche / base - 1, 1, False)} resterait dans la référence du dossier.", self.ou(L.get("base_mensuel")), 1)

    def _dette_restante(self):
        r = self.nb("vente.capital_restant")
        return r if r is not None else self.nb("pret.capital_echeance") or 0

    def distribuer(self, noi, dette, taux_sortie=None, prix_vente=None):
        """Flux des investisseurs selon le partage du dossier. Renvoie le détail annuel et la vente."""
        K = self.nb("partage.capital") or self.levee
        pref, part = self.taux("partage.priorite") or 0, self.taux("partage.part_investisseurs")
        part = 1 if part is None else part
        du, arriere, ans, promoteur = K * pref, 0, [], 0
        for r in noi:
            cash = r - dette
            paye = max(0, min(cash, du + arriere))
            arriere += du - paye
            reste = max(0, cash - paye)
            promoteur += reste * (1 - part)
            ans.append({"cash": cash, "priorite": paye, "arriere": arriere, "surplus": reste * part, "promoteur": reste * (1 - part),
                        "appel": min(0, cash)})
        brut = prix_vente if prix_vente is not None else noi[-1] / taux_sortie
        net = brut * (1 - (self.taux("vente.frais_pct") or 0)) - self._dette_restante()
        capital = max(0, min(net, K))
        solde = max(0, net - capital)
        rattrape = min(solde, arriere)
        profit = solde - rattrape
        inv = capital + rattrape + profit * part
        promoteur += profit * (1 - part)
        flux = [-K] + [a["priorite"] + a["surplus"] + a["appel"] for a in ans]
        flux[-1] += inv if net >= 0 else net
        recu = sum(flux[1:])
        return {"K": K, "ans": ans, "prix": brut, "net": net, "capital": capital, "profit": profit, "vente_investisseurs": inv, "promoteur": promoteur,
                "flux": flux, "total": recu, "gain": recu - K, "moyen": (recu / K - 1) / len(noi), "multiple": recu / K, "tri": tri(flux)}

    def _vente_partage(self, dette):
        sortie, n = self.taux("vente.taux"), len(self.noi)
        if not sortie:
            self.manque("Hypothèse de vente", "Sans prix ni taux de sortie, le gain total ne se calcule pas.", 3)
            return
        if not (self.nb("partage.capital") or getattr(self, "levee", None)):
            raise Refus("capital des investisseurs manquant (partage.capital ou acquisition.emplois)")
        R = self.R = self.distribuer(self.noi, dette, sortie)
        prix = self.prix
        self.mesure("Vente", "prix_vente", R["prix"], f"revenu net de la dernière année ÷ {fmt(sortie, 'pct')}")
        self.mesure("Vente", "produit_vente", R["net"], "prix − frais de vente − prêt restant dû")
        fv = self.taux("vente.frais_pct") or 0
        seuil = (R["K"] + self._dette_restante()) / (1 - fv)
        self.mesure("Vente", "seuil_capital", seuil, "(capital + prêt restant dû) ÷ (1 − frais de vente)", "Prix de vente qui rend juste le capital", "eur")
        gain_vente = R["vente_investisseurs"] - R["K"]
        G = "Investisseurs"
        self.mesure(G, "total_investisseurs", R["total"], "versements annuels + part de la vente")
        self.mesure(G, "profit_investisseurs", R["gain"], "total reçu − capital investi")
        self.mesure(G, "rendement_total", R["gain"] / R["K"], "gain ÷ capital investi")
        a_tri = "tri" in self.annonces
        self.mesure(G, "rendement_moyen", R["moyen"], f"gain ÷ capital ÷ {n} ans", avis=None if a_tri else "juste, mais ce n'est pas un TRI")
        self.mesure(G, "tri", R["tri"], "taux annuel qui égalise les versements et le capital")
        self.mesure(G, "multiple", R["multiple"], "total reçu ÷ capital investi")
        for i in (0, 1):
            if i < n:
                self.mesure(G, f"cash_{i + 1}", R["flux"][i + 1] / R["K"], f"versement de l'année {i + 1} ÷ capital", f"Rendement versé en année {i + 1} (cash-on-cash)", "pct")
        if R["gain"] > 0:
            self.mesure(G, "part_vente", gain_vente / R["gain"], "gain à la vente ÷ gain total", "Part du gain qui dépend de la vente", "pct")
        annonce = self.v("annonces.rendement_moyen")
        if annonce is not None and not a_tri and R["tri"] is not None:
            self.point("fragile", f"{fmt(annonce, 'pct')} par an est une moyenne simple",
                       f"C'est le gain total divisé par {n} ans. En taux de rendement interne, qui tient compte de la date de chaque versement, le même "
                       f"scénario donne {fmt(R['tri'], 'pct')} par an.", self.ou(self.annonces.get("rendement_moyen")), 3)
        if R["gain"] > 0 and gain_vente / R["gain"] > 0.5:
            self.point("fragile", f"{pct(gain_vente / R['gain'], 0, False)} du gain dépend du prix de vente",
                       f"Le bien doit se vendre {euros(R['prix'])}" + (f", soit {pct(R['prix'] / prix - 1, 0)} par rapport au prix d'achat" if prix else "")
                       + f". Sous {euros(seuil)}, le capital n'est plus rendu en entier par la vente.", self.ou(self.P["vente"].get("taux")), 2)
        if prix:
            entree = self.noi[0] / prix
            if sortie >= entree:
                self.point("solide", "Le taux de sortie n'est pas embelli",
                           f"La vente est calculée à {fmt(sortie, 'pct')}, au-dessus du taux d'achat ({fmt(entree, 'pct')} sur le revenu de l'année 1). "
                           "Le gain ne vient donc pas d'une baisse supposée des taux.", self.ou(self.P["vente"].get("taux")), 2)
            else:
                self.point("fragile", "Le taux de sortie est plus favorable que le taux d'achat",
                           f"Achat à {fmt(entree, 'pct')} sur le revenu de l'année 1, vente à {fmt(sortie, 'pct')} : cet écart crée du gain à lui seul.",
                           self.ou(self.P["vente"].get("taux")), 3)
        pref = self.taux("partage.priorite")
        if pref:
            du = R["K"] * pref
            courtes = [(y, a) for y, a in zip(self.annees, R["ans"]) if a["cash"] < du - 1]
            if courtes:
                y, a = courtes[0]
                fin = next((yy for yy, x in zip(self.annees, R["ans"]) if yy > y and x["arriere"] < 1), None)
                self.point("fragile", f"Les {fmt(pref, 'pct')} prioritaires ne sont pas couverts chaque année",
                           f"En {y}, l'immeuble dégage {euros(a['cash'])} pour {euros(du)} dus. Le manque "
                           + (f"n'est rattrapé qu'en {fin}" if fin else "n'est pas rattrapé avant la vente") + ".", self.ou(self.P["partage"].get("priorite")), 3)
        frais = getattr(self, "frais_promoteur", 0)
        prom = frais + R["promoteur"]
        if prom:
            mise = self.nb("partage.mise_promoteur")
            self.mesure("Promoteur", "part_promoteur", prom, "commissions + part des versements + part de la vente", "Rémunération totale du promoteur", "eur")
            self.mesure("Promoteur", "part_promoteur_pct", prom / (prom + R["gain"]) if R["gain"] > 0 else None, "rémunération ÷ (rémunération + gain des investisseurs)",
                        "Part du promoteur dans la richesse créée", "pct")
            if mise == 0:
                self.point("fragile", "Le promoteur ne met pas d'argent dans l'opération",
                           f"Les investisseurs apportent tout le capital. Le promoteur reçoit {euros(frais)} à l'achat, quel que soit le résultat, et "
                           f"{euros(prom)} au total dans son scénario.", self.ou(self.P["partage"].get("mise_promoteur")), 3)
            elif mise is None:
                self.manque("Apport du promoteur", "Le dossier ne dit pas ce que le promoteur investit de sa poche.", 2)
        self.table("Partage année par année, refait",
                   ["Année", "Revenu net", "Dette", "Flux", "Part prioritaire", "Reste dû", "Surplus investisseurs", "Promoteur"],
                   [[str(y), nombre(r), nombre(dette), nombre(a["cash"]), nombre(a["priorite"]), nombre(a["arriere"]), nombre(a["surplus"]), nombre(a["promoteur"])]
                    for y, r, a in zip(self.annees, self.noi, R["ans"])],
                   f"Montants en {self.d}. Part prioritaire : {fmt(pref or 0, 'pct')} du capital par an, manque reporté sans intérêts.",
                   brut=[[y, round(r), round(dette), round(a["cash"]), round(a["priorite"]), round(a["arriere"]), round(a["surplus"]), round(a["promoteur"])]
                         for y, r, a in zip(self.annees, self.noi, R["ans"])])
        self.table("Vente et partage final, refaits", ["Poste", "Montant"],
                   [["Prix de vente", euros(R["prix"])], ["Frais de vente", euros(-R["prix"] * fv)], ["Prêt restant dû", euros(-self._dette_restante())],
                    ["Produit net", euros(R["net"])], ["Capital rendu aux investisseurs", euros(R["capital"])],
                    ["Profit à partager", euros(R["profit"])], ["Total aux investisseurs à la vente", euros(R["vente_investisseurs"])]])
        self._scenarios_montage(dette, sortie)

    def _scenarios_montage(self, dette, sortie):
        noi, prix, n = self.noi, self.prix, len(self.noi)
        g = [b / a for a, b in zip(noi[1:], noi[2:])]        # la hausse que le dossier retient lui-même après l'année 2
        g = [min(x, 1.05) for x in g]

        def suite(depart, rang):
            s = noi[:rang] + [depart]
            for k in range(rang + 1, n):
                s.append(s[-1] * (g[k - 2] if k >= 2 and k - 2 < len(g) else 1))
            return s[:n]
        L = [("Dossier pris au mot", "Hypothèses du dossier, recalculées", noi, sortie, None)]
        total, base, marche = (self.nb(f"loyers.{k}") for k in ("total_mensuel", "base_mensuel", "base_marche_mensuel"))
        if n > 1 and noi[1] / noi[0] > 1.1:
            if base and marche and base < marche:
                r = noi[0] + (marche - base) * 12
                if r < noi[1]:
                    L.append(("Loyers au marché, sans plus", f"Année 2 à {euros(r)} de revenu net : loyers portés au niveau de marché du dossier, puis ses hausses", suite(r, 1), sortie, None))
            plat = suite(noi[0] * (g[0] if g else 1), 1)
            L.append(("Pas de saut en année 2", "Le revenu de l'année 1 suit seulement les hausses annuelles que le dossier retient ensuite", plat, sortie, None))
        else:
            plat = [noi[0]] * n
            L.append(("Revenu stable", "Le revenu net reste celui de l'année 1", plat, sortie, None))
        autres = [x.get("valeur") if isinstance(x, dict) else x for x in self.P["vente"].get("taux_autres") or []]
        haut = max([x for x in autres if x > sortie], default=None)
        t2, d2 = (haut, "le taux défavorable du dossier") if haut else (sortie + 0.0075, "0,75 point de plus, hypothèse d'étude")
        L.append((f"Vente à {fmt(t2, 'pct')}", f"Revenus du dossier, {d2}", noi, t2, None))
        if prix:
            L.append(("Revente au prix d'achat", "Revenus du dossier, bien vendu au prix payé", noi, None, prix))
        L.append(("Les deux aléas ensemble", f"Pas de hausse exceptionnelle de revenu et vente à {fmt(t2, 'pct')}", plat, t2, None))
        lignes, brut = [], []
        for nom, quoi, s, t, pv in L:
            r = self.distribuer(s, dette, t, pv)
            self.scen.append({"nom": nom, "quoi": quoi, "total": r["total"], "gain": r["gain"], "tri": r["tri"], "multiple": r["multiple"], "prix_vente": r["prix"]})
            t_ = fmt(r["tri"], "pct") if r["tri"] is not None else "—"
            lignes.append([nom, quoi, euros(r["prix"]), euros(r["total"]), euros(r["gain"]), t_])
            brut.append([nom, quoi, round(r["prix"]), round(r["total"]), round(r["gain"]), round(r["tri"], 4) if r["tri"] is not None else None])
        self.table_scen = {"type": "tableau", "colonnes": ["Scénario", "Ce qui change", "Prix de vente", "Total reçu", "Gain", "TRI"], "lignes": lignes, "brut": brut,
                           "largeurs": [.18, .33, .14, .13, .13, .09],
                           "note": f"Pour {euros(self.R['K'])} investis, avant impôt. Aucun de ces scénarios n'est présenté comme probable."}

    # ── murs loués : revenu capitalisé et bail ──────────────────────────────
    def murs(self):
        if not self.P.get("revenu"):
            return
        loyer = self.nb("revenu.loyer_annuel")
        if not loyer:
            raise Refus("loyer annuel manquant (revenu.loyer_annuel)")
        net = self.nb("revenu.revenu_net") or loyer - (self.nb("revenu.charges_annuelles") or 0)
        fp, ff = self.taux("revenu.frais_pct"), self.nb("revenu.frais_fixes") or 0
        avec = fp is not None or ff
        fp = fp or 0
        valeur, offre, S = self.nb("revenu.prix"), self.nb("revenu.offre"), self.surface
        ref = offre or valeur
        qui = "de l'offre" if offre else "demandé"

        def cout(p):
            return p * (1 + fp) + ff

        def prix(t):
            return (net / t - ff) / (1 + fp)
        if S:
            self.mesure("Revenu", "loyer_m2", loyer / S, "loyer annuel ÷ surface")
        self.mesure("Revenu", "charges_part", 1 - net / loyer, "1 − revenu net retenu ÷ loyer", "Part du loyer mise de côté pour les charges du propriétaire", "pct")
        if ref:
            self.mesure("Prix", "rendement_brut", loyer / ref, f"loyer ÷ prix {qui}")
            if avec:
                self.mesure("Prix", "cout_total", cout(ref), f"prix {qui} + frais")
                self.mesure("Prix", "rendement_net", net / cout(ref), f"revenu net ÷ prix {qui}, frais compris")
        if offre and valeur:
            if S:
                self.mesure("Prix", "offre_m2", offre / S, "offre ÷ surface", "Offre au m²", "eur")
            self.mesure("Prix", "rendement_valeur", net / cout(valeur), "revenu net ÷ valeur centrale, frais compris", "Rendement net à la valeur centrale du dossier", "pct")
            self.mesure("Prix", "ecart_offre", offre / valeur - 1, "offre ÷ valeur centrale − 1", "Offre face à la valeur centrale", "pct")
            if valeur > offre * 1.03:
                self.point("fragile", "La valeur affichée dépasse la seule offre écrite",
                           f"{euros(valeur)} de valeur centrale contre {euros(offre)} offerts, soit {euros(valeur - offre)} d'écart. À ce prix, l'acquéreur "
                           f"toucherait {fmt(net / cout(valeur), 'pct')} net au lieu de {fmt(net / cout(offre), 'pct')}.", self.ou(self.P["revenu"].get("prix")), 3)
        if 1 - net / loyer < 0.05:
            self.point("fragile", "Très peu de charges laissées au propriétaire",
                       f"Le calcul garde {pct(net / loyer, 1, False)} du loyer. Il laisse {euros(loyer - net)} par an pour les réparations, la gestion et la vacance.",
                       self.ou(self.P["revenu"].get("revenu_net")), 2)
        T = self.P["revenu"].get("table_taux") or []
        faux = 0
        if T:
            lignes = []
            for x in T:
                r = prix(x["taux"])
                ok = abs(r - x["valeur"]) <= max(1000, x["valeur"] * 0.001)
                faux += not ok
                lignes.append([fmt(x["taux"], "pct"), euros(x["valeur"]), euros(r), "juste" if ok else "écart"])
            self.table("Valeur selon le rendement recherché, refaite", ["Rendement net", "Valeur du dossier", "Valeur refaite", "Contrôle"], lignes,
                       f"({euros(net)} ÷ taux − {euros(ff)} de frais fixes) ÷ (1 + {fmt(fp, 'pct')}).")
            self.point("contradiction" if faux else "solide", f"Tableau de valeurs : {pluriel(faux, 'ligne fausse', 'lignes fausses')}" if faux else "Le tableau de valeurs est juste",
                       f"Avec la formule du dossier, {len(T) - faux} valeurs sur {len(T)} se retrouvent.", self.ou(T[0]), 3 if faux else 2)
            if len(T) > 1:
                pas = sorted(x["taux"] for x in T)
                m = pas[len(pas) // 2]
                self.point("fragile", "La valeur bouge vite avec le taux choisi", f"Un quart de point de rendement en plus autour de {fmt(m, 'pct')} retire "
                           f"{euros(prix(m) - prix(m + 0.0025))} de valeur.", self.ou(T[0]), 1)
        bail = self.P.get("bail") or {}
        reste = None
        if bail.get("fin"):
            fin = jour(self.v("bail.fin"), "bail.fin")
            self.mesure("Bail", "bail_fin", (fin - self.date).days / 365.25, "fin du bail − date de l'étude", "Années restantes jusqu'à la fin du bail", "nb")
            sortie = jour(self.v("bail.premiere_sortie"), "bail.premiere_sortie") if bail.get("premiere_sortie") else None
            if sortie:
                reste = (sortie - self.date).days / 365.25
                self.mesure("Bail", "bail_ferme", reste, "première sortie possible − date de l'étude", "Années de loyer assurées avant la première sortie", "nb")
                self.mesure("Bail", "loyer_ferme", loyer * max(0, reste), "loyer × années assurées", "Loyers assurés d'ici là", "eur")
                if reste < 4:
                    self.point("fragile", f"Le loyer n'est assuré que {_court(max(0, reste), 1)} {'an' if reste < 1.95 else 'ans'}",
                               f"Le bail court jusqu'au {fin.strftime('%d/%m/%Y')}, mais le locataire peut partir dès le {sortie.strftime('%d/%m/%Y')}.",
                               self.ou(bail.get("premiere_sortie")), 3)
        else:
            self.manque("Bail", "Durée, échéance et facultés de sortie du locataire.", 3)
        self._scenarios_murs(net, loyer, cout, prix, valeur, offre, reste, T)

    def _scenarios_murs(self, net, loyer, cout, prix, valeur, offre, reste, T):
        bases = [(lib, p) for lib, p in (("à l'offre", offre), ("à la valeur centrale" if offre else "au prix demandé", valeur)) if p]
        if not bases:
            return
        h = int(self.v("etude.horizon_ans") or 10)

        def refaire(p, revente, trou=0):
            f = [net] * h
            if trou:
                k, m = int(max(0, reste)), trou
                while m > 0 and k < h:
                    f[k] -= loyer * min(m, 12) / 12
                    k, m = k + 1, m - 12
            return tri([-cout(p)] + f[:-1] + [f[-1] + revente])
        S = [("Loyer stable, revente au prix payé", "Sans indexation ni hausse des prix", lambda p: refaire(p, p))]
        if reste is not None and reste < h:
            for m in (12, 24):
                S.append((f"Départ à la première sortie, {m} mois vides", "Puis relocation au même loyer, hypothèse d'étude", lambda p, m=m: refaire(p, p, m)))
        if T:
            hi = max(x["taux"] for x in T)
            S.append((f"Revente à {fmt(hi, 'pct')} de rendement", f"Taux le plus haut du dossier, soit {euros(prix(hi))}", lambda p: refaire(p, prix(hi))))
            if reste is not None and reste < h:
                S.append(("Départ, 12 mois vides et revente au taux haut", "Les deux aléas ensemble", lambda p: refaire(p, prix(hi), 12)))
        lignes, brut = [], []
        for nom, quoi, fn in S:
            r = [fn(p) for _, p in bases]
            self.scen.append({"nom": nom, "quoi": quoi, "tri": r[0], "tri_autre": r[1] if len(r) > 1 else None})
            lignes.append([nom, quoi] + [fmt(x, "pct") for x in r])
            brut.append([nom, quoi] + [round(x, 4) if x is not None else None for x in r])
        self.table_scen = {"type": "tableau", "colonnes": ["Scénario", "Ce qui change"] + [f"TRI {lib}" for lib, _ in bases], "lignes": lignes, "brut": brut,
                           "note": f"Achat sans crédit, frais d'acquisition compris, {h} ans de détention, avant impôt. Pendant la vacance, les charges habituellement payées par "
                                   "le locataire ne sont pas comptées. Aucun de ces scénarios n'est présenté comme probable."}

    # ── programme neuf ──────────────────────────────────────────────────────
    def programme(self):
        T = self.P.get("programme") or []
        if not T:
            return
        lignes, brut, total, nbt, m2 = [], [], 0, 0, []
        for x in T:
            p, s, n = x.get("prix"), x.get("surface"), x.get("nombre") or 1
            if not p:
                raise Refus(f"programme : prix manquant pour « {x.get('nom')} »")
            total, nbt = total + p * n, nbt + n
            if s:
                m2.append((p / s, x["nom"]))
            lignes.append([x["nom"], str(n), f"{nombre(s, 1)} m²" if s else "—", ("à partir de " if x.get("a_partir_de") else "") + euros(p),
                           f"{euros(p / s)}/m²" if s else "—", self.ou(x) or "—"])
            brut.append([x["nom"], n, s, p, round(p / s) if s else None, self.ou(x)])
        self.table("Prix du programme, ramenés au m²", ["Type", "Nombre", "Surface bâtie", "Prix", "Prix au m²", "Page"], lignes, brut=brut)
        self.mesure("Prix", "programme_total", total, f"somme des {nbt} biens aux prix affichés", "Valeur totale du programme aux prix affichés", "eur")
        for v, nom in m2:
            self.mesure("Prix", f"m2_{nom}", v, "prix ÷ surface bâtie", f"Prix au m², {nom}", "eur")
        if len(m2) > 1 and max(m2)[0] > min(m2)[0] * 1.3:
            self.point("fragile", "Le prix au m² varie fortement dans le programme",
                       f"De {euros(min(m2)[0])}/m² ({min(m2)[1]}) à {euros(max(m2)[0])}/m² ({max(m2)[1]}), soit {nombre(max(m2)[0] / min(m2)[0], 1)} fois plus. "
                       "Le terrain et l'emplacement expliquent peut-être l'écart ; le dossier ne le justifie pas.", "", 2)
        if any(x.get("a_partir_de") for x in T):
            self.point("fragile", "Des prix « à partir de »", "Le prix réel dépend du lot et des options. La grille complète n'est pas dans le dossier.", "", 1)
        taux = (0.04, 0.05, 0.06, 0.08)
        self.seuils = {"type": "tableau", "titre": "Revenu net annuel qu'il faudrait pour chaque rendement", "colonnes": ["Type"] + [fmt(t, "pct") for t in taux],
                       "lignes": [[x["nom"]] + [euros(x["prix"] * t) for t in taux] for x in T],
                       "brut": [[x["nom"]] + [round(x["prix"] * t) for t in taux] for x in T],
                       "note": "Prix affiché × rendement, hors frais d'acquisition et ameublement. Les rendements sont des repères de lecture : le dossier n'en annonce aucun. "
                               "Le revenu net s'entend après gestion, charges, assurance et taxes."}
        if not self.P.get("revenu") and not self.P.get("exploitation"):
            self.point("fragile", "Aucun rendement ne peut être calculé", "Le dossier ne donne ni loyer, ni taux d'occupation, ni charges. "
                       "Il présente un produit, pas un placement chiffré.", "", 3)
            self.manque("Loyers et charges", "Tarifs, occupation, charges de copropriété, honoraires de gestion et taxes : rien ne permet de calculer un rendement.", 3)

    # ── valeurs annoncées et constats ───────────────────────────────────────
    def valeurs(self):
        """« Plus-value latente » : une valeur fondée sur un revenu à venir se compare au revenu du jour."""
        lignes, noi = [], getattr(self, "noi", None)
        for x in self.P.get("valeurs") or []:
            r, t = x.get("revenu_net"), x.get("taux")
            if r and t:
                calc = r / t
                ok = abs(calc - x["valeur"]) <= x["valeur"] * 0.002
                lignes.append([x["libelle"], euros(x["valeur"]), euros(calc), "juste" if ok else "écart", self.ou(x) or "—"])
                if noi and r > noi[0] * 1.05 and self.prix:
                    jour_ = noi[0] / t
                    self.point("fragile", "La plus-value affichée s'appuie sur un revenu futur",
                               f"{euros(x['valeur'])} suppose {euros(r)} de revenu net. Avec le revenu de l'année 1 et le même taux, la valeur est de {euros(jour_)}, "
                               + (f"soit {euros(self.prix - jour_)} de moins que le prix." if jour_ < self.prix else "au-dessus du prix."), self.ou(x), 3)
            else:
                lignes.append([x["libelle"], euros(x["valeur"]), "—", "non vérifiable", self.ou(x) or "—"])
        if lignes:
            self.table("Valeurs avancées par le dossier", ["Base", "Valeur annoncée", "Refaite", "Contrôle", "Page"], lignes)

    def constats(self):
        for c in self.P.get("constats") or []:
            if c.get("cote") not in COTES or not c.get("titre") or not c.get("texte"):
                raise Refus(f"constat incomplet : cote ({', '.join(COTES)}), titre et texte sont nécessaires")
            if not c.get("page"):
                raise Refus(f"constat « {c['titre']} » sans page : une remarque sur le dossier dit où elle se lit")
            self.point(c["cote"], c["titre"], c["texte"], self.ou(c), c.get("poids", 2))
        for m in self.P.get("manques") or []:
            m = m if isinstance(m, dict) else {"titre": m}
            self.manque(m["titre"], m.get("texte", ""), m.get("poids", 2))
        for a in self.P.get("autres_chiffres") or []:
            self.kpi.append({"groupe": "Autres chiffres du dossier", "cle": None, "lib": a["libelle"], "annonce": a["valeur"], "recalcul": None,
                             "f": a.get("format", "txt"), "formule": a.get("raison", "données de calcul absentes du dossier"), "page": self.ou(a), "statut": "non vérifiable"})

    # ── assemblage ──────────────────────────────────────────────────────────
    def analyser(self):
        self.acquisition()
        self.pret()
        self.montage()
        self.murs()
        self.programme()
        self.valeurs()
        self.constats()
        if not self.kpi:
            raise Refus("aucun chiffre à recalculer : renseignez au moins acquisition, revenu ou programme")
        for k in self.annonces:      # un chiffre annoncé ne disparaît jamais
            if not any(x["cle"] == k for x in self.kpi):
                lib, f = ANNONCES[k]
                a = self.annonces[k]
                self.kpi.append({"groupe": "Autres chiffres du dossier", "cle": k, "lib": lib, "annonce": a.get("valeur") if isinstance(a, dict) else a,
                                 "recalcul": None, "f": f, "formule": "données de calcul absentes du dossier", "page": self.ou(a), "statut": "non vérifiable"})
        for liste in (self.points, self.manques):
            liste.sort(key=lambda x: -x["poids"])
        return self

    def bilan(self):
        faits = [k for k in self.kpi if k["annonce"] is not None and k["recalcul"] is not None]
        justes = [k for k in faits if k["statut"].startswith("juste")]
        nv = [k for k in self.kpi if k["statut"] == "non vérifiable"]
        s = ""
        if faits:
            s = (f"Les {len(faits)} chiffres annoncés qu'on peut refaire tombent juste." if len(justes) == len(faits) and len(faits) > 1 else
                 f"Chiffres annoncés qu'on retrouve au recalcul : {len(justes)} sur {len(faits)}.")
        R = getattr(self, "R", None)
        if R and R["tri"] is not None:
            s += f" Les hypothèses du dossier donnent un TRI de {fmt(R['tri'], 'pct')}"
            pire = min((x for x in self.scen[1:] if x["tri"] is not None), key=lambda x: x["tri"], default=None)
            s += (f" ; avec les deux aléas testés ensemble, {fmt(pire['tri'], 'pct')}." if pire and pire["nom"].startswith("Les deux") else ".")
        elif self.P.get("revenu") and self.scen:
            t = [x["tri"] for x in self.scen if x["tri"] is not None]
            s += f" Selon le scénario, le TRI va de {fmt(min(t), 'pct')} à {fmt(max(t), 'pct')}" + (" au prix de l'offre." if self.nb("revenu.offre") else ".") if t else ""
        elif self.P.get("programme") and not faits:
            s = "Le dossier n'annonce aucun rendement et ne donne pas de quoi en calculer un."
        if nv:
            s += f" {pluriel(len(nv), 'autre chiffre reste invérifiable', 'autres chiffres restent invérifiables')} avec ce dossier."
        return (s + (" " + self.P["lecture"] if self.P.get("lecture") else "")).strip()

    def _cles(self):
        """Six indicateurs au plus pour la fiche."""
        ordre = ("prix_lot", "prix_m2", "taux_entree", "couverture_1", "rendement_moyen", "tri", "multiple", "part_vente", "rendement_brut", "rendement_net",
                 "rendement_valeur", "bail_ferme", "programme_total")
        L = [k for c in ordre for k in self.kpi if k["cle"] == c and k["recalcul"] is not None]
        L += [k for k in self.kpi if str(k["cle"]).startswith("m2_")]
        return L[:6]

    def rapport(self):
        P, b = self.P, self.P.get("bien") or {}
        par = {c: [p for p in self.points if p["cote"] == c] for c in COTES}
        court = lambda L, n: [{"titre": x["titre"], "page": x.get("page", "")} for x in L[:n]]
        questions = self.questions or [m["titre"] for m in self.manques]
        fiche = {"cle": "ficheCritique", "titre": "Fiche de synthèse critique", "bilan": self.bilan(),
                 "cles": [{"lib": k["lib"], "annonce": fmt(k["annonce"], k["f"]) if k["annonce"] is not None else "non annoncé",
                           "recalcul": fmt(k["recalcul"], k["f"]), "statut": k["statut"]} for k in self._cles()],
                 "colonnes": [{"titre": "Ce qui tient", "cls": "ok", "points": court(par["solide"], 4)},
                              {"titre": "Ce qui est fragile", "cls": "alerte", "points": court(sorted(par["contradiction"] + par["fragile"], key=lambda x: -x["poids"]), 7)}],
                 "manques": court(self.manques, 6), "questions": questions[:5]}

        def bloc(cote, titre):
            return [{"type": "points", "titre": titre, "points": par[cote]}] if par[cote] else []
        secs = [fiche, {"cle": "pointsCritiques", "titre": "Les points à examiner", "blocs":
                bloc("contradiction", "Le dossier se contredit ou se trompe") + bloc("fragile", "Fragile ou présenté sous son meilleur jour") + bloc("solide", "Ce qui tient")}]
        groupes = []
        for k in self.kpi:
            if k["groupe"] not in groupes:
                groupes.append(k["groupe"])
        blocs = []
        for g in groupes:
            L = [k for k in self.kpi if k["groupe"] == g]
            blocs.append({"type": "tableau", "titre": g, "colonnes": ["Indicateur", "Annoncé", "Refait", "Calcul", "Page", "Lecture"], "largeurs": [.27, .14, .14, .24, .08, .13],
                          "lignes": [[k["lib"], fmt(k["annonce"], k["f"]), fmt(k["recalcul"], k["f"]), k["formule"], k["page"] or "—", k["statut"]] for k in L],
                          "brut": [[k["lib"], k["annonce"], round(k["recalcul"], 4) if k["recalcul"] is not None else None, k["formule"], k["page"], k["statut"]] for k in L]})
        secs.append({"cle": "detailKpi", "titre": "Détail des indicateurs", "blocs": blocs})
        if self.tables or getattr(self, "seuils", None):
            secs.append({"cle": "recalculs", "titre": "Les calculs refaits", "blocs": self.tables + ([self.seuils] if getattr(self, "seuils", None) else [])})
        if getattr(self, "table_scen", None):
            secs.append({"cle": "scenariosProposition", "titre": "Scénarios à regarder", "blocs": [self.table_scen]})
        demandes = [f"{m['titre']} : {m['texte'][0].lower() + m['texte'][1:]}" if m["texte"] else m["titre"] for m in self.manques]
        secs.append({"cle": "demandes", "titre": "Ce qu'il faut demander", "blocs":
                     ([{"type": "liste", "titre": "Informations absentes du dossier", "elements": demandes}] if demandes else [])
                     + ([{"type": "liste", "titre": "Questions à poser", "elements": self.questions}] if self.questions else [])})
        secs.append({"cle": "limites", "titre": "Portée de l'étude et origine des chiffres", "blocs": self._limites()})
        secs = [s for s in secs if s.get("blocs", True)]
        lieu = " · ".join(str(x) for x in (b.get("adresse"), b.get("ville"), b.get("pays")) if x)
        return {"gabarit": "renta", "titre_document": f"Analyse critique — {P['nom']}",
                "cover": {"titre": "Analyse critique d'une proposition", "adresse": P["nom"], "ville": lieu, "date": date_longue(self.date.isoformat()), "sans_donnees": True},
                "sections": secs}

    def _nom(self, chemin, x):
        """Nom lisible d'une donnée : les chemins du JSON ne disent rien au lecteur du rapport."""
        bloc, _, cle = chemin.partition(".")
        if bloc == "annonces":
            return "Annoncé : " + ANNONCES[cle][0]
        if x.get("libelle") or x.get("nom"):
            return x.get("libelle") or x["nom"]
        if bloc.startswith("exploitation"):
            a = self.P["exploitation"][int(bloc[13:-1]) - 1].get("annee", "")
            return f"{'Flux' if cle == 'flux' else 'Revenu net'} {a}"
        if "table_taux" in cle:
            return f"Valeur à {fmt(x['taux'], 'pct')}"
        return NOMS.get(chemin, chemin)

    def _val(self, x):
        v = x.get("valeur", x.get("montant", x.get("prix", x.get("revenu_net"))))
        if isinstance(v, str):
            return "/".join(reversed(v.split("-"))) if len(v) == 10 and v[4] == "-" else v
        return "—" if v is None else fmt(v, "pct") if 0 < abs(v) < 1 else _court(v, 2)

    def _limites(self):
        cites = [x for x in self.feuilles.values() if x.get("citation")]
        t = ["Étude faite avec les seuls chiffres du dossier. Rien n'a été visité, et aucune pièce d'origine (bail, titre, prêt, comptes) n'a été consultée.",
             "« Juste » veut dire que le calcul se retrouve avec les données du dossier. Cela ne dit rien de la qualité de ces données.",
             "Les montants sont avant impôt. L'étude ne conseille ni d'acheter, ni de vendre, ni un prix."]
        if self.lu and cites:
            ok = sum(1 for x in cites if x.get("verifiee"))
            t.append(f"Citations retrouvées mot pour mot dans le document : {ok} sur {len(cites)}." + (" Les autres sont signalées là où elles servent." if ok < len(cites) else ""))
        elif cites:
            t.append("Les citations n'ont pas été recherchées dans le document : il n'a pas été fourni au script.")
        blocs = [{"type": "liste", "elements": t}]
        L = [[self._nom(k, x), self._val(x), str(x["page"]), x.get("citation", "—"), "retrouvée" if x.get("verifiee") else x.get("statut", "—")]
             for k, x in self.feuilles.items() if not k.startswith("constats") and x.get("page")]
        if L:
            blocs.append({"type": "tableau", "titre": "Où chaque donnée a été lue", "colonnes": ["Donnée", "Valeur", "Page", "Citation", "Contrôle"], "lignes": L,
                          "largeurs": [.27, .14, .07, .38, .14]})
        return blocs


def pour_excel(secs):
    """Fiche et points en texte ou tableau simple : l'Excel et la mise en page du modèle ne connaissent que ces blocs."""
    out = {}
    for s in secs:
        if s["cle"] == "ficheCritique":
            blocs = [{"type": "texte", "texte": s["bilan"]},
                     {"type": "tableau", "colonnes": ["Indicateur", "Annoncé", "Refait", "Lecture"], "lignes": [[c["lib"], c["annonce"], c["recalcul"], c["statut"]] for c in s["cles"]]}]
            blocs += [{"type": "tableau", "colonnes": [c["titre"], "Page"], "lignes": [[p["titre"], p["page"]] for p in c["points"]]} for c in s["colonnes"] if c["points"]]
            if s["manques"]:
                blocs.append({"type": "tableau", "colonnes": ["Ce qui manque"], "lignes": [[p["titre"]] for p in s["manques"]]})
            blocs.append({"type": "tableau", "colonnes": ["Questions à poser"], "lignes": [[q] for q in s["questions"]]})
        else:
            blocs = []
            for b in s["blocs"]:
                if b["type"] == "points":
                    blocs.append({"type": "tableau", "titre": b["titre"], "colonnes": ["Point", "Explication", "Page"],
                                  "lignes": [[p["titre"], p["texte"], p["page"]] for p in b["points"]]})
                else:
                    blocs.append(b)
        out[s["cle"]] = {"titre": s["titre"], "blocs": blocs}
    return generique(out)


def main(argv=None):
    ap = argparse.ArgumentParser(description="Analyse critique d'une proposition d'investissement")
    ap.add_argument("proposition")
    ap.add_argument("--pieces", nargs="*", default=[], help="le ou les PDF lus : chaque citation y est recherchée")
    ap.add_argument("--sortie", default="sortie")
    a = ap.parse_args(argv)
    with open(a.proposition, encoding="utf-8") as f:
        P = json.load(f)
    try:
        E = Etude(P, charger_pieces(a.pieces) if a.pieces else None).analyser()
        app = E.rapport()
    except Refus as e:
        sys.exit(f"Proposition refusée : {e}")
    os.makedirs(a.sortie, exist_ok=True)
    res = {"bilan": E.bilan(), "indicateurs": [{k: x[k] for k in ("groupe", "cle", "lib", "annonce", "recalcul", "statut", "page", "formule")} for x in E.kpi],
           "points": E.points, "manques": E.manques, "scenarios": E.scen}
    app = insecables(en_devise(app, E.d))
    with open(os.path.join(a.sortie, "resultat.json"), "w", encoding="utf-8") as f:
        json.dump(en_devise(res, E.d), f, ensure_ascii=False, indent=1)
    with open(os.path.join(a.sortie, "rapport.json"), "w", encoding="utf-8") as f:
        json.dump({"titre": app["titre_document"], "date": E.date.strftime("%d/%m/%Y"), "sections": pour_excel(app["sections"]), "app": app}, f, ensure_ascii=False, indent=1)
    print(res["bilan"] if E.d == "€" else en_devise(res["bilan"], E.d))
    nr = [k for k, x in E.feuilles.items() if x.get("citation") and E.lu and not x.get("verifiee")]
    if nr:
        print("Citations non retrouvées, à relire :", ", ".join(nr))
    print("Écrit :", os.path.join(a.sortie, "rapport.json"))


if __name__ == "__main__":
    main()
