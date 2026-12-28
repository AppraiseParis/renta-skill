"""Repère de prix d'un logement : les ventes proches et semblables, comme l'application renta.immo (1.54.0).

Même chemin que `fetchDvfComparables` puis `_ventesProchesChoisir` dans l'application :
1. dans Paris, les ventes DVF autour du bien : le cercle s'élargit jusqu'à 30 ventes semblables (même type,
   surface à ±15 %, moins de deux ans), 1 km au plus ; ailleurs, l'API DVF du Cerema (1, 2, 5 km, commune) ;
2. les ventes hors seuils sont écartées avec leur raison (surface, prix aberrant, distance, ancienneté, annexe) ;
3. les 12 meilleures (distance, surface, date) donnent la médiane, au prix de vente non actualisé. Moins de 5 ventes valables :
   on revient à la médiane de la commune sur cinq ans, et le rapport le dit.
Une règle changée ici se change dans l'application, et l'inverse.
"""
import concurrent.futures as cf
import csv
import datetime as dt
import json
import math
import os
import time
import urllib.error
import urllib.parse
import urllib.request

from immo_commun import dvf as D
from immo_commun.selection import ChoixRefuse, motif_lisible
from moteur_app import selection as S
from moteur_app.js import arrondi, date_parse, parse_float, parse_int, vrai

F = S.F
MINIMUM = 5                                                # JS : _VP_MIN
STATS_COMMUNE = "851d342f-9c96-41c1-924a-11a7a7aae8a6"     # JS : RES.DVF_STATS


def _nombre(v):
    x = parse_float(v)
    return x if vrai(x) else 0


def _pm2(c):
    s, v = _nombre(c.get("sbati")), _nombre(c.get("valeurfonc"))
    return v / s if s > 0 else 0


# JS : _autoFilterDvfComps (application renta.immo), sans le filet minKeep
def filtrer(arr, surface, maintenant_ms, plafond=F["maxKeep"]):
    dense, hyper = S._dense(arr, F["denseDistM"]), S._dense(arr, F["hyperDenseDistM"])
    bande = F["surfBandVille"] if dense else F["surfBandRural"]
    dist_max = F["distMaxDenseM"] if hyper else F["distMaxVilleM"] if dense else F["distMaxRuralM"]
    age_max = F["ageMaxVilleM"] if dense and len(arr) >= F["fewComps"] else F["ageMaxRuralM"]
    bornes, med = S._iqr([_pm2(c) for c in arr], F["iqrK"]), S._med_haute([_pm2(c) for c in arr])
    for c in arr:
        raisons, s, p, d = [], _nombre(c.get("sbati")), _pm2(c), c.get("_distanceM")
        if surface > 0 and s > 0 and abs(s - surface) / surface > bande:
            raisons.append("surface")
        if p > 0 and bornes and not bornes["lo"] <= p <= bornes["hi"] and not (med > 0 and abs(p - med) / med <= F["iqrMinRelDev"]):
            raisons.append("prix au m² aberrant")
        if d is not None and d > dist_max:
            raisons.append("distance")
        if c.get("datemut") and (maintenant_ms - date_parse(c["datemut"])) / (30.44 * 86400000) > age_max:
            raisons.append("ancienneté")
        if parse_int(c.get("nblocmut")) == 2:
            raisons.append("vendue avec une annexe")
        c["_exclReasons"], c["_selected"], c["_score"] = raisons, not raisons, _pertinence(c, surface, maintenant_ms)
    retenues = sorted((c for c in arr if c["_selected"]), key=lambda c: -c["_score"])
    for c in retenues[plafond:]:
        c.update(_selected=False, _exclReasons=[f"au-delà des {plafond} plus pertinentes"])


def _pertinence(c, surface, maintenant_ms):
    d, s = c.get("_distanceM"), _nombre(c.get("sbati"))
    proche = 50 if d is None else max(0, 100 - d / 12)
    taille = max(0, 100 - abs(s - surface) / surface * 250) if s > 0 and surface > 0 else 50
    recente = max(0, 100 - (maintenant_ms - date_parse(c["datemut"])) / (30 * 86400000) * 3) if c.get("datemut") else 50
    bonus = 0 if d is None else 12 if d <= 40 else 6 if d <= 100 else 0
    return (proche * 25 + taille * 20 + recente * 15) / 60 + bonus


def _fichiers(annees, lat, lon):
    """Les fichiers officiels par arrondissement et par année, comme l'application (rien n'est gardé sur le disque)."""
    def lire(t):
        a, c = t
        try:
            with urllib.request.urlopen(urllib.request.Request(D.GEO_DVF.format(annee=a, dep=c[:2], insee=c), headers=D.AGENT), timeout=40) as r:
                return list(csv.DictReader(r.read().decode("utf-8").splitlines()))
        except urllib.error.HTTPError as e:
            return [] if e.code == 404 else None        # 404 : année pas encore publiée
        except Exception:
            return None
    with cf.ThreadPoolExecutor(4) as ex:
        lots = list(ex.map(lire, [(a, c) for a in annees for c in D.communes_du_carre(lat, lon, 1000)]))
    # un fichier manquant fausserait la sélection : autant passer par l'API
    return [] if None in lots else [x for lot in lots for x in lot]


def collecter(bien, maintenant_ms, lignes=None):
    """Les ventes du secteur : lignes DVF fournies (hors ligne), sinon lues en ligne."""
    lat, lon, surface = bien["lat"], bien["lon"], float(bien["surface"])
    paris, en_ligne = S.dans_base_interne(lat, lon), lignes is None
    if paris and en_ligne:
        an = dt.date.today().year
        lignes = _fichiers(range(an - 2, an + 1), lat, lon) or D.charger(annees=range(an - 2, an + 1), lat=lat, lon=lon, rayon=1000)
    if paris and lignes:
        out, _ = S.ventes_rayon(S.lignes_base(lignes), lat, lon, bien["type"], surface, maintenant_ms)
        if out:
            ids = {(v["date"], arrondi(v["prix"]), arrondi(v["surface"]), v["lat"] and round(v["lat"], 6)): v["id_mutation"]
                   for v in D.recomposer(lignes, bien["type"])}
            for c in out:
                c["idmutation"] = ids.get((c["datemut"], c["valeurfonc"], c["sbati"], c["_lat"]))
            return out
    lire = None if en_ligne else S._filtre_lignes(S.geomutations_lignes(lignes or []))
    return S.ventes_cerema(lat, lon, str(bien.get("code_commune") or ""), bien["type"], surface, maintenant_ms, lire)[0]


def _cle(c, i):
    return str(c.get("idmutation") or c.get("idmutinvar") or f"{c['datemut']}|{c['valeurfonc']}|{c['sbati']}|{i}")


def _choix(x):
    return {str(k): m or "" for k, m in x.items()} if isinstance(x, dict) else {str(k): "" for k in x or []}


def _mediane_commune(insee, type_bien):
    """JS : getDvfStats — médiane des ventes de la commune ou de l'arrondissement, cinq ans."""
    parent = {"751": "75056", "693": "69123", "132": "13055"}.get(str(insee)[:3])
    for code in [insee, parent]:
        if not code:
            continue
        q = urllib.parse.urlencode({"code_geo__exact": code, "echelle_geo__exact": "commune", "page_size": 1})
        try:
            lignes = D._get_json(D.API_TABULAIRE.format(rid=STATS_COMMUNE) + "?" + q, timeout=20).get("data") or []
        except Exception:
            continue
        if lignes:
            t = "maison" if type_bien == "maison" else "appartement"
            med, n = parse_float(lignes[0].get(f"med_prix_m2_whole_{t}")), _nombre(lignes[0].get(f"nb_ventes_whole_{t}"))
            if vrai(med):
                return {"n": round(n), "mediane": arrondi(med), "commune": lignes[0].get("libelle_geo") or "la commune"}
    return None


def _date(x):
    return f"{x[5:7]}/{x[:4]}"


def comparer(bien, adresse, lignes=None, choix=None, fichier=None, maintenant_ms=None):
    """Repère de prix du bien, ou None. `bien` : lat, lon, type, surface, code_commune."""
    if not bien.get("surface"):
        return None
    now = maintenant_ms or time.time() * 1000
    surface, choix = float(bien["surface"]), choix or {}
    inclure, exclure = _choix(choix.get("inclure")), _choix(choix.get("exclure"))
    cle = [round(bien["lat"], 5), round(bien["lon"], 5), bien["type"], surface]
    arr = None
    if fichier and os.path.exists(fichier):     # ventes déjà lues pour ce bien : le choix de l'utilisateur est rejoué dessus
        with open(fichier, encoding="utf-8") as f:
            prec = json.load(f)
        if prec.get("bien") == cle:
            arr, now = prec["ventes"], prec["horloge"]
    if arr is None:
        arr = list(collecter(bien, now, lignes))
        for i, c in enumerate(arr):
            c["_key"] = _cle(c, i)
    inconnues = [k for k in [*inclure, *exclure] if k not in {c["_key"] for c in arr}]
    if inconnues or set(inclure) & set(exclure):
        raise ChoixRefuse("vente(s) absente(s) du secteur, ou à la fois incluse(s) et exclue(s) : "
                          + ", ".join(inconnues or sorted(set(inclure) & set(exclure))))
    mini, maxi = choix.get("nombre") or (MINIMUM, F["maxKeep"])
    filtrer([c for c in arr if c["_key"] not in exclure], surface, now, int(maxi))
    for c in arr:
        if c["_key"] in exclure:
            c.update(_selected=False, _exclReasons=["écartée par l'utilisateur" + (f" : {exclure[c['_key']]}" if exclure[c["_key"]] else "")])
        elif c["_key"] in inclure:
            c.update(_selected=True, _exclReasons=[])
    sel = sorted((c for c in arr if c["_selected"] and c.get("_distanceM") is not None), key=lambda c: -c.get("_score", 0))
    if fichier:
        with open(fichier, "w", encoding="utf-8") as f:
            json.dump({"bien": cle, "horloge": now, "retenues": [c["_key"] for c in sel], "ventes": arr}, f, ensure_ascii=False, indent=1)
    xs = sorted(p for p in map(_pm2, sel) if p > 0 and math.isfinite(p))
    if len(xs) < min(int(mini), MINIMUM):
        c = _mediane_commune(bien.get("code_commune"), bien["type"]) if lignes is None else None
        return c and {**c, "repere": "commune", "adresse": adresse, "comparables": []}
    m, dates = len(xs) >> 1, sorted(str(c["datemut"])[:10] for c in sel)
    q = D.statistiques([{"prix_m2": x} for x in xs])
    jour = dt.datetime.fromtimestamp(now / 1000, tz=dt.timezone.utc).date()
    vues = [{"id_mutation": c["_key"], "date": str(c["datemut"])[:10], "adresse": c.get("l_adresse"), "surface": _nombre(c["sbati"]),
             "pieces": c.get("nombre_pieces_principales"), "prix_m2": arrondi(_pm2(c)), "distance_m": c["_distanceM"],
             "score": round(c.get("_score", 0), 1)} for c in sel]
    for v in vues:
        v["motif"] = ("imposée par l'utilisateur" + (f" : {inclure[v['id_mutation']]}" if inclure[v["id_mutation"]] else "")
                      if v["id_mutation"] in inclure else motif_lisible(v, bien, jour))
    return {"n": len(xs), "repere": "proches", "mediane": arrondi(xs[m] if len(xs) % 2 else (xs[m - 1] + xs[m]) / 2),
            "q1": q["q1"], "q3": q["q3"], "rayon_m": max(10, math.ceil(max(c["_distanceM"] for c in sel) / 10) * 10),
            "periode": [_date(dates[0]), _date(dates[-1])], "adresse": adresse,
            "contexte_n": getattr(arr, "total", None) or len(arr), "comparables": vues}
