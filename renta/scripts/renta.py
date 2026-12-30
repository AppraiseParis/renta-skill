#!/usr/bin/env python3
"""Rentabilité d'un investissement locatif : rendements, cash-flow, impôt, revente, TRI.

  python scripts/renta.py projet.json [--sortie sortie/] [--dvf]

Entrée : projet.json (voir exemples/projet-exemple.json). Sorties dans --sortie :
  resultat.json  indicateurs et tableau année par année
  rapport.json   contenu du dossier, à mettre en forme avec immo_commun.rapport

--dvf compare le prix au m² aux ventes publiées autour de l'adresse (réseau requis).
Tous les chiffres sortent d'ici ; le modèle de langage explique, il ne calcule pas.
"""
import argparse
import datetime as dt
import json
import os
import sys

ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ICI)
RACINE = os.path.dirname(ICI)

import yaml  # noqa: E402

from immo_commun.rapport import euros, nombre, pct  # noqa: E402
import app_renta as APP  # noqa: E402
import dpe_reclassement as DR  # noqa: E402
import frais_achat as FA  # noqa: E402


def mensualite(capital, taux_annuel, mois):
    r = taux_annuel / 12
    return capital / mois if r == 0 else capital * r / (1 - (1 + r) ** -mois)


def tri(flux):
    """Taux de rendement interne annuel (dichotomie ; None si pas de changement de signe)."""
    def van(t):
        return sum(f / (1 + t) ** i for i, f in enumerate(flux))
    lo, hi = -0.99, 1.0
    if van(lo) * van(hi) > 0:
        return None
    for _ in range(200):
        m = (lo + hi) / 2
        if van(lo) * van(m) <= 0:
            hi = m
        else:
            lo = m
    return round((lo + hi) / 2, 5)


def appreciation(annee, a):
    f = 1.0
    for y in range(1, annee + 1):
        f *= 1 + (a["ct"] if y <= 3 else a["mt"] if y <= 10 else a["lt"])
    return f


def impot_plus_value(F, prix_vente, prix, frais_notaire, travaux, meubles, amort_cumul, annees, regime, taux_pv=0):
    pv = F["plus_value"]
    if regime == "taux_global":      # hors de France, ou lecture avant impôt : taux saisi, aucun abattement français
        brute = max(0.0, prix_vente - prix - frais_notaire - travaux - meubles)
        return {"brute": round(brute), "abattement_ir": 0, "abattement_ps": 0, "impot": round(brute * (taux_pv or 0)),
                "surtaxe": 0, "amortissements_reintegres": 0}
    frais_acq = max(frais_notaire, prix * F["frais"]["forfait_acquisition_pv"]["valeur"])
    ft = F["frais"]["forfait_travaux_pv"]
    trav = max(travaux, prix * ft["valeur"] if annees > ft["apres_annees"] else 0)
    reint = amort_cumul if (regime == "lmnp_reel" and pv["reintegration_amortissements_lmnp"]) else 0
    brute = max(0.0, prix_vente - prix - frais_acq - trav - meubles + reint)
    d = int(annees)
    ab_ir = 0 if d < 6 else min(1.0, (min(d, 21) - 5) * pv["abattement_ir"]["de_6_a_21"] + (pv["abattement_ir"]["annee_22"] if d >= 22 else 0))
    if d >= 22:
        ab_ir = 1.0
    a = pv["abattement_ps"]
    ab_ps = 0 if d < 6 else (min(d, 21) - 5) * a["de_6_a_21"] + (a["annee_22"] if d >= 22 else 0) + max(0, min(d, 30) - 22) * a["de_23_a_30"]
    ab_ps = 1.0 if d >= 30 else min(1.0, ab_ps)
    imp_ir, imp_ps = brute * (1 - ab_ir), brute * (1 - ab_ps)
    surtaxe = 0
    for seuil, t in pv["surtaxe"]:
        if imp_ir > seuil:
            surtaxe = imp_ir * t
    impot = imp_ir * pv["taux_ir"] + imp_ps * F["prelevements_sociaux"]["plus_value"]["valeur"] + surtaxe
    return {"brute": round(brute), "abattement_ir": round(ab_ir, 4), "abattement_ps": round(ab_ps, 4),
            "impot": round(impot), "surtaxe": round(surtaxe), "amortissements_reintegres": round(reint)}


def _presence(L, horizon):
    """(niveau de loyer, part de l'année vide) par année, selon `location.evenements`.

    Un événement : {"annee": 3, "vacance_mois": 12, "nouveau_loyer_mensuel": 1800, "loyer_concerne_mensuel": 2000}.
    Le locataire part au début de l'année ; après la vacance, le local se reloue au nouveau loyer (le même par défaut).
    Les loyers s'écrivent en euros de l'année 1 ; `loyer_concerne_mensuel` manquant = tout le loyer."""
    total = L.get("loyer_mensuel_hc") or 0
    out = [[1.0, 0.0] for _ in range(horizon)]
    for e in L.get("evenements") or []:
        if not total:
            break
        concerne = min(total, e.get("loyer_concerne_mensuel") or total)
        apres = concerne if e.get("nouveau_loyer_mensuel") is None else e["nouveau_loyer_mensuel"]
        reste = e.get("vacance_mois") or 0
        for y in range(int(e["annee"]), horizon + 1):
            vide = min(12, reste) / 12
            reste = max(0, reste - 12)
            out[y - 1][0] += (apres * (1 - vide) - concerne) / total
            out[y - 1][1] = min(1.0, out[y - 1][1] + vide * concerne / total)
    return [(max(0.0, n), v) for n, v in out]


def calculer(p, F):
    H = {**F["hypotheses_defaut"], **(p.get("projection") or {})}
    H["appreciation"] = {**F["hypotheses_defaut"]["appreciation"], **((p.get("projection") or {}).get("appreciation") or {})}
    A, Fi, L, X = p["achat"], p["financement"], p["location"], p.get("fiscalite", {})
    prix = A["prix"]
    fn = A.get("frais_notaire")
    if fn is None:
        fn = prix * F["frais"]["notaire_neuf" if A.get("neuf") else "notaire_ancien"]["valeur"]
    # Appli 1.55.0 : vente notariale interactive ou enchères. Le supplément rejoint les frais d'acquisition, donc le
    # coût total, le crédit, l'amortissement et la plus-value ; pas d'agence dans ces ventes.
    mode = FA.du_projet(A)
    fn_base, fn = fn, fn + mode["total"]
    agence = A.get("frais_agence", 0) if mode["mode"] == "amiable" else 0
    meubles = A.get("meubles", 0)
    # Travaux majorés d'une provision pour imprévus, comme l'appli Renta (15 % par défaut).
    imprevus = A["imprevus_pct"] if A.get("imprevus_pct") is not None else H["imprevus_travaux_pct"]
    travaux = A.get("travaux", 0) * (1 + imprevus)
    frais_banque = Fi.get("frais_dossier_garantie", 0)
    cout_total = prix + fn + travaux + meubles + agence + frais_banque
    apport = Fi.get("apport", 0)
    emprunt = max(0, cout_total - apport)
    n = int(Fi.get("duree_ans", 20) * 12)
    m = mensualite(emprunt, Fi.get("taux", 0.035), n) if emprunt else 0
    assur_m = emprunt * Fi.get("assurance_taux", 0.003) / 12
    regime = X.get("regime", "foncier_micro")
    R = F["regimes"][regime]
    tmi = X.get("tmi", 0.30)
    ps = F["prelevements_sociaux"]["lmnp" if regime.startswith("lmnp") else "foncier"]["valeur"]
    if regime == "taux_global":
        tmi, ps = X.get("taux_impot_global") or 0, 0
    horizon = int(H.get("horizon", 20))

    # Exploitation de l'année 1, ligne à ligne comme l'appli Renta (recompute) : loyer effectif = loyer
    # potentiel − vacance − impayés ; les charges en % s'appliquent au loyer effectif ; CFE (meublé dès
    # 5 000 € de loyers) et expert-comptable (LMNP au réel) ; relocation = X mois de loyer tous les N ans.
    def h(cle):
        return L[cle] if L.get(cle) is not None else H[cle]
    vacance = h("vacance_mois")
    loyer_pot = L["loyer_mensuel_hc"] * 12
    loyer0 = loyer_pot * (1 - vacance / 12 - h("impayes_pct"))
    pct_loyer = L.get("gestion_pct", 0) + h("gli_pct") + L.get("entretien_pct", H["entretien_pct_loyer"]) + h("capex_pct")
    cfe = h("cfe") if regime.startswith("lmnp") and loyer_pot >= 5000 else 0
    compta = h("comptable") if regime == "lmnp_reel" else 0
    reloc = L["loyer_mensuel_hc"] * h("relocation_mois") / h("duree_occupation_ans") if h("duree_occupation_ans") else 0
    copro0, tf0, pno0 = L.get("charges_copro_non_recup_an", 0), L.get("taxe_fonciere", 0), L.get("assurance_pno", 0)
    var0 = loyer0 * pct_loyer + reloc          # suit le loyer (IRL)
    fixes0 = tf0 + pno0 + cfe + compta          # suit l'inflation des charges
    charges0 = copro0 + var0 + fixes0
    crd, r_m = emprunt, Fi.get("taux", 0.035) / 12
    terrain = X.get("quote_part_terrain", F["regimes"]["lmnp_reel"]["quote_part_terrain"])
    am_bati_an = (prix + fn + travaux) * (1 - terrain) / F["regimes"]["lmnp_reel"]["duree_amortissement_bati"]
    am_meub_an = meubles / F["regimes"]["lmnp_reel"]["duree_amortissement_meubles"]
    report_amort = report_deficit = report_bati = report_meub = 0.0
    amort_cumul = 0.0
    presence = _presence(L, horizon)
    refact0 = L.get("charges_refacturees_an") or 0   # payées par le locataire en temps normal, par le bailleur pendant la vacance
    annees, flux_tresorerie = [], []
    alertes = []
    for y in range(1, horizon + 1):
        niveau, vide = presence[y - 1]
        fac = (1 + H["revalorisation_loyer"]) ** (y - 1) * niveau
        loyer = loyer0 * fac
        charges = (copro0 * (1 + H["hausse_copro"]) ** (y - 1) + var0 * fac
                   + (fixes0 + refact0 * vide) * (1 + H["inflation_charges"]) ** (y - 1))
        interets = capital = 0.0
        for _ in range(12):
            if crd > 0.01 and (y - 1) * 12 + _ < n:
                i = crd * r_m
                interets += i
                capital += m - i
                crd -= m - i
        assur = assur_m * 12 if (y - 1) * 12 < n else 0
        frais_y1 = frais_banque if y == 1 else 0
        # impôt sur le revenu locatif
        base = 0.0
        if regime in ("foncier_micro", "lmnp_micro"):
            if loyer > R["plafond_loyers"]:
                alertes.append(f"Année {y} : loyers au-dessus du plafond du {R['libelle']} ({nombre(R['plafond_loyers'])} €) — le réel s'impose.")
            base = loyer * (1 - R["abattement"])
            impot = base * (tmi + ps)
        elif regime == "foncier_reel":
            res_hors_int = loyer - charges - assur - frais_y1
            res = res_hors_int - interets
            if res >= 0:
                imputable = min(report_deficit, res)
                report_deficit -= imputable
                base = res - imputable
                impot = base * (tmi + ps)
            else:
                # part hors intérêts imputable sur le revenu global (plafond), le reste reporté
                deficit_global = min(R["deficit_imputable_revenu_global"], max(0, -res_hors_int))
                report_deficit += -res - deficit_global
                impot = -deficit_global * tmi
                base = res
        elif regime == "lmnp_reel":
            res = loyer - charges - interets - assur - frais_y1
            # Appli 1.48.0 : la plus-value ne réintègre que la part du BÂTI dans l'amortissement réellement
            # déduit (art. 150 VB II, LF 2025), au prorata bâti / mobilier ; le mobilier n'est pas réintégré.
            # Le report (art. 39 C) garde la part de chacun.
            bati_dispo = (am_bati_an if y <= F["regimes"]["lmnp_reel"]["duree_amortissement_bati"] else 0) + report_bati
            meub_dispo = (am_meub_an if y <= F["regimes"]["lmnp_reel"]["duree_amortissement_meubles"] else 0) + report_meub
            dispo = bati_dispo + meub_dispo
            util = min(dispo, res) if res > 0 else 0
            part_bati = bati_dispo / dispo if dispo > 0 else 0
            amort_cumul += util * part_bati
            report_bati = bati_dispo - util * part_bati
            report_meub = meub_dispo - util * (1 - part_bati)
            report_amort = report_bati + report_meub
            base = res - util
            impot = max(0, base) * (tmi + ps)
        elif regime == "taux_global":
            base = loyer - charges - interets - assur - frais_y1
            impot = max(0, base) * tmi
        else:
            raise ValueError(f"Régime inconnu : {regime}")
        cf = loyer - charges - m * 12 * (1 if (y - 1) * 12 < n else 0) - assur - impot  # frais de banque : financés par le prêt
        valeur = prix * appreciation(y, H["appreciation"])
        pv = impot_plus_value(F, valeur, prix, fn, travaux, meubles, amort_cumul, y, regime, X.get("taux_impot_plus_value"))
        revente_nette = valeur * (1 - H["frais_vente"]) - max(0, crd) - pv["impot"]
        flux_tresorerie.append(cf)
        t = tri([-apport] + flux_tresorerie[:-1] + [cf + revente_nette])
        annees.append({"annee": y, "loyers": round(loyer), "charges": round(charges), "interets": round(interets),
                       "assurance": round(assur), "impot": round(impot), "base_imposable": round(base),
                       "cash_flow": round(cf), "capital_restant": round(max(0, crd)), "valeur_bien": round(valeur),
                       "impot_plus_value": pv["impot"], "revente_nette": round(revente_nette),
                       "gain_net": round(sum(flux_tresorerie) + revente_nette - apport), "tri": t,
                       "plus_value": pv, "amortissements_cumules": round(amort_cumul)})
    a1 = annees[0]
    surface = (p.get("bien") or {}).get("surface")
    ind = {
        "cout_total": round(cout_total), "emprunt": round(emprunt), "mensualite": round(m), "assurance_mensuelle": round(assur_m),
        "rendement_brut": round(L["loyer_mensuel_hc"] * 12 / prix, 4),
        "rendement_net": round((a1["loyers"] - a1["charges"]) / cout_total, 4),
        "rendement_net_net": round((a1["loyers"] - a1["charges"] - a1["impot"]) / cout_total, 4),
        "cash_flow_mensuel_an1": round(a1["cash_flow"] / 12),
        "tri_horizon": annees[-1]["tri"], "gain_net_horizon": annees[-1]["gain_net"],
        "meilleure_annee_sortie": max(annees, key=lambda x: x["tri"] if x["tri"] is not None else -9)["annee"],
        "prix_m2": round(prix / surface) if surface else None,
        "regime": R["libelle"], "taux_marginal": tmi, "prelevements_sociaux": ps, "horizon": horizon,
        "frais_notaire": round(fn_base), "frais_mode_achat": round(mode["total"]),
        "mode_achat_detail": [[lib, calcul, round(m)] for lib, calcul, m in mode["lignes"]],
        "loyer_potentiel": round(loyer_pot), "loyer_effectif": round(loyer0), "travaux_avec_imprevus": round(travaux),
        "charges_detail": {"copropriete": round(copro0), "taxe_fonciere": round(tf0), "assurance_pno": round(pno0),
                           "pourcentages_du_loyer": round(loyer0 * pct_loyer), "cfe": round(cfe), "comptable": round(compta),
                           "relocation": round(reloc)},
    }
    return ind, annees, sorted(set(alertes)), H


def comparer_dvf(p):
    """Le prix au m² face aux ventes proches et semblables (même règle que l'application, cf. ventes_proches)."""
    import ventes_proches as VP
    from immo_commun import dvf as D
    from immo_commun.geocode import geocoder
    b = p["bien"]
    if b.get("lat") is not None and b.get("lon") is not None:
        g = {"lat": b["lat"], "lon": b["lon"], "label": b.get("adresse", ""), "code_commune": b.get("code_commune")}
    else:
        g = geocoder(b["adresse"])
    if not g:
        return None
    bien = {**b, "type": b.get("type") or "appartement", "lat": g["lat"], "lon": g["lon"], "code_commune": b.get("code_commune") or g.get("code_commune")}
    # lignes déjà obtenues par le MCP data.gouv.fr : pas d'appel réseau
    lignes = D.lire(p["dvf_fichiers"]) if p.get("dvf_fichiers") else None
    return VP.comparer(bien, g["label"], lignes, p.get("comparables_choix"), p.get("comparables_fichier"))


# Données qui décrivent un logement et ne disent rien d'un immeuble entier ou d'un local professionnel
HORS_LOGEMENT = {"immeuble": ("dpe",), "commerce": ("dpe", "encadrement", "loyers_annonce", "zonage_tlv", "vacance", "irl"),
                 "bureaux": ("dpe", "encadrement", "loyers_annonce", "zonage_tlv", "vacance", "irl")}


def _nombre_lots(p):
    return len((p.get("location") or {}).get("lots") or []) or (p.get("immeuble") or {}).get("lots")


def donnees_publiques(p, F, interroger):
    """Données publiques (fournies dans le projet, ou interrogées avec --donnees) et ce qu'elles changent.

    Seule la taxe foncière peut entrer dans le calcul, et seulement si le projet ne la donne pas : elle est
    alors estimée et marquée comme telle. Le loyer d'annonce reste une référence ; le loyer est celui saisi."""
    from immo_commun import donnees as DP
    pub = p.get("donnees_publiques")
    b = p.get("bien") or {}
    if (p.get("fiscalite") or {}).get("regime") == "taux_global" and b.get("pays"):   # hors de France : aucune source française
        return {}, []
    if pub is None and interroger:
        bien = dict(b)
        if (bien.get("lat") is None or not bien.get("code_commune")) and bien.get("adresse"):
            from immo_commun.geocode import geocoder
            g = geocoder(bien["adresse"])
            if g:
                bien.update(lat=g["lat"], lon=g["lon"], code_commune=g["code_commune"], adresse_normalisee=g["label"])
        bien.setdefault("meuble", str((p.get("fiscalite") or {}).get("regime", "")).startswith("lmnp"))
        if bien.get("type") == "immeuble":   # carte des loyers et encadrement : lus pour la surface moyenne d'un lot
            n_lots = _nombre_lots(p)
            bien["pieces"] = 2 if n_lots and bien.get("surface") and bien["surface"] / n_lots <= 45 else 3
        pub = DP.collecter(bien, "renta")
        pub = {k: v for k, v in pub.items() if k not in HORS_LOGEMENT.get(b.get("type"), ())}
        DR.completer(pub)
    pub = pub or {}
    notes = []
    L = p.setdefault("location", {})
    tf = pub.get("taxe_fonciere") or {}
    if b.get("type") in ("commerce", "bureaux") and L.get("taxe_fonciere") is None:
        notes.append("Taxe foncière non saisie : elle ne s'estime pas pour un local professionnel et compte pour zéro. "
                     "Vérifiez dans le bail si elle est refacturée au locataire.")
    elif L.get("taxe_fonciere") is None:
        if tf.get("etat") == "ok" and b.get("surface"):
            E = F["taxe_fonciere_estimation"]
            L["taxe_fonciere"] = DP.estimer_taxe_fonciere(tf["valeur"], b["surface"], b.get("type"),
                                                          {**E["tarif_m2"], "abattement": E["abattement"]})
            L["taxe_fonciere_estimation"] = (f"estimation, hors avis d'imposition (surface × {E['tarif_m2']['maison' if b.get('type') == 'maison' else 'appartement']} €/m² "
                                             f"× {nombre(E['abattement'] * 100)} % × taux communal de {nombre(tf['valeur'], 2)} %, {tf['millesime']}). "
                                             "Demandez l'avis de taxe foncière au vendeur")
            notes.append("Taxe foncière estimée faute de montant saisi : remplacez-la par celle de l'avis d'imposition du vendeur.")
        else:
            notes.append("Taxe foncière non saisie et non estimée : elle compte pour zéro dans le calcul.")
    tlv = pub.get("zonage_tlv") or {}
    if tlv.get("etat") == "ok" and tlv["valeur"]:
        notes.append("Commune en zone tendue (zonage TLV) : à la relocation, le loyer ne peut pas augmenter librement "
                     "(décret annuel d'encadrement de l'évolution des loyers).")
    # Appli 1.49.0 (renderVerdict) : le loyer de référence majoré saisi (€/m², arrêté préfectoral) prime sur
    # celui des données publiques ; au-delà du plafond (tolérance 0,5 %), le manque à gagner d'une mise en
    # conformité est chiffré : (loyer − plafond) × 12.
    enc = pub.get("encadrement") or {}
    enc_ok = enc.get("etat") == "ok" and enc["valeur"]
    ref_saisi = L.get("loyer_reference_majore_m2") or 0
    plaf = ref_saisi if ref_saisi > 0 else (enc["detail"].get("plafond") if enc_ok else None)
    louee = b.get("surface_louee") or b.get("surface")
    if plaf and louee and L.get("loyer_mensuel_hc"):
        plafond_mens = plaf * louee
        if L["loyer_mensuel_hc"] > plafond_mens * 1.005:
            m2 = L["loyer_mensuel_hc"] / louee
            origine = ("saisi, arrêté préfectoral" if ref_saisi > 0
                       else f"quartier {enc['detail'].get('quartier')}, {enc['millesime']}")
            manque = (L["loyer_mensuel_hc"] - plafond_mens) * 12
            notes.append(f"Loyer de {nombre(m2, 1)} €/m² au-dessus du loyer de référence majoré ({nombre(plaf, 1)} €/m², "
                         f"{origine}) : sans complément de loyer justifié, le loyer légal plafonne à "
                         f"{euros(round(plafond_mens))} par mois hors charges, soit {euros(round(manque))} par an de moins "
                         "si le loyer est mis en conformité. Encadrement en vigueur au moins jusqu'en novembre 2028 ; "
                         "le locataire dispose d'un an pour agir.")
    elif enc_ok and not plaf:
        notes.append(f"Commune soumise à l'encadrement du niveau des loyers ({enc['detail'].get('territoire')}) : "
                     "vérifiez que le loyer saisi ne dépasse pas le loyer de référence majoré "
                     "(champ location.loyer_reference_majore_m2 si vous connaissez celui de l'arrêté).")
    d = pub.get("dpe") or {}
    if not b.get("dpe") and d.get("etat") == "ok" and str(d["valeur"]).upper() in ("F", "G"):
        notes.append(f"Un DPE classé {d['valeur']} est publié à cette adresse (n° {d['detail'].get('numero')}) : s'il s'agit "
                     "de ce logement, sa location est restreinte sur cette étiquette (classe G interdite à la location depuis 2025, F en 2028).")
    return pub, notes


def main(argv=None):
    ap = argparse.ArgumentParser(description="Rentabilité locative")
    ap.add_argument("projet")
    ap.add_argument("--sortie", default="sortie")
    ap.add_argument("--fiscalite", default=os.path.join(RACINE, "bareme", "fiscalite.yaml"))
    ap.add_argument("--dvf", action="store_true", help="comparer le prix aux ventes DVF du quartier")
    ap.add_argument("--donnees", action="store_true",
                    help="interroger les données publiques (taxe foncière, zone tendue, loyers d'annonce, vacance…)")
    a = ap.parse_args(argv)
    os.makedirs(a.sortie, exist_ok=True)
    with open(a.projet, encoding="utf-8") as f:
        p = json.load(f)
    with open(a.fiscalite, encoding="utf-8") as f:
        F = yaml.safe_load(f)
    import dossier as D
    try:  # types, état locatif, mode hors de France, réglages propres aux locaux professionnels
        prep = D.preparer(p, F)
    except D.Refus as e:
        sys.exit(f"Projet refusé : {e}")
    pub, notes_pub = donnees_publiques(p, F, a.donnees)
    ind, annees, alertes, H = calculer(p, F)
    etat_dpe = DR.etat(p["bien"], pub, len(annees)) if prep["noter"] else None
    if etat_dpe and etat_dpe["reclassement"]["applicable"]:
        r = etat_dpe["reclassement"]
        notes_pub.append(" ".join([f"DPE {etat_dpe['classe']}. {DR.texte(r)}"] + r["alertes"]))
    if ind["frais_mode_achat"]:
        m = FA.du_projet(p["achat"])
        notes_pub.append(f"{FA.LIBELLES[m['mode']]} : {euros(ind['frais_mode_achat'])} de frais propres à ce mode d'achat, compris dans le coût total"
                         + (". C'est un ordre de grandeur, à vérifier dans les conditions de la vente." if m["estime"] else "."))
    alertes = sorted(set(alertes) | set(notes_pub) | set(prep["notes"]))
    # Murs et bureaux : DVF ne publie ni loyer ni surface pondérée, aucune comparaison honnête n'en sort.
    avec_dvf = (a.dvf or p.get("dvf_fichiers")) and not prep["etranger"] and p["bien"]["type"] not in D.PROFESSIONNELS
    marche = comparer_dvf(D.pour_dvf(p)) if avec_dvf and (p.get("bien") or {}).get("adresse") else p.get("marche") if isinstance(p.get("marche"), dict) else None
    try:
        extra = D.analyser(p, F, calculer, ind, annees, H, pub, marche, prep)
    except D.Refus as e:
        sys.exit(f"Projet refusé : {e}")
    with open(os.path.join(a.sortie, "resultat.json"), "w", encoding="utf-8") as f:
        json.dump({"indicateurs": ind, "annees": annees, "alertes": alertes, "marche": marche, "donnees_publiques": pub, "dpe": etat_dpe, **extra["resultat"]},
                  f, ensure_ascii=False, indent=1)

    b = p.get("bien") or {}
    cles = [["Coût total de l'opération", euros(ind["cout_total"])], ["Emprunt", euros(ind["emprunt"])],
            ["Mensualité (hors assurance)", euros(ind["mensualite"])],
            ["Rendement brut", pct(ind["rendement_brut"], 2, False)], ["Rendement net de charges", pct(ind["rendement_net"], 2, False)],
            ["Rendement net après impôt (an 1)", pct(ind["rendement_net_net"], 2, False)],
            ["Cash-flow mensuel (an 1)", euros(ind["cash_flow_mensuel_an1"])],
            [f"TRI à {ind['horizon']} ans", pct(ind["tri_horizon"], 1, False) if ind["tri_horizon"] is not None else "—"],
            [f"Enrichissement net à {ind['horizon']} ans", euros(ind["gain_net_horizon"])],
            ["Meilleure année de revente (TRI)", f"année {ind['meilleure_annee_sortie']}"]]
    hyp = [["Régime fiscal", ind["regime"]], ["Taux marginal d'imposition", pct(ind["taux_marginal"], 0, False)],
           ["Prélèvements sociaux", pct(ind["prelevements_sociaux"], 1, False)],
           ["Valorisation du bien (an 1-3 / 4-10 / 11+)", " / ".join(pct(H["appreciation"][k], 1) for k in ("ct", "mt", "lt"))],
           ["Revalorisation des loyers", pct(H["revalorisation_loyer"], 1) + " par an"],
           ["Hausse des charges", pct(H["inflation_charges"], 1) + " par an"], ["Frais de revente", pct(H["frais_vente"], 1, False)]]
    tf_est = (p.get("location") or {}).get("taxe_fonciere_estimation")
    if tf_est:
        hyp.append(["Taxe foncière", f"{euros(p['location']['taxe_fonciere'])} par an : {tf_est}"])
    tab = {"type": "tableau", "colonnes": ["An", "Loyers", "Charges", "Intérêts", "Impôt", "Cash-flow", "Capital dû", "Revente nette", "TRI"],
           "lignes": [[str(x["annee"]), nombre(x["loyers"]), nombre(x["charges"]), nombre(x["interets"]), nombre(x["impot"]),
                       nombre(x["cash_flow"]), nombre(x["capital_restant"]), nombre(x["revente_nette"]),
                       pct(x["tri"], 1, False) if x["tri"] is not None else "—"] for x in annees],
           "brut": [[x["annee"], x["loyers"], x["charges"], x["interets"], x["impot"], x["cash_flow"], x["capital_restant"],
                     x["revente_nette"], x["tri"]] for x in annees],
           "note": "Revente nette = valeur estimée − frais de vente − capital restant dû − impôt de plus-value. Montants en euros."}
    secs = {
        "synthese": {"titre": "Les chiffres clés", "blocs": [{"type": "cles", "paires": cles}]},
        "projet": {"titre": "Le projet", "blocs": [{"type": "cles", "paires": [x for x in [
            ["Adresse", b.get("adresse")], ["Surface", f"{nombre(b['surface'], 1)} m²" if b.get("surface") else None],
            ["Prix", euros(p["achat"]["prix"])], ["Prix au m²", f"{nombre(ind['prix_m2'])} €/m²" if ind["prix_m2"] else None],
            ["Travaux", euros(p["achat"].get("travaux", 0))], ["Loyer mensuel hors charges", euros(p["location"]["loyer_mensuel_hc"])],
            ["Apport", euros(p["financement"].get("apport", 0))],
            ["Crédit", f"{pct(p['financement'].get('taux', 0.035), 2, False)} sur {p['financement'].get('duree_ans', 20)} ans"]] if x[1]]}]},
        "hypotheses": {"titre": "Hypothèses", "blocs": [{"type": "cles", "paires": hyp}]},
        "projection": {"titre": "Année par année", "blocs": [tab]},
    }
    if marche and marche.get("n"):
        ecart = ind["prix_m2"] / marche["mediane"] - 1 if ind["prix_m2"] else None
        secs["marche"] = {"titre": "Le prix face au marché", "blocs": [{"type": "texte", "texte":
            (f"Moins de cinq ventes proches et semblables disponibles : le prix est comparé aux {nombre(marche['n'])} ventes de {marche['commune']} sur cinq ans, "
             f"médiane {nombre(marche['mediane'])} €/m²." if marche.get("repere") == "commune" else
             f"{marche['n']} ventes comparables à moins de {marche['rayon_m']} m : médiane {nombre(marche['mediane'])} €/m² "
             f"(la moitié entre {nombre(marche['q1'])} et {nombre(marche['q3'])} €/m²).")
            + (f" Le prix demandé est {'au-dessus' if ecart > 0 else 'en dessous'} de la médiane de {pct(abs(ecart), 0, False)}." if ecart is not None else "")
            + (" Ces ventes sont des appartements vendus à l'unité : un immeuble se vend en bloc, à un autre prix au m²."
               if b.get("type") == "immeuble" else "")
            + " Source : DVF (DGFiP), data.gouv.fr."}]}
    if alertes:
        secs["alertes"] = {"titre": "Points d'attention", "blocs": [{"type": "liste", "elements": alertes}]}
    from immo_commun import marche as M
    try:  # étude de marché sourcée (marche.json), rubrique omise sans fichier
        note = M.charger(M.chemin(a.projet, a.sortie, p["marche"] if isinstance(p.get("marche"), str) else None))
    except ValueError as e:
        sys.exit(f"Étude de marché refusée : {e}")
    if note:
        secs["marche_locatif"] = M.rubrique(note, "renta")
    if pub:
        from immo_commun import donnees as DP
        secs["donnees_publiques"] = DP.rubrique(pub, "Données publiques de la commune")
    secs["avertissement"] = {"titre": "Avertissement", "blocs": [{"type": "texte", "texte": F["meta"]["avertissement"]}]}
    rapport = {"titre": p.get("titre") or "Étude de rentabilité locative", "sous_titre": b.get("adresse"),
               "date": dt.date.today().strftime("%d/%m/%Y"), "sections": secs}
    secs.update(D.generique(extra["sections"]))
    # Même document que le rapport d'investissement exporté par l'appli ; `--generique` garde la mise en page du modèle.
    rapport["app"] = APP.construire(p, F, calculer, pub, marche, prep=prep, ajouts=extra["sections"])
    if prep["etranger"]:
        rapport = D.en_devise(rapport, prep["devise"])
    with open(os.path.join(a.sortie, "rapport.json"), "w", encoding="utf-8") as f:
        json.dump(rapport, f, ensure_ascii=False, indent=1)
    tri_txt = pct(ind["tri_horizon"], 1, False) if ind["tri_horizon"] is not None else "—"
    print(f"Rendement brut {pct(ind['rendement_brut'], 2, False)}, net {pct(ind['rendement_net'], 2, False)}, "
          f"cash-flow {D.en_devise(euros(ind['cash_flow_mensuel_an1']), prep['devise'])}/mois, TRI {ind['horizon']} ans {tri_txt} → {a.sortie}/rapport.json")


if __name__ == "__main__":
    main()
