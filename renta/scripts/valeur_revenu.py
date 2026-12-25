"""Valeur par le revenu d'un immeuble, de bureaux ou de murs de commerce, avec le moteur d'Expertisia.

Le moteur capitalise un revenu avec un taux. Ce taux vient de l'utilisateur ou de ses références : le skill
n'en propose jamais. Sans taux, seul le taux implicite du prix demandé (NOI / prix) est affiché, avec le prix
qui correspondrait à des taux voisins.
"""
import json
import os

from moteur_app import autres_biens as MOTEUR
from moteur_app.js import js_str, parse_float, vrai

with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "moteur_app", "SOURCE.json"), encoding="utf-8") as _f:
    FORMULAIRE = json.load(_f)["formulaire"]

# Clés du projet → champs du formulaire de l'application (mêmes clés que les dossiers du skill Expertisia).
# Taux et pourcentages en %, loyers annuels, durées en années ou en mois selon le libellé.
CHAMPS = {
    "commerce": {"format": "expCoFormat", "valeur_locative_m2": "expCoPrixZ1", "taux": "expCoTaux", "occupation": "expCoOccupation",
                 "secteur": "expCoSecteur", "vacance_mois": "expCoVacance", "droit_entree": "expCoDroitEntree", "loyer": "expCoLoyer",
                 "annees": "expCoAnnees", "indexation": "expCoIlc", "actualisation": "expCoActu",
                 "deplafonnement": "expCoDeplafonnement", "etalement": "expCoLissage", "travaux": "expCoTravaux",
                 "prix_murs_m2": "expCoPrixMurs", "chiffre_affaires": "expCoCA", "destination": "expCoDestination",
                 "echeance": "expCoEcheance"},
    "bureaux": {"loyer_m2": "expBuLoyerM2", "parkings": "expBuParkings", "loyer_parking": "expBuLoyerPark", "taux": "expBuTaux",
                "base_taux": "expBuTauxBase", "droits": "expBuDroits", "occupation": "expBuOccupation", "loyer": "expBuLoyer",
                "annees": "expBuAnnees", "actualisation": "expBuActu", "vacance_mois": "expBuVacance",
                "franchise_mois": "expBuFranchise", "franchise_restante_mois": "expBuFranchiseRest", "indexation": "expBuIlat",
                "travaux": "expBuTravaux", "prix_m2": "expBuPrixM2"},
    "immeuble": {"loyers_en_place": "expImLoyers", "loyers_vacants": "expImLoyersVacants", "vacance_impayes": "expImVacance",
                 "charges_non_recuperables": "expImCharges", "taux_capitalisation": "expImTaux", "travaux": "expImTravaux",
                 "prix_bloc_m2": "expImPrixBloc", "lots": "expImLots"},
    "decoupe": {"prix_lot_m2": "expImPrixLot", "part_occupee": "expImPartOccupee", "decote_occupation": "expImDecoteOcc",
                "frais": "expImFraisDecoupe"},
    "dcf": {"mode": "expDcfMode", "duree": "expDcfDuree", "taux_actualisation": "expDcfTaux", "taux_sortie": "expDcfSortie",
            "croissance": "expDcfCroissance", "frais_cession": "expDcfFrais", "provision_travaux": "expDcfCapex",
            "vacance_relocation_mois": "expDcfVacance"},
}
ZONES_COMMERCE = {
    "boutique": {"angle": "Angle", "z1": "Z1", "z2": "Z2", "z3": "Z3", "z4": "Z4", "annexes_rdc": "AnnRdc", "sous_sol_vente": "SsVente",
                 "sous_sol_annexes": "SsAnn", "etage1_vente": "Et1Vente", "etage1_annexes": "Et1Ann", "etage2": "Et2"},
    "moyenne": {"rdc_vente": "MsRdc", "rdc_annexes": "MsRdcAnn", "techniques": "MsTech", "sous_sol_vente": "MsSs",
                "etage1_vente": "MsEt1", "mezzanine": "MsMezz", "etage2_vente": "MsEt2", "etage3_vente": "MsEt3",
                "annexes_etages": "MsAnn"},
    "grand": {"vente": "GmVente", "annexes": "GmAnn"},
    "centre": {"rdc": "CcRdc", "etage1_mail": "CcEt1Mail", "etage1_boutique": "CcEt1Bout", "mezzanine": "CcMezz"},
    "retail": {"rdc": "RpRdc", "etage1_vente": "RpEt1", "mezzanine_vente": "RpMezzV", "mezzanine_reserves": "RpMezzR",
               "annexes": "RpAnn", "ext_couverte": "RpExtCouv", "ext_decouverte": "RpExtDec", "reserves_decouvertes": "RpResDec"},
    "entrepot": {"stockage": "EnStock", "bureaux": "EnBur", "sociaux": "EnSoc", "mezzanine": "EnMezz", "techniques": "EnTech"},
    "activite": {"production": "AcProd", "bureaux": "AcBur", "etage": "AcEt", "reserves": "AcRes", "techniques": "AcTech"},
}
SURFACE = {"bureaux": "expBuSurface", "immeuble": "expImSurface"}
BASE_TAUX = {"acte_en_main": "aem", "aem": "aem", "hors_droits": "hd", "hd": "hd"}
CLE_TAUX = {"immeuble": "taux_capitalisation", "commerce": "taux", "bureaux": "taux"}


class Refus(ValueError):
    """Donnée manquante ou inconnue : le message s'affiche tel quel."""


class Ctx:
    """Lecture des champs comme getExpVal / getExpSel dans l'application."""

    def __init__(self, f):
        self.f = f

    def val(self, i):
        v = self.f.get(i)
        if v == "" or v is None:
            return 0.0
        x = parse_float(v)
        return x if vrai(x) else 0.0

    def sel(self, i):
        v = self.f.get(i)
        return "" if v is None else (v if isinstance(v, str) else js_str(v))


def _poser(f, bloc, champs, nom):
    for k, v in (bloc or {}).items():
        if k in ("zones", "decoupe", "source_taux", "loyer_marche_source"):
            continue
        if k not in champs:
            raise Refus(f"{nom}.{k} : champ inconnu (champs : {', '.join(champs)})")
        if k == "base_taux":
            v = BASE_TAUX.get(v, v)
        if isinstance(v, bool):
            v = "oui" if v else "non"
        f[champs[k]] = v if isinstance(v, str) else js_str(v)


def taux_fourni(p):
    t = (p.get("bien") or {}).get("type")
    return (p.get(t) or {}).get(CLE_TAUX.get(t, "")) or None


def loyer_marche_an(p):
    """Loyer de marché annuel des bureaux ou des murs, d'après les références de l'utilisateur ; None sinon."""
    t = p["bien"].get("type")
    b = p.get(t) or {}
    if t == "bureaux" and b.get("loyer_m2") and p["bien"].get("surface"):
        return b["loyer_m2"] * p["bien"]["surface"] + (b.get("parkings") or 0) * (b.get("loyer_parking") or 0)
    if t == "commerce" and b.get("valeur_locative_m2"):
        ctx = Ctx(formulaire(p, None, None))
        lignes = MOTEUR._grilles(ctx.val)[ctx.sel("expCoFormat") or "boutique"]
        pond = sum(s * (c if c > 0 else mn) for _l, s, c, mn, _mx in lignes if s > 0)
        return b["valeur_locative_m2"] * pond or None
    return None


def formulaire(p, loyer_an, charges_an):
    """Projet Renta → champs de l'application. Loyer et charges viennent du calcul locatif s'ils manquent."""
    b = p["bien"]
    t = b["type"]
    bloc = p.get(t) or {}
    f = dict(FORMULAIRE, expBienType=t)
    _poser(f, bloc, CHAMPS[t], t)
    _poser(f, bloc.get("decoupe"), CHAMPS["decoupe"], "decoupe")
    _poser(f, p.get("dcf"), CHAMPS["dcf"], "dcf")
    if t in SURFACE and b.get("surface"):
        f[SURFACE[t]] = js_str(b["surface"])
    L = p.get("location") or {}
    if t == "immeuble":
        lots = L.get("lots") or []
        if lots and "lots" not in bloc:
            f["expImLots"] = js_str(len(lots))
        if "loyers_en_place" not in bloc and loyer_an:
            f["expImLoyers"] = js_str(loyer_an)
        if "charges_non_recuperables" not in bloc and charges_an:
            f["expImCharges"] = js_str(charges_an)
    else:
        px = "expCo" if t == "commerce" else "expBu"
        if "occupation" not in bloc:
            f[px + "Occupation"] = "occupe"
        if "loyer" not in bloc and loyer_an:
            f[px + "Loyer"] = js_str(loyer_an)
    if t == "commerce":
        fmt_ = f.get("expCoFormat") or "boutique"
        zones = bloc.get("zones")
        if not zones and b.get("surface") and fmt_ == "boutique":
            zones = {"z1": b["surface"]}      # sans détail des zones, tout compte en première zone (dit au rapport)
        for zk, z in (zones or {}).items():
            pz = ZONES_COMMERCE.get(fmt_, {}).get(zk)
            if pz is None:
                raise Refus(f"commerce.zones.{zk} : zone inconnue pour le format « {fmt_} » "
                            f"(zones : {', '.join(ZONES_COMMERCE.get(fmt_, {}))})")
            z = z if isinstance(z, dict) else {"surface": z}
            f[f"expCo{pz}Surf"] = js_str(z.get("surface") or 0)
            if z.get("coef") is not None:
                f[f"expCo{pz}Coef"] = js_str(z["coef"])
    return f


def evaluer(p, loyer_an, charges_an):
    """Résultat du moteur, ou None si aucun taux n'est fourni."""
    if not taux_fourni(p):
        return None
    r = MOTEUR.dispatcher(Ctx(formulaire(p, loyer_an, charges_an)))
    if r.get("error"):
        raise Refus(r["message"])
    return r
