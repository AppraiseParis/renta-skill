"""Dossier d'investisseur : types de biens de rapport, mode hors de France, comparaison et scénarios.

preparer(p, F)   complète le projet avant le calcul (état locatif, réglages propres au type, pays) ;
analyser(…)      ajoute au rapport la réserve, la comparaison entre ce que le dossier annonce et ce que le
                 calcul donne, les scénarios à regarder, l'origine de chaque donnée et la valeur par le revenu.

Règles : aucun loyer, taux ou prix n'est proposé. Un chiffre du dossier qu'on ne sait pas recalculer est dit
« invérifiable ». Les scénarios relancent tous le moteur de renta.py ; aucun n'est présenté comme probable.
"""
import copy
import datetime as dt

import app_renta as APP
import dpe_reclassement as DR
import frais_achat as FA
import valeur_revenu as VR
from immo_commun import types_bien as TB
from immo_commun.rapport import euros, nombre, pct

TYPES = ("appartement", "maison", "immeuble", "commerce", "bureaux")
LOGEMENTS = ("appartement", "maison")
PROFESSIONNELS = ("commerce", "bureaux")
NOM_TYPE = {"appartement": "appartement", "maison": "maison", "immeuble": "immeuble de rapport",
            "commerce": "murs de commerce", "bureaux": "bureaux"}
DEVISES = {"USD": "$", "CAD": "$ CA", "GBP": "£", "CHF": "CHF", "AED": "AED", "MAD": "MAD", "ILS": "₪", "EUR": "€"}
FRANCE = {"", "france", "fr"}
PIED2 = 0.09290304


class Refus(ValueError):
    """Projet incomplet ou incohérent : le message s'affiche tel quel."""


# ── préparation ──────────────────────────────────────────────────────────────
def preparer(p, F):
    b = p.setdefault("bien", {})
    try:
        TB.normaliser(b, admis=TYPES)
    except TB.TypeNonCouvert as e:
        raise Refus(str(e))
    t = b["type"]
    etranger = str(b.get("pays") or "").strip().lower() not in FRANCE
    dv = p.get("dossier_vendeur")
    if dv is not None and not b.get("adresse"):
        raise Refus("adresse du bien absente du dossier : demandez-la à l'utilisateur (bien.adresse), sans la déduire")
    if not (p.get("achat") or {}).get("prix"):
        raise Refus("prix d'achat manquant (achat.prix)")
    try:
        FA.du_projet(p["achat"])
    except ValueError as e:
        raise Refus(str(e))
    mode = p["achat"].get("mode") or "amiable"
    if mode != "amiable" and etranger:
        raise Refus("les ventes notariales (achat.mode) n'existent qu'en France")
    if DR.verifier(b):
        raise Refus(DR.verifier(b))
    p.setdefault("financement", {})
    L, X, J = p.setdefault("location", {}), p.setdefault("fiscalite", {}), p.setdefault("projection", {})
    notes, injectes = [], {}
    origine = {bloc: set(p.get(bloc) or {}) for bloc in ("bien", "achat", "financement", "location", "fiscalite", "projection")}

    if mode != "amiable" and p["achat"].get("frais_agence"):
        p["achat"]["frais_agence"] = 0
        notes.append("Honoraires d'agence ignorés : il n'y a pas d'agence dans une vente notariale.")

    def defaut(bloc, cle, valeur, raison):
        if p[bloc].get(cle) is None:
            p[bloc][cle] = valeur
            injectes[f"{bloc}.{cle}"] = raison

    if str(b.get("surface_unite") or "m2").lower() in ("sqft", "sq ft", "pi2", "pieds2"):
        for x in [b] + (L.get("lots") or []):
            if x.get("surface"):
                x["surface"] = round(x["surface"] * PIED2, 1)
        b["surface_unite"] = "m2"
        notes.append("Surfaces du dossier données en pieds carrés, converties en mètres carrés (1 pied carré = 0,0929 m²).")

    lots = L.get("lots") or []
    if lots:
        en_place = sum(x.get("loyer_mensuel") or 0 for x in lots if _occupe(x))
        if not L.get("loyer_mensuel_hc"):
            if not en_place:
                raise Refus("aucun lot loué dans l'état locatif : indiquez le loyer retenu (location.loyer_mensuel_hc)")
            defaut("location", "loyer_mensuel_hc", en_place, "Somme des loyers en place de l'état locatif")
        elif abs(L["loyer_mensuel_hc"] - en_place) > 1:
            notes.append(f"Le loyer retenu ({euros(L['loyer_mensuel_hc'])} par mois) ne correspond pas à la somme des loyers "
                         f"en place de l'état locatif ({euros(en_place)}).")
        vides = [x for x in lots if not _occupe(x)]
        if vides:
            notes.append(f"{len(vides)} lot(s) vacant(s) sur {len(lots)} : leur loyer n'est pas compté dans le calcul principal, "
                         "seulement dans le scénario de relocation.")
        if not b.get("surface") and all(x.get("surface") for x in lots):
            b["surface"] = round(sum(x["surface"] for x in lots), 1)
            injectes["bien.surface"] = "Somme des surfaces de l'état locatif"
    if lots and all(x.get("surface") for x in lots) and any(not _occupe(x) for x in lots):
        b["surface_louee"] = round(sum(x["surface"] for x in lots if _occupe(x)), 1)   # le loyer en place ne porte que sur elle
    if not L.get("loyer_mensuel_hc"):
        raise Refus("loyer manquant (location.loyer_mensuel_hc ou location.lots) : il vient du dossier ou de l'utilisateur")

    if etranger:
        r = "Hors de France : aucune référence, compté à zéro"
        for bloc, cle in (("achat", "frais_notaire"), ("location", "gli_pct"), ("location", "cfe"), ("location", "comptable"),
                          ("location", "taxe_fonciere"), ("projection", "revalorisation_loyer"),
                          ("projection", "inflation_charges"), ("projection", "hausse_copro")):
            defaut(bloc, cle, 0, r)
        if X.get("regime") not in (None, "taux_global"):
            raise Refus("hors de France, les régimes fiscaux français ne s'appliquent pas aux revenus étudiés ici : laissez "
                        "fiscalite.regime vide et donnez, s'il est connu, fiscalite.taux_impot_global")
        defaut("fiscalite", "regime", "taux_global", "Hors de France")
    elif X.get("regime") == "taux_global":
        raise Refus("le régime taux_global est réservé aux biens hors de France (bien.pays)")
    if t in PROFESSIONNELS:
        for cle in ("gli_pct", "relocation_mois"):
            defaut("location", cle, 0, "Sans objet pour un bail professionnel")
        if str(X.get("regime", "")).startswith("lmnp"):
            raise Refus("le régime LMNP concerne les logements meublés : pour des murs ou des bureaux, foncier_reel ou foncier_micro")
    if etranger or t in PROFESSIONNELS:
        a = J.setdefault("appreciation", {})
        for k in ("ct", "mt", "lt"):
            if a.get(k) is None:
                a[k] = 0
                injectes[f"projection.appreciation.{k}"] = "Aucune référence : prix supposé stable"
    if X.get("regime") is None and t not in LOGEMENTS:
        reel = L["loyer_mensuel_hc"] * 12 > F["regimes"]["foncier_micro"]["plafond_loyers"]
        defaut("fiscalite", "regime", "foncier_reel" if reel else "foncier_micro", "Choisi selon le montant des loyers")
    if X.get("regime") is not None and X["regime"] not in F["regimes"]:
        raise Refus(f"régime fiscal « {X['regime']} » non calculé (régimes : {', '.join(k for k in F['regimes'] if k != 'taux_global')}). "
                    "Une SCI à l'impôt sur les sociétés demande un expert-comptable")
    code = str(b.get("devise") or "").upper()
    devise = DEVISES.get(code, b.get("devise")) or "€"
    if etranger and not b.get("devise"):
        notes.append("Devise non précisée : les montants sont affichés en euros, à vérifier.")
    return {"type": t, "etranger": etranger, "pays": b.get("pays"), "devise": devise, "notes": notes, "injectes": injectes,
            "origine": origine, "noter": t in LOGEMENTS and not etranger, "nom_type": NOM_TYPE[t], "dossier": dv is not None,
            "lus": (dv or {}).get("lus") or {}}


def _occupe(lot):
    return lot.get("occupe", True) not in (False, "non", "vacant")


def pour_dvf(p):
    """Immeuble : DVF se lit sur des appartements de la taille moyenne d'un lot (comparaison dite au rapport)."""
    if p["bien"].get("type") != "immeuble":
        return p
    n = len(p["location"].get("lots") or []) or (p.get("immeuble") or {}).get("lots")
    q = copy.deepcopy(p)
    q["bien"]["type"] = "appartement"
    q["bien"].pop("pieces", None)
    if n and q["bien"].get("surface"):
        q["bien"]["surface"] = q["bien"]["surface"] / n
    return q


def en_devise(o, devise):
    if devise == "€":
        return o
    if isinstance(o, str):
        return o.replace("€", devise).replace("en euros", "dans la devise du dossier")
    if isinstance(o, dict):
        return {k: en_devise(v, devise) for k, v in o.items()}
    return [en_devise(v, devise) for v in o] if isinstance(o, list) else o


# ── comparaison dossier / recalcul ───────────────────────────────────────────
# clé → (libellé, format, sens favorable à l'acheteur : +1 plus haut, −1 plus bas)
CHIFFRES = {
    "prix": ("Prix", "eur", -1), "prix_m2": ("Prix au m²", "eur", -1), "loyer_annuel": ("Loyer annuel hors charges", "eur", 1),
    "vacance": ("Vacance", "pct", -1), "charges_annuelles": ("Charges annuelles du propriétaire", "eur", -1),
    "taxe_fonciere": ("Taxe foncière", "eur", -1), "travaux": ("Travaux", "eur", -1),
    "revenu_net": ("Revenu net annuel (NOI)", "eur", 1), "rendement_brut": ("Rendement brut", "pct", 1),
    "rendement_net": ("Rendement net", "pct", 1), "cash_flow_mensuel": ("Cash-flow mensuel avant impôt", "eur", 1),
    "cash_on_cash": ("Cash-on-cash avant impôt", "pct", 1), "dscr": ("Couverture de la dette (DSCR)", "x", 1),
    "tri": ("TRI avant impôt", "pct", 1), "appreciation": ("Valorisation du bien, par an", "pct", 1),
    "prix_revente": ("Prix de revente", "eur", 1), "gain_total": ("Gain net total avant impôt", "eur", 1),
    "valeur_marche": ("Valeur de marché", "eur", 1), "horizon": ("Durée de détention", "ans", 0),
    "revalorisation_loyer": ("Hausse annuelle des loyers", "pct", 1),
}
POSTES = {"vacance": "Vacance", "impayes": "Impayés", "copropriete": "Charges de copropriété non récupérables",
          "taxe_fonciere": "Taxe foncière", "assurance_pno": "Assurance propriétaire non occupant", "gestion": "Gestion locative",
          "assurance_loyers_impayes": "Assurance loyers impayés", "entretien": "Entretien", "gros_travaux": "Gros travaux (CapEx)",
          "relocation": "Frais de relocation", "cfe": "CFE", "comptable": "Expert-comptable", "frais_acquisition": "Frais d'acquisition"}


def fmt(v, f):
    if v is None:
        return "—"
    return {"eur": lambda: euros(v), "pct": lambda: pct(v, 2, False), "x": lambda: nombre(v, 2), "ans": lambda: f"{nombre(v)} ans"}[f]()


def _chiffres(dv):
    out = {}
    for k, c in (dv.get("chiffres") or {}).items():
        if k not in CHIFFRES:
            raise Refus(f"dossier_vendeur.chiffres.{k} : chiffre inconnu (admis : {', '.join(CHIFFRES)})")
        c = c if isinstance(c, dict) else {"valeur": c}
        if c.get("valeur") is None:
            continue
        if CHIFFRES[k][1] == "pct" and abs(c["valeur"]) >= 1:
            raise Refus(f"dossier_vendeur.chiffres.{k} : écrivez un pourcentage en décimal (0.062 pour 6,2 %)")
        out[k] = c
    return out


def _ou(src):
    if not src:
        return ""
    s = " ".join(x for x in (str(src.get("doc") or ""), f"p. {src['page']}" if src.get("page") else "") if x)
    return s + (" (citation non retrouvée)" if src.get("statut") == "non vérifiée" else "")


def _avant_impot(p, F, calculer):
    q = copy.deepcopy(p)
    q["fiscalite"] = {"regime": "taux_global", "taux_impot_global": 0, "taux_impot_plus_value": 0}
    if p["fiscalite"].get("regime") != "lmnp_reel":
        q["location"]["comptable"] = 0
    return q


def _annee(annees, h):
    return annees[max(0, min(len(annees), int(h)) - 1)]


def _ecart(v, r, f):
    if r is None or v is None:
        return None, "—", None
    if f in ("pct", "x"):
        d = v - r
        if abs(d) < 0.00005:
            return d, "aucun", True
        return d, (("+" if d >= 0 else "−") + (f"{nombre(abs(d) * 100, 2)} pt" if f == "pct" else nombre(abs(d), 2))), abs(d) <= (0.002 if f == "pct" else 0.03)
    if not r:
        return v, "—" if v else "aucun", not v
    d = (v - r) / abs(r)
    if v * r < 0:      # un pourcentage entre un gain et une perte ne veut rien dire
        return d, ("+" if d >= 0 else "−") + euros(abs(v - r)), False
    return d, "aucun" if abs(d) < 0.0005 else pct(d, 1), abs(d) <= 0.03


def comparer(p, F, calculer, v, vb, marche, pub, prep):
    """Tableau « selon le dossier / recalcul » : une ligne par chiffre annoncé."""
    c = _chiffres(p["dossier_vendeur"])
    A, L, b, H = p["achat"], p["location"], p["bien"], v["H"]
    a1, b1 = v["annees"][0], vb["annees"][0]
    n = len(v["annees"])
    h = int((c.get("horizon") or {}).get("valeur") or n)
    hb = _annee(vb["annees"], h)
    ap_moy = (_annee(v["annees"], h)["valeur_bien"] / A["prix"]) ** (1 / min(h, n)) - 1
    surface = b.get("surface")
    dvf = marche["mediane"] if marche and marche.get("n") and b.get("type") in LOGEMENTS else None
    vac = v["H"]["vacance_mois"] if L.get("vacance_mois") is None else L["vacance_mois"]
    refait = {"prix": A["prix"], "prix_m2": A["prix"] / surface if surface else None, "loyer_annuel": v["loyer_pot"],
              "vacance": vac / 12, "charges_annuelles": a1["charges"], "taxe_fonciere": L.get("taxe_fonciere"),
              "travaux": A.get("travaux"), "revenu_net": v["noi"], "rendement_brut": v["loyer_pot"] / A["prix"],
              "rendement_net": v["noi"] / A["prix"], "cash_flow_mensuel": b1["cash_flow"] / 12,
              "cash_on_cash": b1["cash_flow"] / v["apport"] if v["apport"] else None, "dscr": v["dscr"], "tri": hb["tri"],
              "appreciation": ap_moy, "prix_revente": hb["valeur_bien"], "gain_total": hb["gain_net"],
              "valeur_marche": dvf * surface if dvf and surface else None, "horizon": n,
              "revalorisation_loyer": H["revalorisation_loyer"]}
    saisies = ("prix", "loyer_annuel", "taxe_fonciere", "travaux", "vacance", "horizon", "appreciation", "revalorisation_loyer")
    precis = {"rendement_net": f"sur le prix seul ; frais et travaux compris, {fmt(v['rend_net'], 'pct')}",
              "cash_flow_mensuel": f"après impôt : {euros(a1['cash_flow'] / 12)}",
              "tri": f"sur {min(h, n)} ans ; après impôt : {fmt(_annee(v['annees'], h)['tri'], 'pct')}",
              "gain_total": f"sur {min(h, n)} ans ; après impôt : {euros(_annee(v['annees'], h)['gain_net'])}",
              "prix_revente": f"à {min(h, n)} ans, selon la valorisation retenue",
              "valeur_marche": "médiane DVF du quartier × surface, sans tenir compte de l'état ni de l'étage"}
    if prep["etranger"]:
        precis.update({k: precis[k].split(" ; après impôt")[0] for k in ("tri", "gain_total")})
        precis.pop("cash_flow_mensuel")
        if p["fiscalite"].get("taux_impot_global"):
            precis["cash_flow_mensuel"] = f"après impôt au taux saisi : {euros(a1['cash_flow'] / 12)}"
    lignes, brut = [], []
    for k, (lib, f, sens) in CHIFFRES.items():
        if k not in c:
            continue
        val, r = c[k]["valeur"], refait[k]
        d, e_txt, ok = _ecart(val, r, f)
        if r is None:
            lect = ("invérifiable : aucune donnée comparable" if k == "valeur_marche" else
                    "sans objet : pas d'emprunt" if k == "dscr" and not v["annuite"] else
                    "sans objet : pas d'apport" if k == "cash_on_cash" else "invérifiable avec les données fournies")
        elif k in saisies and ok:
            lect = "repris dans le calcul, à confirmer par une pièce" if k != "horizon" else "repris dans le calcul"
        elif k == "horizon":
            lect = "durée différente de celle du calcul"
        elif ok:
            lect = "cohérent"
        else:
            ref = "l'hypothèse retenue" if k in ("vacance", "appreciation", "revalorisation_loyer", "travaux") else "le recalcul"
            lect = f"le dossier est plus {'favorable' if d * sens > 0 else 'prudent'} que {ref}"
        if k in precis and r is not None:
            lect += f" ({precis[k]})"
        ou = _ou(c[k].get("source"))
        lignes.append([lib, fmt(val, f) + (f" · {ou}" if ou else ""), fmt(r, f), e_txt, lect])
        brut.append({"cle": k, "dossier": val, "recalcul": round(r, 4) if r is not None else None, "lecture": lect})
    return c, lignes, brut


def coherence_interne(c, p):
    """Les chiffres du dossier recalculés avec ses propres chiffres : une erreur ici ne dépend d'aucune hypothèse."""
    x = {k: v["valeur"] for k, v in c.items()}
    prix = x.get("prix") or p["achat"]["prix"]
    surf = p["bien"].get("surface")
    net = x["revenu_net"] if "revenu_net" in x else (x["loyer_annuel"] - x["charges_annuelles"]
                                                     if "loyer_annuel" in x and "charges_annuelles" in x else None)
    tests = [("rendement_brut", "loyer annuel ÷ prix", x["loyer_annuel"] / prix if x.get("loyer_annuel") else None),
             ("revenu_net", "loyer annuel − charges", x["loyer_annuel"] - x["charges_annuelles"]
              if "loyer_annuel" in x and "charges_annuelles" in x else None),
             ("rendement_net", "revenu net ÷ prix", net / prix if net is not None else None),
             ("prix_m2", "prix ÷ surface", prix / surf if surf else None)]
    out = []
    for k, formule, r in tests:
        if k in x and r is not None:
            _d, e, ok = _ecart(x[k], r, CHIFFRES[k][1])
            out.append([CHIFFRES[k][0], formule, fmt(x[k], CHIFFRES[k][1]), fmt(r, CHIFFRES[k][1]),
                        "juste" if ok else f"ne tombe pas juste ({e})"])
    return out


def postes_absents(p, v, incluses):
    L, H, ind = p["location"], v["H"], v["ind"]
    h = lambda k: L[k] if L.get(k) is not None else H.get(k, 0)
    d, eff, pot = ind["charges_detail"], ind["loyer_effectif"], ind["loyer_potentiel"]
    montants = {"vacance": pot * h("vacance_mois") / 12, "impayes": pot * h("impayes_pct"), "copropriete": d["copropriete"],
                "taxe_fonciere": d["taxe_fonciere"], "assurance_pno": d["assurance_pno"], "gestion": eff * (L.get("gestion_pct") or 0),
                "assurance_loyers_impayes": eff * h("gli_pct"), "entretien": eff * L.get("entretien_pct", H["entretien_pct_loyer"]),
                "gros_travaux": eff * h("capex_pct"), "relocation": d["relocation"], "cfe": d["cfe"], "comptable": d["comptable"],
                "frais_acquisition": ind["cout_total"] - p["achat"]["prix"] - ind["travaux_avec_imprevus"] - p["achat"].get("meubles", 0)}
    inconnus = [k for k in incluses if k not in POSTES]
    if inconnus:
        raise Refus(f"dossier_vendeur.charges_incluses : poste inconnu « {inconnus[0]} » (admis : {', '.join(POSTES)})")
    return [(k, m) for k, m in montants.items() if k not in incluses and m >= 1]


# ── scénarios ────────────────────────────────────────────────────────────────
def _annees_restantes(x):
    if x.get("annees_restantes") is not None:
        return float(x["annees_restantes"])
    if x.get("echeance"):
        try:
            return max(0.0, (dt.date.fromisoformat(str(x["echeance"])[:10]) - dt.date.today()).days / 365.25)
        except ValueError:
            raise Refus(f"échéance de bail illisible : « {x['echeance']} » (attendu AAAA-MM-JJ)")
    return None


def scenarios(p, F, calculer, v, c, pub, prep):
    """[(nom, ce qui change, projet modifié)] : le calcul principal, le dossier pris au mot, puis un aléa à la fois."""
    t, L, A, Fi = prep["type"], p["location"], p["achat"], p["financement"]
    out, chocs = [], []
    loyer = L["loyer_mensuel_hc"]
    n = len(v["annees"])

    def ajouter(nom, quoi, modif, choc=False):
        q = copy.deepcopy(p)
        modif(q)
        out.append((nom, quoi, q))
        if choc:
            chocs.append(modif)

    if c is not None:
        x = {k: w["valeur"] for k, w in c.items()}

        def dossier(q):
            la = x.get("loyer_annuel") or loyer * 12
            ch = x.get("charges_annuelles")
            if ch is None:
                ch = (la - x["revenu_net"] if "revenu_net" in x else la - x["rendement_net"] * (x.get("prix") or A["prix"])
                      if "rendement_net" in x else x.get("taxe_fonciere", 0))
            q["location"] = {"loyer_mensuel_hc": la / 12, "vacance_mois": 12 * x.get("vacance", 0), "charges_copro_non_recup_an": max(0, ch),
                             **{k: 0 for k in ("impayes_pct", "gli_pct", "entretien_pct", "capex_pct", "relocation_mois", "cfe",
                                               "comptable", "gestion_pct", "taxe_fonciere", "assurance_pno")}}
            if "travaux" in x:
                q["achat"]["travaux"] = x["travaux"]
            if "appreciation" in x:
                q["projection"]["appreciation"] = {k: x["appreciation"] for k in ("ct", "mt", "lt")}
            if "revalorisation_loyer" in x:
                q["projection"]["revalorisation_loyer"] = x["revalorisation_loyer"]
        ch_txt = ("les charges tirées de ses chiffres" if {"charges_annuelles", "revenu_net", "rendement_net"} & set(x) else
                  "aucune charge, faute d'en annoncer" if "taxe_fonciere" not in x else "la seule taxe foncière")
        ajouter("Dossier pris au mot", f"Loyer du dossier, {ch_txt}, " + ("sa valorisation" if "appreciation" in x else "la même valorisation")
                + ", votre financement", dossier)
    out.append(("Calcul principal", "Hypothèses de l'étude", p))

    vides = [x for x in L.get("lots") or [] if not _occupe(x) and x.get("loyer_marche_mensuel")]
    if vides:
        plus = sum(x["loyer_marche_mensuel"] for x in vides)
        ajouter("Lots vacants reloués", f"{len(vides)} lot(s) reloué(s) dès l'année 1 au loyer indiqué, {euros(plus)} de plus par mois",
                lambda q: q["location"].update(loyer_mensuel_hc=loyer + plus))
    # loyer face à une référence : plafond légal, loyer d'annonce, valeur locative donnée par l'utilisateur
    surf = p["bien"].get("surface_louee") or p["bien"].get("surface")
    if t not in PROFESSIONNELS and surf:
        enc = pub.get("encadrement") or {}
        plaf = L.get("loyer_reference_majore_m2") or ((enc.get("detail") or {}).get("plafond") if enc.get("etat") == "ok" and enc.get("valeur") else None)
        la = pub.get("loyers_annonce") or {}
        ref = [(plaf * surf, "ramené au loyer de référence majoré")] if plaf else []
        if la.get("etat") == "ok":
            ref.append((la["valeur"] * surf, "ramené au loyer d'annonce de la commune (charges comprises)"))
        ref = [r for r in ref if r[0] < loyer * 0.98]
        if ref:
            m, quoi = min(ref)
            ajouter("Loyer ramené à la référence", f"{euros(loyer)} {quoi}, {euros(m)} par mois",
                    lambda q: q["location"].update(loyer_mensuel_hc=m), True)
    marche_an = VR.loyer_marche_an(p) if t in PROFESSIONNELS and not prep["etranger"] else None
    bail = {**(p.get(t) or {}), **{k: L[k] for k in ("annees_restantes", "echeance") if L.get(k) is not None}}
    if bail.get("annees") is not None:
        bail.setdefault("annees_restantes", bail["annees"])
    if marche_an and abs(marche_an / 12 / loyer - 1) > 0.05:
        r = _annees_restantes(bail)
        an = int(r) + 1 if r is not None else 3
        if an <= n:
            ajouter("Loyer révisé au renouvellement", f"À partir de l'année {an}, {euros(marche_an)} par an : la valeur locative indiquée",
                    lambda q: q["location"].update(evenements=[{"annee": an, "vacance_mois": 0, "nouveau_loyer_mensuel": marche_an / 12}]))
    # départ du locataire
    lots = [x for x in L.get("lots") or [] if _occupe(x) and x.get("loyer_mensuel")]
    gros = max(lots, key=lambda x: x["loyer_mensuel"]) if len(lots) > 1 else None
    r = _annees_restantes(gros or bail)
    an = min(n, int(r) + 1 if r is not None else (3 if t in PROFESSIONNELS else 2))
    mois = L.get("vacance_relocation_mois") or (12 if t in PROFESSIONNELS else 6 if gros else 3)
    ev = {"annee": an, "vacance_mois": mois}
    if gros:
        ev["loyer_concerne_mensuel"] = gros["loyer_mensuel"]
        if gros.get("loyer_marche_mensuel"):
            ev["nouveau_loyer_mensuel"] = gros["loyer_marche_mensuel"]
        qui = f"Le plus gros loyer ({gros.get('nom') or 'lot'}, {euros(gros['loyer_mensuel'])} par mois) part"
    else:
        qui = "Le locataire part"
        if marche_an:
            ev["nouveau_loyer_mensuel"] = marche_an / 12
    suite = ("au même loyer" if ev.get("nouveau_loyer_mensuel") is None else f"à {euros(ev['nouveau_loyer_mensuel'])} par mois")

    def depart(q):
        e = dict(ev)
        if not gros and "nouveau_loyer_mensuel" not in e:
            e["loyer_concerne_mensuel"] = q["location"]["loyer_mensuel_hc"]
        q["location"]["evenements"] = [e]
    ajouter("Départ du locataire", f"{qui} en année {an}" + ("" if r is not None else " (échéance inconnue, année prise par hypothèse)")
            + f", {mois} mois vides, reloué {suite}", depart, True)
    ap = v["H"]["appreciation"]
    if any(ap[k] > 0 for k in ("ct", "mt", "lt")):
        ajouter("Aucune hausse de prix", "Le bien se revend au prix d'achat",
                lambda q: q["projection"].update(appreciation={"ct": 0, "mt": 0, "lt": 0}), True)
    else:
        ajouter("Baisse du prix de 10 %", "Revente 10 % sous le prix d'achat, baisse étalée sur les trois premières années",
                lambda q: q["projection"].update(appreciation={"ct": 0.9 ** (1 / 3) - 1, "mt": 0, "lt": 0}), True)
    if v["ind"]["emprunt"]:
        ajouter("Crédit plus cher", f"Taux de {pct(Fi.get('taux', 0.035) + 0.01, 2, False)} au lieu de {pct(Fi.get('taux', 0.035), 2, False)}",
                lambda q: q["financement"].update(taux=Fi.get("taux", 0.035) + 0.01), True)
    if A.get("travaux"):
        ajouter("Travaux 25 % plus chers", f"{euros(A['travaux'] * 1.25)} au lieu de {euros(A['travaux'])}, avant imprévus",
                lambda q: q["achat"].update(travaux=A["travaux"] * 1.25), True)

    def cumul(q):
        for m in chocs:
            m(q)
    ajouter("Tous ces aléas à la fois", "Cas dur, pour connaître la perte possible", cumul)
    return out


def pris_au_mot(p, F, calculer, v, c, pub, prep):
    """Les résultats annoncés sortent-ils des hypothèses du dossier lui-même ? Avant impôt, avec le financement de l'étude."""
    if not ({"tri", "cash_flow_mensuel"} & set(c)):
        return None
    q = scenarios(p, F, calculer, v, c, pub, prep)[0][2]
    n = len(v["annees"])
    h = min(n, int((c.get("horizon") or {}).get("valeur") or n))
    s = APP.indicateurs(_avant_impot(q, F, calculer), F, calculer)
    bouts = []
    if "tri" in c:
        bouts.append(f"un TRI de {fmt(_annee(s['annees'], h)['tri'], 'pct')} sur {h} ans ({fmt(c['tri']['valeur'], 'pct')} annoncés)")
    if "cash_flow_mensuel" in c:
        bouts.append(f"un cash-flow de {euros(s['cf_an'] / 12)} par mois ({euros(c['cash_flow_mensuel']['valeur'])} annoncés)")
    return ("En reprenant les loyers, les charges et la valorisation du dossier sans les corriger, avec votre financement et avant impôt, "
            f"le calcul donne {' et '.join(bouts)}. Si l'écart persiste, demandez le financement et la méthode utilisés par le vendeur.")


def _seuil(p, F, calculer, mesure, cible):
    """Prix d'achat auquel `mesure` atteint `cible`, apport inchangé. None hors de 20 % à 200 % du prix demandé."""
    prix = p["achat"]["prix"]

    def f(x):
        q = copy.deepcopy(p)
        q["achat"]["prix"] = x
        m = mesure(q)
        return None if m is None else m - cible
    lo, hi = prix * 0.2, prix * 2
    a, b = f(lo), f(hi)
    if a is None or b is None or a < 0 or b > 0:
        return None
    for _ in range(40):
        m = (lo + hi) / 2
        v = f(m)
        if v is None:
            return None
        lo, hi = (m, hi) if v > 0 else (lo, m)
    return round((lo + hi) / 2, -2)


def seuils(p, F, calculer, v, c):
    x = {k: w["valeur"] for k, w in (c or {}).items()}
    prix = p["achat"]["prix"]
    out = []

    def ligne(nom, val, base):
        out.append([nom, euros(val) if val else "hors de portée", pct(val / prix - 1, 0) if val else "—", base])
    net = lambda q: APP.indicateurs(_avant_impot(q, F, calculer), F, calculer)
    if "rendement_net" in x and x["rendement_net"] > 0 and v["noi"] > 0:
        ligne(f"Rendement net annoncé ({fmt(x['rendement_net'], 'pct')}) atteint", round(v["noi"] / x["rendement_net"], -2), "revenu net recalculé ÷ rendement annoncé")
    if "tri" in x:
        h = int(x.get("horizon") or len(v["annees"]))
        ligne(f"TRI annoncé ({fmt(x['tri'], 'pct')}) atteint", _seuil(p, F, calculer, lambda q: _annee(net(q)["annees"], h)["tri"], x["tri"]), "avant impôt, apport inchangé")
    if v["ind"]["emprunt"]:
        ligne("Cash-flow à l'équilibre la première année", _seuil(p, F, calculer, lambda q: net(q)["annees"][0]["cash_flow"], 0), "avant impôt, apport inchangé")
        ligne("Loyers nets couvrant 1,2 fois la dette", _seuil(p, F, calculer, lambda q: _dscr(q, F, calculer), 1.2), "seuil courant des banques, apport inchangé")
    return out


def _dscr(q, F, calculer):
    d = APP.indicateurs(q, F, calculer)["dscr"]
    return 99 if d is None else d


# ── origine des données, pièces à demander, réserves ─────────────────────────
DONNEES = [("bien", "adresse", "Adresse", str), ("bien", "surface", "Surface", lambda x: f"{nombre(x, 1)} m²"), ("achat", "prix", "Prix", euros),
           ("achat", "travaux", "Travaux", euros), ("achat", "frais_notaire", "Frais d'acquisition", euros),
           ("location", "loyer_mensuel_hc", "Loyer mensuel hors charges", euros), ("location", "taxe_fonciere", "Taxe foncière", euros),
           ("location", "charges_copro_non_recup_an", "Charges non récupérables", euros), ("location", "assurance_pno", "Assurance du propriétaire", euros),
           ("location", "vacance_mois", "Vacance", lambda x: f"{nombre(x, 1)} mois par an"), ("location", "impayes_pct", "Impayés", lambda x: pct(x, 1, False)),
           ("location", "entretien_pct", "Entretien", lambda x: pct(x, 1, False) + " du loyer"), ("location", "capex_pct", "Gros travaux (CapEx)", lambda x: pct(x, 1, False) + " du loyer"),
           ("location", "gestion_pct", "Gestion locative", lambda x: pct(x, 1, False)), ("financement", "apport", "Apport", euros),
           ("financement", "taux", "Taux du crédit", lambda x: pct(x, 2, False)), ("financement", "duree_ans", "Durée du crédit", lambda x: f"{nombre(x)} ans"),
           ("fiscalite", "regime", "Régime fiscal", str), ("fiscalite", "tmi", "Tranche d'imposition", lambda x: pct(x, 0, False)),
           ("projection", "horizon", "Durée de détention", lambda x: f"{nombre(x)} ans")]


def origine(prep, p, bloc, cle):
    k = f"{bloc}.{cle}"
    if k in prep["lus"]:
        s = prep["lus"][k] or {}
        return "Dossier" + (f", {_ou(s)}" if _ou(s) else "") + (f" : « {s['citation']} »" if s.get("citation") else "")
    if k in prep["injectes"]:
        return prep["injectes"][k]
    if cle == "taxe_fonciere" and p["location"].get("taxe_fonciere_estimation"):
        return "Estimation, taux communal (DGFiP)"
    if cle in prep["origine"].get(bloc, ()) and p[bloc].get(cle) is not None:
        return "Indiqué par vous" if prep["lus"] else "Saisi, source non précisée"
    return None


def origines(p, v, F, prep):
    H, ind, out = v["H"], v["ind"], []
    defauts = {"vacance_mois": H["vacance_mois"], "impayes_pct": H["impayes_pct"], "entretien_pct": H["entretien_pct_loyer"], "capex_pct": H["capex_pct"],
               "horizon": H.get("horizon", 20), "taux": 0.035, "duree_ans": 20, "tmi": ind["taux_marginal"], "regime": "foncier_micro",
               "frais_notaire": ind["cout_total"] - p["achat"]["prix"] - ind["travaux_avec_imprevus"] - p["achat"].get("meubles", 0)
               - p["achat"].get("frais_agence", 0) - p["financement"].get("frais_dossier_garantie", 0) - ind["frais_mode_achat"]}
    for bloc, cle, lib, f in DONNEES:
        if prep["etranger"] and cle == "tmi":
            continue
        o = origine(prep, p, bloc, cle)
        val = p[bloc].get(cle)
        if val is None:
            val = defauts.get(cle)
            o = "Réglage par défaut" if val is not None else "Absent : compté pour zéro"
        if cle == "regime":
            val = ind["regime"]
        out.append([lib, f(val) if val is not None else "—", o or "Indiqué par vous"])
    return sorted(out, key=lambda x: x[2].startswith("Dossier"))


def pieces(prep, p, pub):
    """Pièces à réclamer au vendeur, selon le type du bien."""
    t, surf = prep["type"], p["bien"].get("surface") or 0
    if prep["etranger"]:
        return ["Baux en cours et relevé des loyers encaissés sur douze mois", "Dernier avis d'impôt foncier local et prochaine réévaluation",
                "Contrat et prime d'assurance du bâtiment", "Contrat de gestion : honoraires, frais de relocation, frais annexes",
                "Rapport d'inspection technique et budget des travaux", "Titre de propriété, charges et servitudes, règlement et budget de la copropriété s'il y en a une",
                "Ventes et loyers comparables, avec leurs sources", "Avis d'un fiscaliste : impôt local, impôt français, convention entre les deux pays"]
    out = ["Baux en cours, avenants et quittances des douze derniers mois", "Dernier avis de taxe foncière", "Diagnostics techniques, dont le DPE",
           "Devis des travaux annoncés, avec le nom de l'entreprise"]
    if t in ("appartement",) + PROFESSIONNELS:
        out.append("Trois derniers procès-verbaux d'assemblée générale, budget et relevé de charges de la copropriété")
    if t == "immeuble":
        out += ["État locatif signé : surface, loyer, date et type de bail, dépôt de garantie et impayés, lot par lot",
                "Décompte des charges de l'immeuble sur trois ans : eau, électricité, ménage, assurance, contrats d'entretien",
                "État de la toiture, de la façade et des réseaux, avec la date des derniers travaux"]
    if t in PROFESSIONNELS:
        out += ["Répartition des charges, des travaux et de la taxe foncière entre bailleur et locataire dans le bail",
                "Date d'échéance, congés ou demandes de renouvellement, clause d'indexation et derniers loyers révisés",
                "Comptes récents du locataire et état des impayés", "Loyers de locaux comparables, pour situer la valeur locative",
                "Position du vendeur sur la TVA : vente, loyers, régularisations"]
    if t == "commerce":
        out.append("Destination autorisée par le bail et par le règlement de copropriété")
    if t == "bureaux" and surf >= 1000:
        out.append("Déclarations liées aux économies d'énergie du tertiaire (locaux de 1 000 m² et plus)")
    return out


def reserve(prep, p, pub, v):
    t, X = prep["type"], p["fiscalite"]
    if prep["etranger"]:
        impot = (f"L'impôt est un taux unique de {pct(X['taux_impot_global'], 1, False)} que vous avez fourni ; aucune règle locale n'a été vérifiée."
                 if X.get("taux_impot_global") else "Aucun impôt n'est compté : tous les résultats sont avant impôt.")
        el = ["Aucune vente comparable : rien ne dit ici si le prix est juste.",
              "Aucune référence de loyer : le loyer du dossier est repris sans vérification.",
              "Taxe foncière, assurance, honoraires et frais d'achat : seuls ceux du dossier sont comptés. "
              "S'ils manquent, ils valent zéro et le résultat est trop favorable.",
              impot,
              "Impôt à payer en France, convention fiscale, règles locatives locales et statut de l'acheteur : non traités.",
              f"Montants en {prep['devise']}, sans effet de change. Une variation du change peut dépasser le rendement annuel.",
              "Loyers, charges et prix supposés stables, sauf si le dossier ou vous-même avez donné une autre hypothèse."]
        intro = (f"Ce bien se trouve hors de France ({p['bien']['pays']}). Renta ne dispose d'aucune donnée publique sur ce marché. "
                 "Cette étude refait les calculs avec les chiffres fournis ; elle ne vérifie ni le prix, ni le loyer.")
        return {"titre": "Réserve : bien situé hors de France", "blocs": [{"type": "texte", "texte": intro}, {"type": "liste", "elements": el}]}
    if t in LOGEMENTS:
        return None
    el = ["Pas de note sur 100 : celle de l'application est réglée pour un logement."]
    if t == "immeuble":
        el += ["Les ventes publiées concernent surtout des appartements vendus à l'unité. Un immeuble se vend en bloc : l'écart avec "
               "leur prix au m² n'est ni une décote ni une bonne affaire.",
               "Loyer d'annonce et loyer de référence, quand ils apparaissent, sont lus pour la surface moyenne d'un lot. Le contrôle se refait lot par lot."]
    else:
        el += ["Aucune vente comparable : les ventes publiées ne donnent ni le loyer, ni le bail, ni la surface pondérée, qui font le prix de ce type de bien.",
               "Aucune référence publique de loyer : la valeur locative vient de vous ou du dossier.",
               "Montants hors taxes. La TVA sur la vente ou les loyers n'est pas traitée.",
               "Prix supposé stable, sauf hypothèse saisie." if "projection.appreciation.ct" in prep["injectes"] else None]
    el.append("Achat en nom propre ou par une société à l'impôt sur le revenu. Une SCI à l'impôt sur les sociétés donne d'autres résultats.")
    return {"titre": "Ce que cette étude ne vérifie pas", "blocs": [{"type": "liste", "elements": [x for x in el if x]}]}


def valeur(p, v, prep):
    """Valeur par le revenu (moteur Expertisia) si un taux est fourni, et prix selon le taux dans tous les cas."""
    prix, noi = p["achat"]["prix"], v["noi"]
    if noi <= 0:
        return None, None
    implicite = noi / prix
    blocs, res = [], {"taux_implicite": round(implicite, 4)}
    taux = VR.taux_fourni(p)
    r = None
    if taux and not prep["etranger"]:
        h = lambda k: p["location"][k] if p["location"].get(k) is not None else v["H"][k]
        q = copy.deepcopy(p)
        if prep["type"] == "immeuble":
            q.setdefault("immeuble", {}).setdefault("vacance_impayes", round((h("vacance_mois") / 12 + h("impayes_pct")) * 100, 2))
        try:
            r = VR.evaluer(q, v["loyer_pot"], v["annees"][0]["charges"])
        except VR.Refus as e:
            raise Refus(str(e))
        val = r["valeurRetenue"]
        res.update(valeur=val, taux=taux, fourchette=[r["fourchetteBas"], r["fourchetteHaut"]])
        src = (p.get(prep["type"]) or {}).get("source_taux")
        val_a = lambda d: VR.evaluer({**q, prep["type"]: {**q[prep["type"]], VR.CLE_TAUX[prep["type"]]: taux + d * 100}},
                                     v["loyer_pot"], v["annees"][0]["charges"])["valeurRetenue"]
        blocs += [{"type": "texte", "texte": f"Avec un taux de capitalisation de {nombre(taux, 2)} % ({'source : ' + src if src else 'fourni par vous, sans source indiquée'}), "
                   f"la méthode par le revenu donne {euros(val)}, contre {euros(prix)} demandés ({pct(prix / val - 1, 0)}). "
                   "Le résultat dépend d'abord de ce taux. C'est un calcul, pas une expertise."},
                  {"type": "liste", "elements": [x.replace("saisi par l'expert", "fourni") for x in r["detailCap"] + r["detailComp"]]}]
        if prep["type"] == "commerce" and not (p.get("commerce") or {}).get("zones"):
            blocs.append({"type": "texte", "texte": "Surfaces par zone non fournies : toute la surface est comptée en première zone, ce qui surestime la valeur locative."})
    base = taux / 100 if taux else implicite
    au_taux = val_a if r else (lambda d: noi / (base + d))
    lignes = [[pct(base + d, 2, False) + (" (fourni)" if taux and not d else " (prix demandé)" if not d else ""), euros(au_taux(d)), pct(au_taux(d) / prix - 1, 0)] for d in (-0.005, 0, 0.005, 0.01) if base + d > 0]
    blocs.append({"type": "tableau", "colonnes": ["Taux de capitalisation", "Prix correspondant", "Écart au prix demandé"], "lignes": lignes,
                  "note": (f"Même méthode, taux seul modifié. Au prix demandé, le revenu net recalculé ({euros(noi)} par an) représente {pct(implicite, 2, False)} du prix."
                           if r else f"Revenu net recalculé de {euros(noi)} par an ÷ taux. Au prix demandé, le taux ressort à {pct(implicite, 2, False)}.")
                          + ("" if taux else " Aucun taux de marché n'est fourni : comparez ce chiffre à des ventes récentes de biens similaires.")})
    return {"titre": "Valeur par le revenu" if r else "Le prix selon le taux de capitalisation", "blocs": blocs}, res


# ── assemblage ───────────────────────────────────────────────────────────────
def analyser(p, F, calculer, ind, annees, H, pub, marche, prep):
    dv = p.get("dossier_vendeur")
    if prep["noter"] and dv is None:
        return {"sections": {}, "resultat": {}}
    v = APP.indicateurs(p, F, calculer)
    vb = APP.indicateurs(_avant_impot(p, F, calculer), F, calculer)
    secs, res, c = {}, {}, None
    r = reserve(prep, p, pub, v)
    if r:
        secs["reserve"] = r
        res["reserve"] = [e for b in r["blocs"] for e in b.get("elements", [])]
    if dv is not None:
        c, lignes, brut = comparer(p, F, calculer, v, vb, marche, pub, prep)
        blocs = []
        if lignes:
            fav = sum("plus favorable" in x["lecture"] for x in brut)
            blocs.append({"type": "texte", "texte": ("Un chiffre du dossier a été refait" if len(lignes) == 1 else f"{len(lignes)} chiffres du dossier ont été refaits") + " avec les hypothèses de l'étude. "
                          + (f"{fav} sont plus favorables dans le dossier que dans le recalcul." if fav > 1 else
                             "Un seul est plus favorable dans le dossier que dans le recalcul." if fav else "Aucun n'est plus favorable dans le dossier que dans le recalcul.")
                          + " Un écart ne prouve pas une erreur : il montre une hypothèse à faire justifier."})
            blocs.append({"type": "tableau", "colonnes": ["Indicateur", "Selon le dossier", "Recalcul", "Écart", "Lecture"], "lignes": lignes,
                          "largeurs": [0.2, 0.2, 0.14, 0.11, 0.35]})
        else:
            blocs.append({"type": "texte", "texte": "Le dossier n'annonce aucun chiffre à comparer (rendement, revenu net, cash-flow, TRI)."})
        mot = pris_au_mot(p, F, calculer, v, c, pub, prep)
        if mot:
            blocs.append({"type": "texte", "texte": mot})
        interne = coherence_interne(c, p)
        if interne:
            blocs.append({"type": "tableau", "titre": "Le dossier vérifié avec ses propres chiffres",
                          "colonnes": ["Chiffre annoncé", "Calcul", "Dossier", "Résultat", "Vérification"], "lignes": interne})
        inc = dv.get("charges_incluses")
        if inc is None:
            blocs.append({"type": "texte", "texte": "Le dossier ne détaille pas ses charges : demandez ce que comprend le revenu net annoncé."})
        else:
            abs_ = postes_absents(p, v, inc)
            if abs_:
                an = sum(m for k, m in abs_ if k != "frais_acquisition")
                blocs.append({"type": "tableau", "titre": "Postes que le dossier ne compte pas", "colonnes": ["Poste", "Montant retenu"],
                              "lignes": [[POSTES[k], euros(m) + ("" if k == "frais_acquisition" else " par an")] for k, m in abs_],
                              "note": f"Hors frais d'acquisition, ces postes pèsent {euros(an)} par an."})
                res["postes_absents"] = {k: round(m) for k, m in abs_}
        secs["comparaison"] = {"titre": "Ce que dit le dossier, ce que donne le calcul", "blocs": blocs}
        res["comparaison"] = brut
    # scénarios
    lignes, brut = [], []
    for nom, quoi, q in scenarios(p, F, calculer, v, c, pub, prep):
        s = APP.indicateurs(q, F, calculer)
        lignes.append([nom, euros(s["loyer_pot"]), euros(s["noi"]), euros(s["cf_an"] / 12), nombre(s["dscr"], 2) if s["dscr"] is not None else "—",
                       pct(s["tri"], 1, False) if s["tri"] is not None else "—", euros(s["annees"][-1]["gain_net"])])
        brut.append({"nom": nom, "hypothese": quoi, "loyer_annuel": round(s["loyer_pot"]), "noi": round(s["noi"]), "cash_flow_mensuel": round(s["cf_an"] / 12),
                     "dscr": round(s["dscr"], 2) if s["dscr"] is not None else None, "tri": s["tri"], "gain_net": s["annees"][-1]["gain_net"]})
    apres = "avant impôt" if prep["etranger"] and not p["fiscalite"].get("taux_impot_global") else "après impôt"
    blocs = [{"type": "texte", "texte": "Un aléa à la fois, puis tous ensemble. Ces scénarios mesurent la sensibilité du projet ; ils ne disent pas lequel est probable."},
             {"type": "tableau", "colonnes": ["Scénario", "Loyer annuel", "Revenu net", "Cash-flow / mois", "DSCR", "TRI", "Gain net"], "lignes": lignes,
              "brut": [[x[k] for k in ("nom", "loyer_annuel", "noi", "cash_flow_mensuel", "dscr", "tri", "gain_net")] for x in brut],
              "note": f"Loyer, revenu net, cash-flow et DSCR : année 1. TRI et gain net : revente en année {len(annees)}, {apres}. "
                      "Un départ de locataire plus tardif ne se voit donc que dans le TRI et le gain net."},
             {"type": "liste", "titre": "Ce qui change dans chaque scénario", "elements": [f"{x['nom']} : {x['hypothese']}." for x in brut if x["nom"] != "Calcul principal"]}]
    s = seuils(p, F, calculer, v, c)
    if s:
        blocs.append({"type": "tableau", "titre": "À quel prix d'achat les comptes changent", "colonnes": ["Résultat visé", "Prix d'achat", "Écart au prix demandé", "Calcul"], "lignes": s,
                      "note": "Repères de calcul, pas une valeur du bien ni un conseil d'offre."})
    secs["scenariosDossier"] = {"titre": "Les scénarios à regarder", "blocs": blocs}
    res["scenarios"] = brut
    if prep["type"] not in LOGEMENTS or prep["etranger"]:
        sec, val = valeur(p, v, prep)
        if sec:
            secs["valeurRevenu"] = sec
            res["valeur_revenu"] = val
    if p["location"].get("lots"):
        secs["etatLocatif"] = etat_locatif(p["location"]["lots"])
    # ce que le dossier ne disait pas
    if dv is not None:
        o = origines(p, v, F, prep)
        blocs = [{"type": "tableau", "titre": "D'où vient chaque donnée", "colonnes": ["Donnée", "Valeur retenue", "Origine"], "lignes": o, "largeurs": [0.27, 0.23, 0.5]}]
        if pub:
            from immo_commun import donnees as DP
            blocs += [dict(b, titre="Ce que les données publiques ajoutent") for b in DP.rubrique(pub)["blocs"]]
        secs["apports"] = {"titre": "Ce qui manquait dans le dossier", "blocs": blocs}
        res["origines"] = o
    secs["pieces"] = {"titre": "Pièces à demander au vendeur", "blocs": [{"type": "liste", "elements": pieces(prep, p, pub)}]}
    return {"sections": secs, "resultat": res}


def generique(secs):
    """Mêmes sections pour l'Excel et la mise en page du modèle : les titres de blocs y deviennent des textes, et une
    liste placée à côté d'un tableau devient une suite de textes (l'Excel n'y écrit que les textes et les tableaux)."""
    out = {}
    for k, s in secs.items():
        tab = any(b["type"] == "tableau" for b in s["blocs"])
        blocs = []
        for b in s["blocs"]:
            if b.get("titre"):
                blocs.append({"type": "texte", "texte": b["titre"]})
            if b["type"] == "liste" and tab:
                blocs += [{"type": "texte", "texte": f"– {x}"} for x in b["elements"]]
            else:
                blocs.append({x: y for x, y in b.items() if x != "titre"})
            if b["type"] == "tableau" and b.get("note") and tab:
                blocs[-1] = {x: y for x, y in blocs[-1].items() if x != "note"}
                blocs.append({"type": "texte", "texte": b["note"]})
        out[k] = {"titre": s["titre"], "blocs": blocs}
    return out


def etat_locatif(lots):
    lignes = []
    for i, x in enumerate(lots, 1):
        ok, s, l_ = _occupe(x), x.get("surface"), x.get("loyer_mensuel")
        lignes.append([str(x.get("nom") or f"Lot {i}"), f"{nombre(s, 1)} m²" if s else "—", (euros(l_) if l_ else "—") if ok else "vacant",
                       f"{nombre(l_ / s, 1)} €/m²" if ok and l_ and s else "—",
                       euros(x["loyer_marche_mensuel"]) if x.get("loyer_marche_mensuel") else "—",
                       str(x.get("echeance") or (f"{nombre(x['annees_restantes'], 1)} ans" if x.get("annees_restantes") is not None else "—"))])
    return {"titre": "État locatif", "blocs": [{"type": "tableau", "colonnes": ["Lot", "Surface", "Loyer mensuel", "Loyer au m²", "Loyer à la relocation", "Échéance du bail"],
                                                 "lignes": lignes, "note": "Loyers hors charges. Le loyer à la relocation est celui du dossier ou le vôtre, il n'est pas vérifié."}]}
