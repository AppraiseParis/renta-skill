"""Étiquette DPE recalculée au facteur électrique de 2027, et calendrier d'interdiction de louer (renta.immo 1.55.0).

Port à l'identique du bloc « dpe-reclassement » de l'application (JS : dpeReclasser, dpeRisqueCalendrier,
dpeReclasseTexte, _dpeElecAdeme). Le facteur qui convertit l'électricité en énergie primaire passe de 2,3 à 1,9
(1er janvier 2026, arrêté du 13 août 2025) puis à 1,7 (1er janvier 2027, arrêté du 19 août 2026) : un logement
chauffé à l'électricité peut gagner une classe sans travaux. Seule la part électrique de l'énergie primaire bouge ;
les émissions ne changent pas. Quand une information manque, la classe la plus défavorable est retenue. C'est une
estimation : l'étiquette qui fait foi est celle de l'attestation gratuite de l'ADEME.

Calendrier (loi n° 89-462, art. 6 ; loi n° 2021-1104) : G 2025, F 2028, E 2034, France hexagonale. Non gérés, comme
dans l'application : l'outre-mer et les seuils relevés au-dessus de 800 m d'altitude.
"""
import datetime as dt
import math

ECHEANCES = {"G": 2025, "F": 2028, "E": 2034}
LETTRES = "ABCDEFG"
ENERGIES = ("elec", "elec_mixte", "autre")
FACTEURS = [("2021-07-01", 2.3, "arrêté du 31 mars 2021 (méthode 3CL-DPE 2021)"),
            ("2026-01-01", 1.9, "arrêté du 13 août 2025"),
            ("2027-01-01", 1.7, "arrêté du 19 août 2026 (JO du 26 août 2026)")]
# Annexe 1 de l'arrêté du 25 mars 2024 : [CEP_a, EGES_a, … CEP_f, EGES_f] par surface de référence (m²).
SEUILS = {
    8: [146, 11, 186, 16, 386, 44, 505, 68, 622, 90, 739, 122],
    9: [134, 11, 174, 16, 355, 42, 464, 65, 574, 87, 685, 118],
    10: [124, 10, 164, 15, 329, 40, 428, 62, 533, 84, 640, 115],
    11: [117, 10, 157, 15, 311, 39, 403, 61, 503, 82, 607, 113],
    12: [112, 9, 152, 14, 296, 38, 381, 59, 478, 81, 578, 111],
    13: [108, 9, 148, 14, 283, 37, 363, 58, 456, 79, 554, 110],
    14: [104, 9, 144, 14, 273, 37, 348, 58, 437, 78, 532, 108],
    15: [100, 8, 140, 13, 263, 36, 333, 56, 421, 76, 514, 107],
    16: [97, 8, 137, 13, 255, 35, 325, 55, 412, 76, 504, 106],
    17: [95, 8, 135, 13, 248, 35, 318, 55, 404, 75, 496, 105],
    18: [92, 8, 132, 13, 241, 34, 311, 54, 397, 75, 489, 105],
    19: [90, 8, 130, 13, 235, 34, 305, 54, 390, 74, 482, 105],
    20: [88, 8, 128, 13, 230, 34, 300, 54, 385, 74, 476, 104],
    21: [87, 8, 127, 13, 225, 33, 295, 53, 380, 74, 471, 104],
    22: [85, 7, 125, 12, 221, 33, 291, 53, 375, 73, 466, 103],
    23: [84, 7, 124, 12, 217, 33, 287, 53, 371, 73, 462, 103],
    24: [82, 7, 122, 12, 214, 33, 284, 53, 367, 73, 458, 103],
    25: [81, 7, 121, 12, 210, 32, 280, 52, 363, 73, 454, 103],
    26: [80, 7, 120, 12, 207, 32, 277, 52, 360, 72, 451, 103],
    27: [79, 7, 119, 12, 204, 32, 274, 52, 357, 72, 447, 102],
    28: [78, 7, 118, 12, 202, 32, 272, 52, 354, 72, 444, 102],
    29: [77, 7, 117, 12, 199, 32, 269, 52, 351, 72, 442, 102],
    30: [76, 7, 116, 12, 197, 32, 267, 52, 349, 72, 439, 102],
    31: [76, 7, 116, 12, 195, 31, 265, 51, 346, 72, 437, 102],
    32: [75, 7, 115, 12, 193, 31, 263, 51, 344, 71, 434, 101],
    33: [74, 7, 114, 12, 191, 31, 261, 51, 342, 71, 432, 101],
    34: [74, 7, 114, 12, 189, 31, 259, 51, 340, 71, 430, 101],
    35: [73, 7, 113, 12, 188, 31, 258, 51, 338, 71, 428, 101],
    36: [72, 7, 112, 12, 186, 31, 256, 51, 337, 71, 427, 101],
    37: [72, 7, 112, 12, 185, 31, 255, 51, 335, 71, 425, 101],
    38: [71, 7, 111, 12, 183, 31, 253, 51, 333, 71, 423, 101],
    39: [71, 7, 111, 12, 182, 31, 252, 51, 332, 71, 422, 101],
    40: [70, 6, 110, 11, 180, 30, 250, 50, 330, 70, 420, 100],
}


def _arrondi(x):          # Math.round de l'application
    return math.floor(x + 0.5)


def facteur_a_la_date(jour):
    """(date d'effet, facteur, texte) applicable à une date AAAA-MM-JJ ; None avant le DPE de juillet 2021."""
    return next((f for f in reversed(FACTEURS) if str(jour)[:10] >= f[0]), None)


def facteur_connu(c):
    return next((f[1] for f in FACTEURS if c and abs(f[1] - c) <= 0.05), None)


def seuils(surface):
    s = surface or 0
    if s <= 0 or s >= 40:
        ligne = SEUILS[40]          # surface inconnue : les seuils les plus sévères
    elif s <= 8:
        ligne = SEUILS[8]
    else:
        bas, haut = math.floor(s), math.ceil(s)
        ligne = [x + (y - x) * (s - bas) for x, y in zip(SEUILS[bas], SEUILS[haut])]
    return ligne[0::2], ligne[1::2]


def _indicateur(val, bornes):
    x = math.floor(val)
    return next((LETTRES[i] for i, b in enumerate(bornes) if x < b), "G")


def classe(cep, eges, surface):
    """Double seuil : la plus défavorable des deux étiquettes, énergie et climat."""
    if cep is None or cep < 0:
        return None
    b_cep, b_eges = seuils(surface)
    ce = _indicateur(cep, b_cep)
    return ce if eges is None or eges < 0 else max(ce, _indicateur(eges, b_eges))


def reclasser(classe_dpe, energie=None, coef_base=None, coef_cible=None, cep=None, eges=None, surface=None, part_elec=None):
    o = str(classe_dpe or "").upper()
    r = {"applicable": False, "raison": "", "classe_origine": o or None, "classe": o or None, "classe_min": o or None, "certain": True,
         "cep": None, "cep_recalcule": None, "part_elec": None, "coef_base": coef_base, "coef_cible": coef_cible, "methode": None, "alertes": []}
    if len(o) != 1 or o not in LETTRES:
        return {**r, "raison": "classe DPE inconnue"}
    if energie not in ("elec", "elec_mixte"):
        return {**r, "raison": "logement non chauffé à l'électricité" if energie == "autre" else "énergie de chauffage non renseignée"}
    if not coef_base or not coef_cible:
        return {**r, "raison": "date d'établissement du DPE non renseignée"}
    if coef_base <= coef_cible:
        return {**r, "raison": "DPE déjà établi au coefficient en vigueur"}
    connue = part_elec is not None and part_elec >= 0
    part = min(1, part_elec) if connue else 1
    f = 1 - part * (1 - coef_cible / coef_base)
    cep = cep if cep is not None and cep > 0 else None
    eges = eges if eges is not None and eges >= 0 else None
    r.update(applicable=True, part_elec=part if connue else None)
    if cep is not None and classe(cep, eges, surface) == o:
        r.update(methode="valeurs", cep=cep, cep_recalcule=_arrondi(cep * f * 10) / 10)
        meilleure = retenue = classe(cep * f, eges, surface)
    else:
        if cep is not None:
            r["alertes"].append(f"Les valeurs saisies ({_arrondi(cep)} kWh/m²/an" + (f", {_arrondi(eges)} kg CO₂/m²/an" if eges is not None else "")
                                + f") ne donnent pas la classe {o} avec les seuils nationaux (altitude, surface ou saisie) : recalcul sur la plage de la classe.")
        r["methode"] = "plage"
        b, i = seuils(surface)[0], LETTRES.index(o)
        meilleure = classe((b[i - 1] if i else 0) * f, None, surface)
        retenue = "G" if i == 6 else classe(b[i] * f - 1e-9, None, surface)
    if energie == "elec_mixte" and not connue:
        r["alertes"].append("Part électrique de la consommation inconnue (eau chaude d'une autre énergie) : la classe d'origine est retenue, "
                            "l'amélioration indiquée est un maximum.")
        retenue = o
    retenue = min(retenue, o)          # une baisse du facteur ne dégrade jamais l'étiquette
    meilleure = min(meilleure, retenue)
    return {**r, "classe": retenue, "classe_min": meilleure, "certain": retenue == meilleure}


def calendrier(classe_dpe, annee, horizon):
    e = ECHEANCES.get(classe_dpe)
    if not e:
        return {"risque": None, "echeance": None}
    return {"risque": "interdit_now" if e <= annee else "interdit_during" if e - annee < horizon else "ok_during_horizon", "echeance": e}


def details_ademe(t):
    """Énergie, facteur et valeurs d'une ligne de la base ADEME.

    La base republie les DPE au facteur du jour : la date d'établissement ne dit pas le facteur. On le déduit des
    chiffres (les autres énergies comptent 1) : (énergie primaire − finale non électrique) ÷ finale électrique."""
    n = lambda k: float(t.get(k) or 0)
    ef, ep = n("conso_5_usages_ef"), n("conso_5_usages_ep")
    elec = sum(n(f"conso_5_usages_ef_energie_n{i}") for i in (1, 2, 3) if t.get(f"type_energie_n{i}") == "Électricité")
    chauffage, part_ef, part, base = t.get("type_energie_principale_chauffage"), None, None, None
    if ef > 0 and ep > 0:
        part_ef = elec / ef if elec > 0 else 0
        part = 0 if elec <= 0 else None
        if elec > 0:
            base = facteur_connu((ep - (ef - elec)) / elec)
            part = min(1, elec * base / ep) if base else None
    energie = None
    if part_ef is not None and part_ef >= 0.999:
        energie = "elec"
    elif part_ef is not None or chauffage:
        energie = "elec_mixte" if chauffage == "Électricité" else "autre"
    v = lambda k: _arrondi(float(t[k])) if t.get(k) is not None else None
    return {"dpe_energie": energie, "dpe_base": base, "dpe_cep": v("conso_5_usages_par_m2_ep"), "dpe_eges": v("emission_ges_5_usages_par_m2"),
            "dpe_part_elec": _arrondi(part * 100) / 100 if part is not None and energie != "autre" else None}


CHAMPS_ADEME = ("conso_5_usages_par_m2_ep,emission_ges_5_usages_par_m2,conso_5_usages_ep,conso_5_usages_ef,type_energie_principale_chauffage,"
                "type_energie_n1,conso_5_usages_ef_energie_n1,type_energie_n2,conso_5_usages_ef_energie_n2,type_energie_n3,conso_5_usages_ef_energie_n3")
CHAMPS = ("dpe_energie", "dpe_base", "dpe_cep", "dpe_eges", "dpe_part_elec")


def completer(pub):
    """Ajoute au DPE trouvé dans la base ADEME ce qu'il faut pour le reclasser. Sans réponse : aucun recalcul."""
    import urllib.parse
    from immo_commun import donnees as DP
    d = pub.get("dpe") or {}
    numero = (d.get("detail") or {}).get("numero")
    if d.get("etat") != "ok" or not numero:
        return
    try:
        res = DP._get(DP.DPE_API + urllib.parse.urlencode({"size": 1, "qs": f'numero_dpe:"{numero}"', "select": CHAMPS_ADEME})).get("results")
        if res:
            d["detail"]["reclassement"] = details_ademe(res[0])
    except (OSError, ValueError, TypeError, AttributeError):
        pass


def verifier(b):
    """Message d'erreur si une saisie est irrecevable, sinon None. Part électrique et énergie : jamais devinées."""
    if b.get("dpe") and (len(str(b["dpe"])) != 1 or str(b["dpe"]).upper() not in LETTRES):
        return f"bien.dpe : classe « {b['dpe']} » inconnue (A à G)"
    if b.get("dpe_energie") and b["dpe_energie"] not in ENERGIES:
        return f"bien.dpe_energie : « {b['dpe_energie']} » inconnu (admis : {', '.join(ENERGIES)})"
    if b.get("dpe_base") is not None and b["dpe_base"] not in [f[1] for f in FACTEURS]:
        return "bien.dpe_base : 2.3 (DPE d'avant 2026 sans attestation), 1.9 (2026 ou attestation 2026) ou 1.7 (à partir de 2027)"
    for k in ("dpe_cep", "dpe_eges", "dpe_part_elec"):
        x = b.get(k)
        if x is not None and (isinstance(x, bool) or not isinstance(x, (int, float)) or x < 0 or (k == "dpe_part_elec" and x > 1)):
            return f"bien.{k} : nombre positif attendu" + (", en décimal (0.6 pour 60 %)" if k == "dpe_part_elec" else "")
    return None


def etat(b, pub, horizon, jour=None):
    """La classe du document, celle du calendrier (recalculée quand c'est possible) et le risque sur la détention.

    La classe saisie prime ; celle de la base ADEME sert à défaut, avec ses valeurs. Celles-ci ne décrivent pas un
    logement dont l'utilisateur a donné lui-même la classe : dans ce cas, seules ses saisies comptent."""
    jour = str(jour or dt.date.today())[:10]
    d = (pub or {}).get("dpe") or {}
    publie = d.get("valeur") if d.get("etat") == "ok" else None
    doc = str(b.get("dpe") or publie or "").upper() or None
    x = dict((d.get("detail") or {}).get("reclassement") or {}) if publie and not b.get("dpe") else {}
    x.update({k: b[k] for k in CHAMPS if b.get(k) is not None})
    args = {"energie": x.get("dpe_energie"), "coef_base": x.get("dpe_base"), "cep": x.get("dpe_cep"), "eges": x.get("dpe_eges"),
            "part_elec": x.get("dpe_part_elec"), "surface": b.get("surface")}
    cible, auj = FACTEURS[-1], facteur_a_la_date(jour)
    r = reclasser(doc, coef_cible=cible[1], **args)
    r["aujourdhui"] = reclasser(doc, coef_cible=auj[1], **args) if auj and auj[1] != cible[1] else None
    cal, annee = r["classe"] if r["applicable"] else doc, int(jour[:4])
    return {"classe": doc, "classe_calendrier": cal, "libelle": f"{cal} (recalculé, DPE {doc})" if cal != doc else doc, "recalcule": cal != doc,
            **calendrier(cal, annee, horizon), "risque_sans_recalcul": calendrier(doc, annee, horizon)["risque"], "reclassement": r, "annee": annee}


def texte(r):
    """La règle, la source, et le fait que c'est une estimation."""
    if not r["applicable"]:
        return ""
    vir = lambda c: str(c).replace(".", ",")
    mieux = f" (jusqu'à {r['classe_min']} au mieux)" if r["classe_min"] != r["classe"] else ""
    tete = (f"Classe inchangée après recalcul : {r['classe']}{mieux}" if r["classe"] == r["classe_origine"]
            else f"Classe recalculée : {r['classe']}{mieux} au lieu de {r['classe_origine']}")
    val = (f" ; {_arrondi(r['cep'])} → {_arrondi(r['cep_recalcule'])} kWh/m²/an d'énergie primaire" if r["methode"] == "valeurs"
           else " ; recalcul sur la plage de la classe, faute de consommation saisie")
    part = f" ; part électrique {_arrondi(r['part_elec'] * 100)} %" if r["part_elec"] is not None else ""
    date = "/".join(reversed(FACTEURS[-1][0].split("-")))
    return (f"{tete} (facteur électrique {vir(r['coef_base'])} → {vir(r['coef_cible'])} au {date}, {FACTEURS[-1][2]}{val}{part}). Estimation : le DPE "
            "n'est pas refait, seule la part électrique de l'énergie primaire est recalculée ; l'étiquette opposable est celle de l'attestation "
            "ADEME, gratuite sur l'Observatoire DPE-Audit.")


def phrase_calendrier(e):
    """Écrite seulement quand le recalcul change la conclusion du calendrier (syntheseDashboard)."""
    if not e["recalcule"] or e["risque_sans_recalcul"] == e["risque"]:
        return None
    a = e["reclassement"]["aujourdhui"]
    encore = (f" Jusqu'au 31 décembre 2026, la classe au facteur 1,9 ({a['classe']}) reste interdite : la location ne redevient possible qu'au "
              "1ᵉʳ janvier 2027, sur attestation." if a and a["applicable"] and a["classe"] != e["classe_calendrier"]
              and ECHEANCES.get(a["classe"], 9999) <= e["annee"] else "")
    suite = (f", interdite seulement au 1ᵉʳ janvier {e['echeance']}" if e["risque"] == "interdit_during" else "" if e["risque"] == "interdit_now"
             else ", hors interdiction pendant la détention : les travaux de mise en conformité ne sont plus imposés par le calendrier")
    return ("<strong>DPE recalculé au facteur électrique 1,7</strong> (arrêté du 19 août 2026, en vigueur au 1ᵉʳ janvier 2027) : la classe "
            f"{e['classe']} du document devient {e['classe_calendrier']}{suite}.{encore} Estimation : le DPE n'est pas refait — l'étiquette opposable "
            "est celle de l'attestation gratuite de l'ADEME.")
