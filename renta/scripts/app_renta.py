"""Rapport d'investissement au format de l'export de renta.immo (clé "app" de rapport.json).

Le PDF reprend le document que l'appli exporte (genererRapportInvestisseurHTML) : page de garde,
sommaire, synthèse, hypothèses face au marché, analyse rédigée, chiffres clés, hypothèses et sources,
bien, financement, rentabilité, trésorerie, patrimoine, fiscalité, scénarios, sensibilité, notation,
détail du score, méthode de notation, glossaire et sources.

Les indicateurs de l'appli (NOI, DSCR, cap rate, cash-on-cash, LTV, seuil d'occupation, effet de
levier, point mort de revente, scénarios, grille de sensibilité, notation sur 100) se déduisent du
moteur de renta.py avec les définitions de l'appli ; scénarios et sensibilité relancent le moteur.
Les phrases de l'analyse reprennent les règles de l'appli (syntheseDashboard, syntheseFinancement…),
au vouvoiement. Une donnée que le skill n'a pas n'est pas inventée : la ligne est omise, ou la
notation prend la valeur par défaut de l'appli, marquée « (défaut) ».

Gabarits : immo_commun/gabarits/renta/.
"""
import copy
import datetime as dt
import html

import dpe_reclassement as DR
import frais_achat as FA
from immo_commun import secteur as SE  # noqa: E402

MOIS = ["janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août", "septembre", "octobre", "novembre", "décembre"]
CAP_CIBLE = 0.05      # cap rate cible de l'appli (prix max = NOI / cap cible)
INF = float("inf")
INFLATION = 0.02      # déflateur du patrimoine en euros d'aujourd'hui (appli)
TERMES = {  # lexique de l'appli (infobulles reprises au glossaire)
    "break-even occupancy": ("Break-even Occupancy", "Taux d'occupation minimum pour couvrir charges + dette."),
    "Cap Rate": ("Capitalization Rate", "NOI / prix d'achat. Rendement opérationnel du bien hors dette."),
    "cash multiple": ("Equity Multiple", "Patrimoine net / apport initial. >2× excellent, >1,3× correct."),
    "cash-flow": ("Cash-Flow Net", "Revenus locatifs − charges − dette − impôt. Positif = le bien s'autofinance."),
    "DSCR": ("Debt Service Coverage Ratio", "Revenus nets / annuité dette. >1,25 confortable, <1,10 risque."),
    "IRR": ("Internal Rate of Return", "Taux de rendement interne intégrant cash-flows + revente. Mesure synthétique de la performance globale."),
    "levier": ("Leverage Multiple", "CoC / Cap Rate. >1 = la dette amplifie le rendement ; <1 = elle le diminue."),
    "LTC": ("Loan-to-Cost", "Dette / coût total. Plus pertinent avec travaux."),
    "LTV": ("Loan-to-Value", "Dette / valeur du bien. ≤80 % standard."),
    "PITI": ("Principal + Interest + Taxes + Insurance", "Mensualité crédit + assurance emprunteur."),
}
MAXES = {"Rentabilité": 30, "Sécurité CF": 15, "Financement": 10, "Bien": 8, "Copro": 10, "Marché": 10, "Démographie": 12, "DPE/Régl.": 5}


# ── formats de l'appli (fmt, fmtE, fmtPct, fmtX) ─────────────────────────────
def fmt(x):
    return "—" if x is None else f"{round(x):,}".replace(",", " ")


def fmtE(x):
    return "—" if x is None else f"{fmt(x)} €"


def fmtPct(x, d=1):
    return "—" if x is None else f"{x * 100:.{d}f} %"


def fmtX(x, d=2):
    return "—" if x is None or x == INF else f"{x:.{d}f}"


def virg(s):
    return s.replace(".", ",")


def esc(t):
    return html.escape(str(t), quote=False)


def term(mot):
    return f'<span class="term">{mot}</span>'


def date_longue(d):
    return f"{d.day} {MOIS[d.month - 1]} {d.year}"


def tx(val, paliers):
    for seuil, pts in paliers:
        if val is not None and val >= seuil:
            return pts
    return 0


def tx_inv(val, paliers):
    for seuil, pts in paliers:
        if val is not None and val <= seuil:
            return pts
    return 0


# ── indicateurs de l'appli, tirés du moteur de renta.py ──────────────────────
def indicateurs(p, F, calculer):
    ind, annees, _al, H = calculer(copy.deepcopy(p), F)
    A, Fi, L = p["achat"], p["financement"], p["location"]
    prix, apport = A["prix"], Fi.get("apport", 0)
    a1 = annees[0]
    e = ind["emprunt"]  # annuité exacte (non arrondie au mois), comme fin_annuite dans l'appli
    annuite = ((calculer.__globals__["mensualite"](e, Fi.get("taux", 0.035), int(Fi.get("duree_ans", 20) * 12))
                + e * Fi.get("assurance_taux", 0.003) / 12) * 12) if e else 0
    noi = a1["loyers"] - a1["charges"]
    loyer_pot = L["loyer_mensuel_hc"] * 12
    cf = a1["cash_flow"]
    cap = noi / prix if prix else None
    coc = cf / apport if apport else None
    hz = annees[-1]
    valeur_h = hz["valeur_bien"]
    revente = valeur_h * (1 - H["frais_vente"]) - hz["impot_plus_value"]
    cum = sum(x["cash_flow"] for x in annees)
    patrimoine = revente - hz["capital_restant"] + cum
    point_mort = max(0, (apport + hz["capital_restant"] - cum) / (1 - H["frais_vente"]))
    n = int(Fi.get("duree_ans", 20) * 12)
    a_u = annuite / ind["emprunt"] if ind["emprunt"] else 0
    prix_max_cf = noi / (a_u * (1 - apport / ind["cout_total"])) if a_u else 0
    negatifs = [x for x in annees if x["cash_flow"] < 0]
    return {
        "ind": ind, "annees": annees, "H": H, "prix": prix, "apport": apport, "annuite": annuite, "noi": noi,
        "loyer_pot": loyer_pot, "cf_an": cf, "cf_m": round(cf / 12), "dscr": noi / annuite if annuite else None,
        "cap": cap, "rend_net": noi / ind["cout_total"], "coc": coc, "ltv": ind["emprunt"] / prix, "ltc": ind["emprunt"] / ind["cout_total"],
        "breakeven": (a1["charges"] + annuite) / loyer_pot if loyer_pot else None,
        "levier": coc / cap if cap and coc is not None and cap > 0 else None,
        "tri": hz["tri"], "revente": revente, "cum": cum, "patrimoine": patrimoine,
        "patrimoine_reel": patrimoine / (1 + INFLATION) ** len(annees),
        "cash_multiple": patrimoine / apport if apport else None, "point_mort": point_mort,
        "marge_point_mort": valeur_h / point_mort - 1 if point_mort else None,
        "interets_totaux": (calculer.__globals__["mensualite"](e, Fi.get("taux", 0.035), n) * n - e) if e else 0,
        "prix_max": noi / CAP_CIBLE, "ecart_prix_max": prix / (noi / CAP_CIBLE) - 1 if noi > 0 else None,
        "prix_max_cf": prix_max_cf, "marge_secu": (prix_max_cf - prix) / prix if prix_max_cf else None,
        "effort": -sum(x["cash_flow"] for x in negatifs), "effort_annees": len(negatifs),
        "bascule": next((x["annee"] for x in annees if x["cash_flow"] >= 0), None),
    }


def scenario(p, F, calculer, loyer, dtaux, vacance_pct):
    q = copy.deepcopy(p)
    q["location"]["loyer_mensuel_hc"] = p["location"]["loyer_mensuel_hc"] * loyer
    q["financement"]["taux"] = p["financement"].get("taux", 0.035) + dtaux
    if vacance_pct is not None:
        q["location"]["vacance_mois"] = 12 * vacance_pct
    s = indicateurs(q, F, calculer)
    # computeScenarios de l'appli : NOI = loyer du scénario × 12 × (1 − vacance − impayés) − charges
    # d'exploitation du cas central (inchangées) ; cash-flow = NOI − annuité, avant impôt.
    base = indicateurs(p, F, calculer)
    L, H = q["location"], s["H"]
    vac = (L["vacance_mois"] if L.get("vacance_mois") is not None else H["vacance_mois"]) / 12
    imp = L["impayes_pct"] if L.get("impayes_pct") is not None else H["impayes_pct"]
    noi = L["loyer_mensuel_hc"] * 12 * (1 - vac - imp) - base["annees"][0]["charges"]
    Fi = q["financement"]
    e = s["ind"]["emprunt"]
    ann = (calculer.__globals__["mensualite"](e, Fi["taux"], int(Fi.get("duree_ans", 20) * 12)) + e * Fi.get("assurance_taux", 0.003) / 12) * 12 if e else 0
    s.update(noi=noi, annuite=ann, dscr=noi / ann if ann else None, cf_an=noi - ann,
             coc=(noi - ann) / s["apport"] if s["apport"] else None)
    return s


def construire(p, F, calculer, pub, marche, marque_nom=None, prep=None, ajouts=None):
    """`prep` : contexte du dossier (dossier.preparer) ; `ajouts` : sections propres au dossier (dossier.analyser).
    Sans eux, le document est celui de l'appli pour un logement."""
    pub, prep = pub or {}, prep or {}
    noter, etranger = prep.get("noter", True), prep.get("etranger", False)
    b = p.get("bien") or {}
    A, Fi, L, X = p["achat"], p["financement"], p["location"], p.get("fiscalite") or {}
    v = indicateurs(p, F, calculer)
    ind, annees, H = v["ind"], v["annees"], v["H"]
    hz_n = len(annees)
    surface = b.get("surface")
    adresse = (b.get("adresse") or "—").replace(",", "")
    ville = b.get("ville") or (adresse.split(" ")[-1] if adresse != "—" else "—")
    if etranger:
        ville = ", ".join(x for x in (b.get("ville"), b.get("pays")) if x)
    prix_m2 = ind["cout_total"] / surface if surface else None          # fin_prixM2 : coût total / surface
    prix_m2_hors = A["prix"] / surface if surface else None
    regime = ind["regime"]
    dpe = (b.get("dpe") or ((pub.get("dpe") or {}).get("valeur") if (pub.get("dpe") or {}).get("etat") == "ok" else None))

    # Calendrier d'interdiction de louer (appli 1.55.0) : sur la classe recalculée au facteur électrique 1,7
    ed = DR.etat(b, pub, hz_n) if noter else {"classe_calendrier": dpe, "libelle": dpe, "recalcule": False, "risque": None, "echeance": None}

    # Références de marché disponibles
    la = pub.get("loyers_annonce") or {}
    loyer_m2_marche = la["valeur"] if la.get("etat") == "ok" else None
    louee = b.get("surface_louee") or surface
    loyer_marche = loyer_m2_marche * louee if loyer_m2_marche and louee else None
    loyer_vs = L["loyer_mensuel_hc"] / loyer_marche - 1 if loyer_marche else None
    dvf_med = marche.get("mediane") if marche and marche.get("n") else None
    dvf_lib = "médiane DVF, appartements vendus à l'unité" if b.get("type") == "immeuble" else "médiane DVF"
    prix_vs_dvf = prix_m2_hors / dvf_med - 1 if dvf_med and prix_m2_hors else None
    tlv = pub.get("zonage_tlv") or {}
    tendue = tlv.get("etat") == "ok" and bool(tlv.get("valeur"))

    # ── scénarios (appli : Prudent loyer −10 %, taux +0,75 pt, vacance 10 % ; Optimiste loyer +10 %, taux −0,5 pt, vacance 3 %)
    sc = []
    for nom, args in (("Prudent", (0.90, 0.0075, 0.10)), ("Central", (1.0, 0.0, None)), ("Optimiste", (1.10, -0.005, 0.03))):
        s = v if nom == "Central" else scenario(p, F, calculer, *args)
        sc.append({"nom": nom, "noi": fmtE(s["noi"]), "dscr": fmtX(s["dscr"]), "dscr_v": virg(fmtX(s["dscr"])),
                   "cf": fmtE(s["cf_an"]), "coc": fmtPct(s["coc"]), "_dscr": s["dscr"], "_cf": s["cf_an"]})

    # ── notation /100 : computeNotation(v) de l'appli
    def defaut(val, lib):
        return f"{lib} (défaut)" if val is None else lib
    pop = pub.get("population") or {}
    pop5 = pop["detail"].get("evolution_5_ans_pct") / 100 if pop.get("etat") == "ok" and pop["detail"].get("evolution_5_ans_pct") is not None else None
    # Vieillissement (renta.immo 1.50.0) : 65 ans et plus pour 100 moins de 20 ans, MALUS seul.
    demo = pub.get("demographie") or {}
    dd = demo.get("detail") or {} if demo.get("etat") == "ok" else {}
    iv = dd.get("indice_vieillissement")
    note_age = 0 if iv is None else -2 if iv >= 130 else (-2 if demo.get("valeur") == "fragile" else -1) if iv >= 100 else 0
    tension = "Élevée" if tendue else None
    # Chômage, HLM et vacance de la commune (renta.immo 1.51.0) — recensement, mêmes règles (immo_commun/secteur.py).
    por = (pub.get("portrait") or {}).get("detail") or {} if (pub.get("portrait") or {}).get("etat") == "ok" else {}
    ch = por.get("chomage_pct") / 100 if por.get("chomage_pct") is not None else None
    hlm = por.get("locataires_hlm_pct") / 100 if por.get("locataires_hlm_pct") is not None else None
    vac_rp = por.get("vacance_pct") / 100 if por.get("vacance_pct") is not None else None
    dpe_n = str(dpe or "D").upper()
    dpe_c = ed["classe_calendrier"] or dpe_n
    tr_prix = (A.get("travaux", 0)) / A["prix"]
    copro_r = L.get("charges_copro_non_recup_an", 0) / v["loyer_pot"] if v["loyer_pot"] else 0
    note_pop = lambda t, h, bo, ma: 0 if t is None else h if t >= 0.03 else bo if t >= 0 else 0 if t > -0.03 else ma
    ecart_m = prix_vs_dvf if prix_vs_dvf is not None else 0
    rows = [
        ["Rentabilité", "Cap Rate", fmtPct(v["cap"], 2), tx(v["cap"], [[0.06, 10], [0.045, 8], [0.035, 6], [0.025, 3]]) or 1, "≥6%→10, ≥4,5%→8, ≥3,5%→6, ≥2,5%→3, sinon 1", "Faible" if v["cap"] < 0.035 else "OK"],
        ["Rentabilité", "Rendement net avant fiscalité", fmtPct(v["rend_net"], 2), tx(v["rend_net"], [[0.05, 8], [0.035, 6], [0.025, 4], [0.015, 2]]), "≥5%→8, ≥3,5%→6, ≥2,5%→4, ≥1,5%→2", "Faible" if v["rend_net"] < 0.025 else "OK"],
        ["Rentabilité", "Cash-on-Cash après impôt", fmtPct(v["coc"], 2), tx(v["coc"], [[0.08, 7], [0.05, 5], [0.03, 3], [0, 1]]), "≥8%→7, ≥5%→5, ≥3%→3, ≥0→1", "Négatif" if (v["coc"] or 0) < 0 else "OK"],
        ["Rentabilité", "Écart prix vs prix max", fmtPct(v["ecart_prix_max"], 1), tx_inv(v["ecart_prix_max"], [[0, 5], [0.10, 4], [0.25, 2]]), "≤0%→5, ≤10%→4, ≤25%→2", "Surcote" if (v["ecart_prix_max"] or 0) > 0.10 else "OK"],
        ["Sécurité CF", "DSCR", fmtX(v["dscr"]), tx(v["dscr"], [[1.25, 7], [1.10, 5], [1.00, 3]]), "≥1,25→7, ≥1,10→5, ≥1,0→3", "Risque" if (v["dscr"] if v["dscr"] is not None else INF) < 1.10 else "OK"],
        ["Sécurité CF", "Cash-flow mensuel", fmtE(v["cf_m"]), tx(v["cf_m"], [[250, 5], [0, 4], [-250, 2]]), "≥250→5, ≥0→4, ≥-250→2", "Effort" if v["cf_m"] < 0 else "OK"],
        ["Sécurité CF", "Break-even occupancy", fmtPct(v["breakeven"], 1), tx_inv(v["breakeven"], [[0.85, 3], [0.95, 2], [1.05, 1]]), "≤85%→3, ≤95%→2, ≤105%→1", "Fragile" if v["breakeven"] > 0.95 else "OK"],
        ["Financement", "LTV", fmtPct(v["ltv"], 1), tx_inv(v["ltv"], [[0.70, 4], [0.80, 3], [0.90, 2], [1.00, 1]]), "≤70%→4, ≤80%→3, ≤90%→2", "Levier" if v["ltv"] > 0.90 else "OK"],
        ["Financement", "LTC", fmtPct(v["ltc"], 1), tx_inv(v["ltc"], [[0.75, 3], [0.85, 2], [0.95, 1]]), "≤75%→3, ≤85%→2, ≤95%→1", "Levier" if v["ltc"] > 0.85 else "OK"],
        ["Financement", "Taux crédit", fmtPct(Fi.get("taux", 0.035), 2), tx_inv(Fi.get("taux", 0.035), [[0.032, 3], [0.037, 2], [0.042, 1]]), "≤3,2%→3, ≤3,7%→2, ≤4,2%→1", "Surveiller" if Fi.get("taux", 0.035) > 0.037 else "OK"],
        ["Bien", "DPE", defaut(dpe, dpe_n), {"A": 5, "B": 5, "C": 4, "D": 3, "E": 1, "F": 0, "G": 0}.get(dpe_n, 3), "A/B→5, C→4, D→3, E→1, F/G→0", "Risque DPE" if dpe_n in ("F", "G") else "OK"],
        ["Bien", "Travaux initiaux / prix", fmtPct(tr_prix, 1), tx_inv(tr_prix, [[0.05, 3], [0.10, 2], [0.20, 1]]), "≤5%→3, ≤10%→2, ≤20%→1", "Travaux élevés" if tr_prix > 0.10 else "OK"],
        ["Copro", "Charges copro / loyers", fmtPct(copro_r, 1), tx_inv(copro_r, [[0.15, 3], [0.25, 2], [0.35, 1]]), "≤15%→3, ≤25%→2, ≤35%→1", "Charges élevées" if copro_r > 0.25 else "OK"],
        ["Copro", "Impayés copro", "5.0 % (défaut)", 3, "≤5%→3, ≤10%→2, ≤15%→1", "OK"],
        ["Copro", "Travaux votés non appelés", "0 € (défaut)", 2, "≤1%→2, ≤3%→1", "OK"],
        ["Copro", "Dernier ravalement (ans)", "10 (défaut)", 2, "≤10ans→2, ≤15ans→1", "OK"],
        ["Marché", "Évolution prix 5 ans", "+5% (hyp.)", 3, "≥10%→4, ≥3%→3, ≥0→2", "OK"],
        ["Marché", "Tension locative", defaut(tension, tension or "Moyenne"), 3 if tension == "Élevée" else 2, "Élevée→3, Moyenne→2", "OK"],
        ["Marché", "Logements vacants (recensement)", "n.c." if vac_rp is None else fmtPct(vac_rp, 1), SE.note_vacance(vac_rp), "<10%→0, ≥10% → −1, ≥13% → −2 (France 7,9 %)", "Vacance élevée" if vac_rp is not None and vac_rp >= 0.10 else "—"],
        ["Marché", "Prix vs marché", fmtPct(ecart_m, 1) if prix_vs_dvf is not None else "0.0 % (défaut)", tx_inv(ecart_m, [[0, 3], [0.05, 2], [0.10, 1]]), "≤0%→3, ≤5%→2, ≤10%→1", "—"],
        ["Démographie", "Population commune — 5 ans", "n.c." if pop5 is None else fmtPct(pop5, 1), note_pop(pop5, 3, 2, -2), "≥3%→3, ≥0→2, >-3%→0, sinon −2", "Déclin" if pop5 is not None and pop5 < 0 else "—"],
        ["Démographie", "Population commune — 10 ans", "n.c.", 0, "≥3%→2, ≥0→1, >-3%→0, sinon −1", "—"],
        ["Démographie", "Vieillissement (65 ans+ pour 100 moins de 20 ans)", "n.c." if iv is None else f"{iv} · {demo.get('valeur')}", note_age, "<100→0, ≥100 → −1 (−2 si la population baisse), ≥130 → −2", "Demande fragile" if demo.get("valeur") == "fragile" else "Vieillissante" if iv is not None and iv >= 100 else "—"],
        ["Démographie", "Taux de chômage (déclaré, recensement)", "n.c." if ch is None else fmtPct(ch, 1), SE.note_chomage(ch), "≤9%→2, ≤13%→1, ≤16%→0, au-delà −1 (France 11,4 %) ; inconnu→1", "Chômage élevé" if ch is not None and ch > 0.16 else "—"],
        ["Démographie", "Part logements sociaux", "20.0 % (défaut)" if hlm is None else fmtPct(hlm, 1), SE.note_hlm(hlm if hlm is not None else 0.20), "≤25%→2, ≤40%→1", "—"],
        ["Démographie", "Indice délinquance", "1.00 (défaut)", 2, "≤1→2, ≤1,3→1", "OK"],
        ["Démographie", "Transport (min à pied)", "8 (défaut)", 1, "≤10min→1", "—"],
        ["DPE/Régl.", "DPE réglementaire", defaut(dpe, dpe_c), 3 if dpe_c in "ABCD" else 1 if dpe_c == "E" else 0, "A-D→3, E→1, F/G→0",
         f"Recalculé (DPE {dpe_n}, facteur 1,7)" if ed["recalcule"] else "—"],
        ["DPE/Régl.", "Risque Géorisques", "Modéré (défaut)", 2, "Faible/Modéré→2, Fort→0", "OK"],
    ]
    if not noter:      # la notation est réglée pour un logement en France : ailleurs, elle n'aurait pas de sens
        rows = []
    total = sum(r[3] for r in rows)
    cats = {}
    for r in rows:
        c = cats.setdefault(r[0], {"nom": r[0], "score": 0, "max": MAXES[r[0]], "lignes": []})
        c["score"] += r[3]
        c["lignes"].append({"lib": r[1], "val": r[2], "pts": r[3], "bareme": r[4], "statut": r[5],
                            "cls": "small" if r[5] in ("OK", "—", "-") else "flag"})
    cl = list(cats.values())
    for c in cl:
        c["poids"] = f"{round(c['max'])} %"

    # ── synthèse : renderHeadlineAnalyste + investSyntheseDeterministe
    cf, irr = v["cf_m"], v["tri"]
    dscr = v["dscr"] if v["dscr"] is not None else INF  # sans emprunt, la dette est couverte
    if not noter:
        apres = "avant impôt" if etranger and not X.get("taux_impot_global") else "après impôt"
        cls, icon = ("go", "✅") if dscr >= 1.20 and cf >= 0 else ("warn", "⚠️") if dscr >= 1.0 and cf >= -0.1 * v["loyer_pot"] / 12 else ("no", "🛑")
        lib = {"go": "Le projet s'autofinance aux hypothèses retenues", "warn": "Équilibre fragile aux hypothèses retenues",
               "no": "Les loyers ne couvrent pas le projet aux hypothèses retenues"}[cls]
        msg = (f"<strong>{lib}</strong> — cash-flow {fmtE(cf)}/mois {apres}" + (f", DSCR {fmtX(dscr)}" if v["dscr"] is not None else ", sans emprunt")
               + (f", TRI {fmtPct(irr, 1)} sur {hz_n} ans" if irr is not None else "") + "."
               + (" <strong>Bien hors de France : prix et loyer non vérifiés, aucune donnée comparable. Lisez la réserve.</strong>" if etranger else
                  " Prix non comparé à des ventes similaires : lisez la section sur ce que l'étude ne vérifie pas."))
    elif total >= 65 and dscr >= 1.20 and cf >= 0:
        cls, icon = "go", "✅"
        msg = (f"<strong>Feu vert investisseur</strong> — score {total}/100, " + (f"TRI {fmtPct(irr, 1)} sur {hz_n} ans, " if irr is not None else "")
               + f"cash-flow {fmtE(cf)}/mois positif, DSCR {fmtX(dscr)} confortable. À négocier le prix pour optimiser.")
    elif total >= 50 or (dscr >= 1.10 and cf > -200):
        cls, icon = "warn", "⚠️"
        iss = ([f"DSCR {fmtX(dscr)} juste"] if dscr < 1.20 else []) + ([f"effort d'épargne {fmtE(abs(cf))}/mois"] if cf < 0 else []) \
            + ([f"prix {fmtPct(v['ecart_prix_max'], 0)} au-dessus du prix max"] if (v["ecart_prix_max"] or 0) > 0.10 else []) \
            + ([f"DPE {ed['libelle']} interdit en {ed['echeance']}"] if ed["risque"] == "interdit_during" else [])
        msg = f"<strong>Dossier à négocier</strong> — score {total}/100" + (f", TRI {fmtPct(irr, 1)}" if irr is not None else "") \
              + f". Points à travailler : {', '.join(iss) if iss else 'marges serrées, peu de coussin'}."
    else:
        cls, icon = "no", "🛑"
        bl = ([f"DSCR {fmtX(dscr)} sous le seuil bancaire"] if dscr < 1.10 else []) + ([f"effort d'épargne {fmtE(abs(cf))}/mois"] if cf < -300 else []) \
            + ([f"TRI {fmtPct(irr, 1)} insuffisant"] if irr is not None and irr < 0.03 else []) \
            + ([f"DPE {ed['libelle']} interdit location"] if ed["risque"] == "interdit_now" else [])
        msg = f"<strong>Dossier à abandonner ou refondre</strong> — score {total}/100. Bloquants : {', '.join(bl) if bl else 'rentabilité et sécurité insuffisantes'}."
    headline = f'<div class="ha-icon">{icon}</div><div>{msg}</div>'

    Fp = lambda x, d=1: "—" if x is None else virg(f"{x * 100:.{d}f}") + " %"
    alertes = []
    if dscr < 1.10:
        alertes.append((100, f"<strong>Dette non couverte</strong> — DSCR {virg(fmtX(dscr))} : les loyers couvrent {dscr * 100:.0f} % de l'annuité, contre 1,20 attendu par la plupart des banques."))
    if cf < 0:
        alertes.append((95, f"<strong>Effort d'épargne mensuel</strong> — {fmtE(abs(cf))} à sortir chaque mois, soit {fmtE(abs(v['cf_an']) * hz_n)} sur {hz_n} ans, en plus des {fmtE(v['apport'])} d'apport."))
    if irr is not None and irr < 0:
        alertes.append((90, f"<strong>Rendement négatif</strong> — TRI {Fp(irr)} à {hz_n} ans ; capital récupéré : {Fp(v['cash_multiple'], 0)} de l'apport (multiple {virg(fmtX(v['cash_multiple']))})."))
    if v["breakeven"] > 1:
        alertes.append((80, f"<strong>Point mort hors d'atteinte</strong> — il faudrait {Fp(v['breakeven'], 0)} d'occupation pour équilibrer : impossible aux hypothèses actuelles."))
    if 1.10 <= dscr < 1.25:
        alertes.append((75, f"<strong>Couverture de dette juste</strong> — DSCR {virg(fmtX(dscr))}, sous le seuil confortable de 1,25. Prévoyez un coussin de trésorerie."))
    if loyer_vs is not None and loyer_vs > 0.15:
        alertes.append((65, f"<strong>Loyer optimiste</strong> — {Fp(loyer_vs)} au-dessus du marché local : l'hypothèse locative fragilise toute la projection."))
    if v["ltv"] > 0.9:
        alertes.append((50, f"<strong>Endettement élevé</strong> — LTV {Fp(v['ltv'], 0)} : peu de marge en cas de baisse des prix."))
    alertes = [t for _, t in sorted(alertes, key=lambda a: -a[0])]
    forces = []
    if noter and prix_vs_dvf is not None and abs(prix_vs_dvf) < 0.05:
        forces.append(f"Prix cohérent avec le marché — {Fp(prix_vs_dvf)} d'écart à la médiane DVF ({fmtE(dvf_med)}/m²).")
    if loyer_vs is not None and abs(loyer_vs) < 0.05:
        forces.append(f"Loyer aligné sur le marché ({Fp(loyer_vs)}) : hypothèse locative prudente.")
    hauts = [c["nom"] for c in cl if c["max"] and c["score"] / c["max"] >= 0.8]
    if hauts:
        forces.append(f"Notation au plus haut sur : {', '.join(hauts)}.")
    faibles = " · ".join(f"{c['nom']} {c['score']}/{c['max']}" for c in sorted(cl, key=lambda c: c["score"] / c["max"])[:3])
    constat = ("indicateurs majoritairement favorables" if total >= 65 else "indicateurs contrastés" if total >= 50
               else "indicateurs majoritairement défavorables")
    if not noter:
        constat, faibles = None, None
    opti = sc[2]["_cf"]
    srcs = ["DVF"] if dvf_med else []
    for k, lib in (("loyers_annonce", "DHUP"), ("dpe", "ADEME"), ("taxe_fonciere", "DGFiP"), ("population", "INSEE")):
        if (pub.get(k) or {}).get("etat") == "ok":
            srcs.append(lib)
    S = []
    S.append({"cle": "synthese", "titre": "Synthèse", "headline": headline, "scenarios": sc,
              "effort": fmtE(v["effort"]) if v["effort"] > 0 else None, "effort_annees": v["effort_annees"], "bascule": v["bascule"],
              "point_mort": fmtE(v["point_mort"]) if v["point_mort"] > 0 else None,
              "marge_point_mort": (("+" if v["marge_point_mort"] >= 0 else "−") + f"{abs(v['marge_point_mort']) * 100:.0f} %") if v["marge_point_mort"] is not None else None,
              "score": total if noter else None, "constat": constat, "faibles": faibles,
              "verdict": [["Cash-flow mensuel net", f"<strong>{fmtE(cf)}</strong>"],
                          ["Rendement net-net", f"<strong>{Fp(ind['rendement_net_net'], 2)}</strong>"],
                          [f"TRI à {hz_n} ans", f"<strong>{Fp(irr)}</strong>"],
                          ["Prix au m²", fmtE(prix_m2_hors) + (f" ({'+' if prix_vs_dvf >= 0 else ''}{Fp(prix_vs_dvf)} par rapport à la {dvf_lib})" if prix_vs_dvf is not None else "")],
                          ["DSCR", virg(fmtX(dscr))]],
              "alertes": alertes, "forces": forces,
              "phrase_scen": None if not noter and opti >= 0 else f"Même au scénario optimiste, le cash-flow annuel reste {'négatif' if opti < 0 else 'positif'}.",
              "sources_methode": ", ".join(srcs) if srcs else "aucune interrogée"})

    # ── hypothèses face au marché : investValidationRows
    val = []
    lect = lambda e: "—" if e is None else ("cohérent avec le marché" if abs(e) <= 0.05 else ("au-dessus du marché" if e > 0 else "sous le marché") + (" — écart marqué" if abs(e) > 0.15 else ""))
    fe = lambda e: "—" if e is None else ("+" if e >= 0 else "−") + f"{abs(e) * 100:.0f} %"
    if loyer_marche:
        val.append(["Loyer retenu", f"{fmtE(L['loyer_mensuel_hc'])}/mois", f"{fmtE(loyer_marche)}/mois (DHUP, {esc(la['detail'].get('commune', ''))})", fe(loyer_vs), lect(loyer_vs)])
    if dvf_med:
        val.append(["Prix au m²", f"{fmtE(prix_m2_hors)}/m²", f"{fmtE(dvf_med)}/m² ({dvf_lib})", fe(prix_vs_dvf), lect(prix_vs_dvf)])
    if noter and v["loyer_pot"]:
        val.append(["Charges de copropriété", f"{copro_r * 100:.0f} % des loyers", "≤ 25 % (repère)", "—",
                    "faibles" if copro_r <= 0.15 else "dans la norme" if copro_r <= 0.25 else "élevées"])
    if val:
        S.append({"cle": "validation", "titre": "Hypothèses face au marché", "lignes": val})

    # ── analyse rédigée : investBlocsAnalyse
    nb_p = b.get("pieces")
    type_t = "studio" if nb_p == 1 else (f"T{nb_p}" if nb_p else (b.get("type") or "logement"))
    usage = "investissement locatif"
    nature = f"{type_t} {b.get('type') or ''}"
    if not noter:
        n_lots = len(L.get("lots") or [])
        nature = (prep["nom_type"][0].upper() + prep["nom_type"][1:]) + (f", {n_lots} lots," if n_lots > 1 else "")
    loyer_str = (f" Loyer mensuel {fmtE(L['loyer_mensuel_hc'])} " + ((f"(au-dessus du marché DHUP de {fmtPct(abs(loyer_vs), 0)})" if loyer_vs > 0.05 else
                 f"(sous le marché DHUP de {fmtPct(abs(loyer_vs), 0)})" if loyer_vs < -0.05 else "(aligné sur le marché DHUP)") if loyer_vs is not None else "") + ".")
    situation = [f"{nature}{f' de <strong>{fmt(surface)} m²</strong>' if surface or noter else ''} à <strong>{esc(ville)}</strong>, prix d'achat <strong>{fmtE(A['prix'])}</strong>"
                 + (f" ({fmtE(prix_m2)}/m² coût total)" if prix_m2 else "")
                 + f". Financement : <strong>{fmtE(v['apport'])} d'apport ({round(v['apport'] / A['prix'] * 100)} %)</strong> + <strong>{fmtE(ind['emprunt'])} emprunté</strong>"
                 + f" sur {Fi.get('duree_ans', 20)} ans à {fmtPct(Fi.get('taux', 0.035), 2)} → mensualité {fmtE(ind['mensualite'] + ind['assurance_mensuelle'])}/mois.",
                 f"Usage : <strong>{usage}</strong> en <strong>{esc(regime)}</strong>.{loyer_str}" + (f" DPE {esc(ed['libelle'])}" + (f" (interdiction location {ed['echeance']})" if ed["echeance"] else "")
                    + (" — classe recalculée au facteur électrique 1,7 (arrêté du 19 août 2026), estimation sans nouveau DPE" if ed["recalcule"] else "")
                    + "." if dpe else "")
                 + f" Détention projetée <strong>{hz_n} ans</strong>, appréciation {fmtPct(H['appreciation']['ct'])} CT / {fmtPct(H['appreciation']['mt'])} MT / {fmtPct(H['appreciation']['lt'])} LT."]
    blocs = [{"titre": None, "surtitre": "Ce dossier tient-il la route ?", "cls": cls, "headline": headline, "paragraphes": situation}]
    goL, goC = ({"go": "Autofinancé", "warn": "Équilibre fragile", "no": "Déficitaire"}[cls], cls) if not noter else (("Feu vert sous réserve de négociation", "go") if total >= 65 else ("À regarder de près", "warn") if total >= 50 else ("Dossier risqué", "no"))
    tri_a = lambda a: fmtPct(annees[a - 1]["tri"], 1) if len(annees) >= a and annees[a - 1]["tri"] is not None else "—"
    p1 = [f"<strong>{esc(ville)}</strong> · {esc(b.get('type') or 'appartement')}{f' · score <strong>{total}/100</strong>' if noter else ''}. {term('IRR')} projeté à <strong>10 ans</strong> {tri_a(10)} · à <strong>15 ans</strong> {tri_a(15)} · à <strong>20 ans</strong> {tri_a(20)}. Patrimoine net à {hz_n} ans <strong>{fmtE(v['patrimoine'])}</strong>, {term('cash multiple')} <strong>{fmtX(v['cash_multiple']) + '×' if v['cash_multiple'] else '—'}</strong>."]
    if cf >= 0 and dscr >= 1.20:
        p1.append(f"Le bien <strong>s'autofinance</strong> : {term('cash-flow')} mensuel positif ({fmtE(cf)}/mois) et {term('DSCR')} {fmtX(dscr)} confortable. La dette est largement couverte par les loyers.")
    elif cf < 0 and dscr < 1.10:
        p1.append(f"<strong>Effort d'épargne mensuel et dette fragile</strong> : {term('cash-flow')} {fmtE(cf)}/mois, {term('DSCR')} {fmtX(dscr)}. Risque sérieux en cas de vacance ou hausse de taux.")
    else:
        p1.append(f"{term('Cash-flow')} {fmtE(cf)}/mois et {term('DSCR')} {fmtX(dscr)} — situation à surveiller. " + ("La couverture de la dette est juste, prévoyez un coussin." if dscr < 1.20 else "Effort d'épargne acceptable si vous misez sur la plus-value."))
    lev = v["levier"]
    if lev is not None and lev >= 1.2:
        p1.append(f"<strong>Effet de {term('levier')} favorable</strong> ({fmtX(lev)}× le {term('Cap Rate')}) : la dette amplifie votre rendement.")
    elif lev is not None and lev < 1:
        p1.append(f"<strong>Effet de {term('levier')} négatif</strong> ({fmtX(lev)}×) : la dette vous coûte plus qu'elle ne rapporte. À taux 0,5 pt plus bas, cela peut basculer favorablement : surveillez les conditions de crédit.")
    elif noter and prix_vs_dvf is not None:
        p1.append(f"Prix d'achat {'+' + fmtPct(prix_vs_dvf, 1) + ' au-dessus' if prix_vs_dvf >= 0 else fmtPct(prix_vs_dvf, 1) + ' sous'} la médiane DVF ({fmtE(dvf_med)}/m²). " + ("Surcote significative — négocier impératif." if prix_vs_dvf > 0.10 else "Cohérent avec le marché local."))
    if ed["risque"] == "interdit_now":
        p1.append(f"<strong>Alerte réglementaire DPE {ed['libelle']} :</strong> location interdite depuis {ed['echeance']}. Travaux de rénovation énergétique à budgéter avant mise en location.")
    elif ed["risque"] == "interdit_during":
        reno = f" (~{fmtE(450 * surface)})" if surface else ""
        p1.append(f"<strong>Risque DPE {ed['libelle']} :</strong> interdit en {ed['echeance']}, soit dans la durée de détention. Soit vous rénovez{reno}, soit vous sortez avant.")
    if ed["recalcule"] and DR.phrase_calendrier(ed):
        p1.append(DR.phrase_calendrier(ed))
    cond = []
    if loyer_vs is not None and loyer_vs > 0.08:
        cond.append(f"⚠️ loyer {fmtPct(loyer_vs, 0)} au-dessus du marché DHUP — confirmer avec des comparables")
    elif loyer_vs is not None and loyer_vs < -0.05:
        cond.append(f"✓ loyer conservateur ({fmtPct(loyer_vs, 0)} sous le marché)")
    if v["marge_secu"] is not None and v["marge_secu"] < -0.05:
        cond.append(f"⚠️ prix trop élevé pour un {term('cash-flow')} positif — négocier sous {fmtE(v['prix_max_cf'])}")
    elif v["marge_secu"] is not None and v["marge_secu"] > 0.05:
        cond.append(f"✓ marge de sécurité confortable sur le prix ({fmtPct(v['marge_secu'], 0)})")
    if v["breakeven"] > 0.92:
        cond.append(f"⚠️ {term('break-even occupancy')} serré ({fmtPct(v['breakeven'], 0)}) — sensible à la vacance")
    trav = v["ind"]["travaux_avec_imprevus"]  # l'appli cite les travaux imprévus compris (fin_travauxImp)
    if trav > A["prix"] * 0.15:
        cond.append(f"⚠️ travaux lourds ({fmtPct(trav / A['prix'], 0)} du prix) — chiffrer précisément")
    elif trav > 0:
        cond.append(f"✓ travaux modérés ({fmtE(trav)})")
    if cf < 0:
        cond.append(f"⚠️ effort d'épargne {fmtE(abs(cf))}/mois pendant le crédit")
    if cond:
        p1.append("<strong>Conditions de validité :</strong><br>" + "<br>".join(f"&nbsp;&nbsp;{c}" for c in cond))
    blocs.append({"titre": "1. Verdict global", "badge": goL, "badge_cls": goC, "paragraphes": p1})

    ltv = v["ltv"] * 100
    p2 = [f"<strong>Plan de financement :</strong> {fmtE(ind['cout_total'])} de coût total dont {fmtE(ind['emprunt'])} empruntés ({term('LTV')} {fmtX(ltv)} % du prix, {term('LTC')} {fmtX(v['ltc'] * 100)} % du coût total). Apport {v['apport'] / A['prix'] * 100:.0f} % du prix."]
    if ltv > 90:
        p2.append(f"<strong>{term('Levier')} élevé</strong> ({term('LTV')} {fmtX(ltv)} %) : peu d'apport, mensualité maximisée mais sensibilité forte aux taux. La banque exigera probablement une couverture renforcée.")
    elif ltv < 70:
        p2.append(f"<strong>{term('Levier')} maîtrisé</strong> ({term('LTV')} {fmtX(ltv)} %) : bon coussin, mais l'apport mobilisé est immobilisé dans le bien.")
    else:
        p2.append(f"{term('Levier')} dans la fourchette standard ({term('LTV')} {fmtX(ltv)} %).")
    p2.append(f"Mensualité {term('PITI')} {fmtE(ind['mensualite'] + ind['assurance_mensuelle'])}, soit {fmtE(v['annuite'])}/an de service de la dette. Coût total des intérêts sur {Fi.get('duree_ans', 20)} ans : <strong>{fmtE(v['interets_totaux'])}</strong>"
              + (" — supérieur au capital emprunté, conséquence d'une longue durée." if v["interets_totaux"] > ind["emprunt"] else "."))
    blocs.append({"titre": "2. Structure de financement", "paragraphes": p2})

    cap = v["cap"] * 100
    p3 = [f"<strong>{term('Cap Rate')} {fmtX(cap)} %</strong> et rendement net <strong>{fmtX(v['rend_net'] * 100)} %</strong>. "
          + ("" if not noter else "Très bon rendement opérationnel pour l'immobilier français résidentiel." if cap >= 5 else "Rendement correct mais sans marge — la moindre vacance pèse vite." if cap >= 3.5 else "Rendement faible : justifier par une plus-value attendue ou une stratégie patrimoniale."),
          f"Sur {hz_n} ans, l'{term('IRR')} projeté ressort à <strong>{'n/c' if irr is None else fmtPct(irr, 1)}</strong>"
          + (" — performance solide" if irr is not None and irr >= 0.08 else ", correcte mais pas spectaculaire" if irr is not None and irr >= 0.04 else ", en deçà des standards" if irr is not None else "")
          + f". {term('Cash multiple')} {fmtX(v['cash_multiple']) + '×' if v['cash_multiple'] else '—'} : vous récupérez {fmtX(v['cash_multiple']) if v['cash_multiple'] else '?'} fois votre apport ({term('cash-flow')}s cumulés + revente)."]
    if lev is not None:
        p3.append(f"{term('Levier')} financier <strong>{fmtX(lev)}×</strong> : " + ("la dette amplifie votre rendement de façon significative — c'est tout l'intérêt de l'effet de levier" if lev >= 1.5 else "effet de levier neutre à légèrement positif" if lev >= 1 else f"la dette diminue votre rendement par rapport à un achat cash — taux de crédit > {term('Cap Rate')}") + ".")
    p3.append(f"{term('Break-even occupancy')} <strong>{fmtPct(v['breakeven'], 0)}</strong> : il faut louer au moins {fmtPct(v['breakeven'], 0)} du temps pour couvrir charges + dette. "
              + ("Marge de sécurité confortable." if v["breakeven"] < 0.85 else "Marge serrée, attention aux périodes de vacance." if v["breakeven"] < 0.95 else "Marge quasi inexistante — risque réel."))
    blocs.append({"titre": "3. Rentabilité & performance projetée", "paragraphes": p3})

    p5 = []
    if loyer_m2_marche:
        p5.append(f"Loyer marché DHUP : <strong>{loyer_m2_marche:.2f} €/m²</strong> à {esc(la['detail'].get('commune', ville))}. Sur {fmt(louee)} m²{' loués' if louee != surface else ''}, cela donne {fmtE(loyer_marche)}/mois. "
                  + (f"Votre hypothèse à {fmtE(L['loyer_mensuel_hc'])} surcote de {fmtPct(loyer_vs, 1)} — risque de vacance ou d'encadrement." if loyer_vs > 0.10
                     else f"Votre hypothèse à {fmtE(L['loyer_mensuel_hc'])} sous-cote — marge à exploiter." if loyer_vs < -0.05 else "Votre hypothèse est alignée sur le marché."))
    d_pub = pub.get("dpe") or {}
    if d_pub.get("etat") == "ok":
        dd = d_pub.get("detail") or {}
        cep = (dd.get("reclassement") or {}).get("dpe_cep")
        p5.append(f"DPE publié à l'adresse dans la base de l'ADEME : <strong>{esc(d_pub['valeur'])}</strong>" + (f", énergie primaire {fmt(cep)} kWh/m²/an" if cep is not None else "") + (f", diagnostic n° {esc(dd.get('numero'))}" if dd.get("numero") else "") + ".")
    if tendue:
        p5.append("<strong>Zone tendue</strong> (zonage TLV) : encadrement de l'évolution annuelle des loyers et taxe sur logements vacants. Vérifier si la commune applique aussi le plafond loyer médian.")
    if ed["echeance"]:
        p5.append(f"DPE {ed['libelle']} : " + {"interdit_now": f"<strong>déjà interdit à la location</strong> ({ed['echeance']})",
                                               "interdit_during": f"<strong>interdit en {ed['echeance']}</strong> (avant fin de détention)"}.get(
                                                   ed["risque"], f"OK durant l'horizon (interdit {ed['echeance']})") + ".")
    if p5:
        blocs.append({"titre": "5. Quartier & environnement", "paragraphes": p5})

    dmin, cfmin = min((x["_dscr"] if x["_dscr"] is not None else INF) for x in sc), min(x["_cf"] for x in sc)
    p6 = [f"<strong>Stress test :</strong> dans le scénario prudent (loyer −10 %, taux +0,75 pt, vacance 10 %), {term('DSCR')} descend à {sc[0]['dscr']} et {term('cash-flow')} {sc[0]['cf']}/an."]
    if dmin < 1.0:
        p6.append("<strong>La dette n'est pas couverte</strong> dans le scénario prudent — le bien ne se finance pas seul en cas de stress. Apport supplémentaire ou taux meilleur indispensables.")
    elif dmin < 1.10:
        p6.append(f"Dette tout juste couverte en stress ({term('DSCR')} min {fmtX(dmin)}) — fragile, prévoyez un coussin de trésorerie.")
    else:
        p6.append(f"Dette couverte dans tous les scénarios ({term('DSCR')} min {fmtX(dmin)}). Robustesse confirmée.")
    if cfmin < 0:
        p6.append(f"Effort d'épargne possible : jusqu'à {fmtE(abs(cfmin))}/an dans le pire cas.")
    blocs.append({"titre": "6. Résistance aux scénarios", "paragraphes": p6})

    decision = ("Très bonne opportunité" if total >= 80 else "Bon dossier, à négocier" if total >= 65 else "Moyen, vigilance" if total >= 50
                else "Risqué" if total >= 35 else "À éviter sauf stratégie spéciale")
    if noter:
        tri_c = sorted(cl, key=lambda c: c["score"] / c["max"])
        p7 = [f"<strong>Score {total}/100 — {decision}.</strong> La pondération suit la doctrine investisseur : rentabilité (30 pts) + sécurité du cash-flow (15) priment sur la qualité du bien (10) et l'environnement (10+10).",
              f"<strong>Point faible :</strong> {tri_c[0]['nom'].lower()} ({tri_c[0]['score'] / tri_c[0]['max'] * 100:.0f} %). C'est le levier prioritaire d'amélioration ou de négociation.",
              f"<strong>Point fort :</strong> {tri_c[-1]['nom'].lower()} ({tri_c[-1]['score'] / tri_c[-1]['max'] * 100:.0f} %)."]
        blocs.append({"titre": "7. Notation détaillée", "paragraphes": p7})
    S.append({"cle": "analyse", "titre": "Analyse rédigée", "blocs": blocs})

    # ── tableaux chiffrés
    S.append({"cle": "chiffresCles", "titre": "Chiffres clés", "lignes": ([["Score global", f"{total} / 100"]] if noter else []) + [
        [f"TRI {hz_n} ans", fmtPct(irr, 1)], ["Cash-flow / mois", fmtE(cf)], ["DSCR", fmtX(dscr)],
        ["Cap rate", fmtPct(v["cap"])], ["Cash-on-cash", fmtPct(v["coc"])], ["Coût total / m²", fmtE(prix_m2)],
        ["Cash multiple", "×" + fmtX(v["cash_multiple"]) if v["cash_multiple"] is not None else "—"]]
        + ([["Point mort de revente", f"{fmtE(v['point_mort'])} <span class=\"small\">(marge {S[0]['marge_point_mort']})</span>"]] if v["point_mort"] > 0 else [])})
    lus, injectes = prep.get("lus") or {}, prep.get("injectes") or {}

    def saisi(bloc, k):
        cle = f"{bloc}.{k}"
        if cle in lus:
            page = (lus[cle] or {}).get("page")
            return "Dossier" + (f", p. {page}" if page else "")
        return esc(injectes[cle]) if cle in injectes else "Saisie" if k in (p.get(bloc) or {}) else "Défaut"
    hl = lambda k: L[k] if L.get(k) is not None else H[k]
    vac_pct = (L["vacance_mois"] if L.get("vacance_mois") is not None else H["vacance_mois"]) / 12
    hyp = [["Prix d'achat FAI", fmtE(A["prix"]), saisi("achat", "prix")], ["Surface", f"{fmt(surface)} m²", saisi("bien", "surface")],
           ["État à l'achat", "Neuf / VEFA" if A.get("neuf") else "Ancien", saisi("achat", "neuf")],
           ["Frais de notaire", fmtPct((ind["cout_total"] - A["prix"] - ind["travaux_avec_imprevus"] - A.get("meubles", 0) - A.get("frais_agence", 0) - Fi.get("frais_dossier_garantie", 0) - ind["frais_mode_achat"]) / A["prix"], 1), saisi("achat", "frais_notaire")],
           ["Travaux initiaux", fmtE(A.get("travaux", 0)), saisi("achat", "travaux")]]
    if ind["mode_achat_detail"]:
        hyp.insert(4, ["Mode d'achat", f"{FA.LIBELLES[A['mode']]} — frais propres {fmtE(ind['frais_mode_achat'])}", saisi("achat", "mode")])
    if A.get("meubles"):
        hyp.append(["Mobilier", fmtE(A["meubles"]), "Saisie"])
    hyp += [["Apport", fmtE(v["apport"]), saisi("financement", "apport")], ["Taux du crédit", fmtPct(Fi.get("taux", 0.035), 2), saisi("financement", "taux")],
            ["Durée du crédit", f"{Fi.get('duree_ans', 20)} ans", saisi("financement", "duree_ans")],
            ["Assurance emprunteur", fmtPct(Fi.get("assurance_taux", 0.003), 2), saisi("financement", "assurance_taux")],
            ["Frais bancaires / garantie", fmtE(Fi.get("frais_dossier_garantie", 0)), saisi("financement", "frais_dossier_garantie")],
            ["Loyer mensuel HC", fmtE(L["loyer_mensuel_hc"]), saisi("location", "loyer_mensuel_hc")], ["Vacance", fmtPct(vac_pct, 1), saisi("location", "vacance_mois")],
            ["Impayés", fmtPct(hl("impayes_pct"), 1), saisi("location", "impayes_pct")],
            ["Gestion locative", fmtPct(L.get("gestion_pct", 0), 1), saisi("location", "gestion_pct")],
            ["Frais de relocation", f"{fmt(hl('relocation_mois'))} mois tous les {fmt(hl('duree_occupation_ans'))} ans", saisi("location", "relocation_mois")],
            ["Taxe foncière", fmtE(L.get("taxe_fonciere", 0)), "Estimation DGFiP (taux communal)" if L.get("taxe_fonciere_estimation") else saisi("location", "taxe_fonciere")],
            ["Charges de copropriété", fmtE(L.get("charges_copro_non_recup_an", 0)) + "/an", saisi("location", "charges_copro_non_recup_an")],
            ["Assurance propriétaire non occupant", fmtE(L.get("assurance_pno", 0)) + "/an", saisi("location", "assurance_pno")],
            ["Hausse des charges", fmtPct(H["hausse_copro"], 1) + "/an", saisi("projection", "hausse_copro")],
            ["Entretien", fmtPct(L.get("entretien_pct", H["entretien_pct_loyer"]), 1), saisi("location", "entretien_pct")],
            ["CapEx", fmtPct(hl("capex_pct"), 1), saisi("location", "capex_pct")],
            ["Assurance loyers impayés", fmtPct(hl("gli_pct"), 1), saisi("location", "gli_pct")]]
    cd = ind["charges_detail"]
    if cd["cfe"]:
        hyp.append(["CFE", fmtE(cd["cfe"]) + "/an", saisi("location", "cfe")])
    if cd["comptable"]:
        hyp.append(["Expert-comptable", fmtE(cd["comptable"]) + "/an", saisi("location", "comptable")])
    if A.get("travaux"):
        hyp.insert(6 if ind["mode_achat_detail"] else 5, ["Imprévus sur travaux", fmtPct(ind["travaux_avec_imprevus"] / A["travaux"] - 1, 0), saisi("achat", "imprevus_pct")])
    if dpe:
        hyp.append(["DPE", esc(dpe), "Saisie" if b.get("dpe") else "ADEME (base DPE)"])
    pj = p.get("projection") or {}
    app_or = lambda k: injectes.get(f"projection.appreciation.{k}") or ("Saisie" if k in (pj.get("appreciation") or {}) else "Défaut")
    hyp += [["Indexation des loyers (IRL)", fmtPct(H["revalorisation_loyer"], 1) + "/an", saisi("projection", "revalorisation_loyer")],
            ["Appréciation court terme", fmtPct(H["appreciation"]["ct"], 1) + "/an", app_or("ct")],
            ["Appréciation moyen terme", fmtPct(H["appreciation"]["mt"], 1) + "/an", app_or("mt")],
            ["Appréciation long terme", fmtPct(H["appreciation"]["lt"], 1) + "/an", app_or("lt")],
            ["Frais de vente", fmtPct(H["frais_vente"], 1), saisi("projection", "frais_vente")], ["Horizon", f"{hz_n} ans", saisi("projection", "horizon")],
            ["Régime fiscal", regime, saisi("fiscalite", "regime")], ["Taux marginal", fmtPct(ind["taux_marginal"], 0), saisi("fiscalite", "tmi")]]
    if etranger:
        noms = {"Frais de notaire": "Frais d'acquisition", "Indexation des loyers (IRL)": "Indexation des loyers", "Prix d'achat FAI": "Prix d'achat"}
        hyp = [[noms.get(x[0], x[0])] + x[1:] for x in hyp]
        hyp[-1] = ["Taux d'impôt global", fmtPct(ind["taux_marginal"], 1), saisi("fiscalite", "taux_impot_global")]
    S.append({"cle": "hypotheses", "titre": "Hypothèses & sources", "lignes": hyp})
    S.append({"cle": "bien", "titre": "Le bien & l'opération", "lignes": [x for x in [
        ["Adresse", esc(adresse)], ["Prix d'achat (FAI)", fmtE(A["prix"])], ["Surface", f"{fmt(surface)} m²"], ["Coût total / m²", fmtE(prix_m2)],
        ["Loyer mensuel HC", fmtE(L["loyer_mensuel_hc"]) + (f" ({'+' if loyer_vs >= 0 else ''}{fmtPct(loyer_vs, 0)} vs marché DHUP)" if loyer_vs is not None else "")],
        ["DPE", esc(dpe or "—")], ["Horizon", f"{hz_n} ans"], ["Régime fiscal", esc(regime)]]]})
    S.append({"cle": "financement", "titre": "Plan de financement", "lignes": [
        ["Apport personnel", fmtE(v["apport"])], ["Montant emprunté", fmtE(ind["emprunt"])], ["LTV", fmtPct(v["ltv"])],
        ["Taux", fmtPct(Fi.get("taux", 0.035), 2)], ["Durée", f"{Fi.get('duree_ans', 20)} ans"],
        ["Mensualité totale", fmtE(ind["mensualite"] + ind["assurance_mensuelle"])], ["Intérêts totaux", fmtE(v["interets_totaux"])],
        ["Coût total acquisition", fmtE(ind["cout_total"])]]})
    S.append({"cle": "rentabilite", "titre": "Rentabilité & TRI", "lignes": [
        ["Cap rate", fmtPct(v["cap"])], ["Rendement net", fmtPct(v["rend_net"])], ["Cash-on-cash", fmtPct(v["coc"])], ["Cash-flow / mois", fmtE(cf)],
        ["DSCR", fmtX(dscr)], ["Seuil d'occupation", fmtPct(v["breakeven"])], ["Effet de levier", "×" + fmtX(lev) if lev is not None else "—"],
        [f"TRI {hz_n} ans", fmtPct(irr, 1)], ["Cash multiple", "×" + fmtX(v["cash_multiple"]) if v["cash_multiple"] is not None else "—"]]})
    cum, lignes_t = 0, []
    for x in annees:
        cum += x["cash_flow"]
        lignes_t.append([str(x["annee"]), fmtE(x["loyers"]), fmtE(x["charges"]), fmtE(x["cash_flow"]), fmtE(cum), fmtE(x["capital_restant"]),
                         fmtE(x["valeur_bien"] - x["capital_restant"] + cum)])
    S.append({"cle": "tresorerie", "titre": "Trésorerie année par année", "annees": lignes_t})
    S.append({"cle": "patrimoine", "titre": "Patrimoine & projection", "lignes": [
        ["Patrimoine net à l'horizon", fmtE(v["patrimoine"])], ["Patrimoine net (€ d'aujourd'hui)", fmtE(v["patrimoine_reel"])],
        ["Revente nette", fmtE(v["revente"])], ["Cash-flows cumulés", fmtE(v["cum"])]]})
    pv = annees[-1]["plus_value"]
    PV = F["plus_value"]
    ir = pv["brute"] * (1 - pv["abattement_ir"]) * PV["taux_ir"]
    taux_ps = F["prelevements_sociaux"]["plus_value"]["valeur"]
    ps = pv["brute"] * (1 - pv["abattement_ps"]) * taux_ps
    S.append({"cle": "fiscalite", "titre": "Fiscalité & plus-value", "lignes": [
        ["TMI", fmtPct(ind["taux_marginal"], 0)], ["Régime", esc(regime)], ["Plus-value brute", fmtE(pv["brute"])],
        [f"Impôt IR ({PV['taux_ir'] * 100:.0f} %)", fmtE(ir)],
        ["Prélèvements sociaux (" + virg(f"{taux_ps * 100:.1f}") + " %)", fmtE(ps)],
        ["Surtaxe", fmtE(pv["surtaxe"])], ["Impôt total sur plus-value", fmtE(pv["impot"])]]})
    if etranger:
        S[-1]["lignes"] = [["Taux d'impôt global sur le revenu net", fmtPct(ind["taux_marginal"], 1) if X.get("taux_impot_global") else "non fourni : résultats avant impôt"],
                           ["Plus-value brute à l'horizon", fmtE(pv["brute"])],
                           ["Taux d'impôt sur la plus-value", fmtPct(X["taux_impot_plus_value"], 1) if X.get("taux_impot_plus_value") else "non fourni : aucun impôt compté"],
                           ["Impôt sur la plus-value", fmtE(pv["impot"])], ["Impôt français et convention fiscale", "non traités"]]
    S.append({"cle": "scenarios", "titre": "Scénarios & analyse de risque", "scenarios": sc, "paragraphes": p6})

    # ── sensibilité prix × taux (investSensibilite("irr")) : chaque case relance le moteur
    t0 = Fi.get("taux", 0.035)
    dts = [-0.01, -0.005, 0.0, 0.005, 0.01]
    lignes_s = []
    for k in (-0.10, -0.05, 0.0, 0.05, 0.10):
        cases = []
        for dtx in dts:
            q = copy.deepcopy(p)
            q["achat"]["prix"] = round(A["prix"] * (1 + k))
            q["financement"]["taux"] = t0 + dtx
            t = calculer(q, F)[1][-1]["tri"]
            c = "num " + ("sens-bad" if t is None or t < 0 else "sens-warn" if t < 0.05 else "sens-ok")
            if k == 0 and dtx == 0:
                c += " sens-base"
            cases.append({"v": fmtPct(t, 1) if t is not None else "—", "cls": c})
        lignes_s.append({"prix": fmtE(round(A["prix"] * (1 + k))) + (" •" if k == 0 else ""),
                         "ecart": "prix retenu" if k == 0 else f"{'+' if k > 0 else '−'}{abs(k) * 100:.0f} %", "cases": cases})
    S.append({"cle": "sensibilite", "titre": "Sensibilité — prix × taux",
              "taux": [fmtPct(t0 + d, 2) + (" •" if d == 0 else "") for d in dts], "lignes": lignes_s})
    if noter:
        S.append({"cle": "notation", "titre": "Notation /100", "cats": cl, "total": total})
        S.append({"cle": "notationDetail", "titre": "Détail du score, ligne par ligne", "cats": cl})
        S.append({"cle": "methodeNotation", "titre": "Annexe — méthode de notation", "cats": cl, "total": total, "n_lignes": len(rows)})

    # ── glossaire : les termes réellement employés, ordre alphabétique
    corps = repr(S)
    vus = {}
    for mot, (nom, defi) in TERMES.items():
        if f'class="term">{mot}' in corps or f'class="term">{mot[0].upper() + mot[1:]}' in corps:
            vus[mot.lower()] = (mot, nom, defi)
    S.append({"cle": "glossaire", "titre": "Glossaire", "termes": sorted(vus.values(), key=lambda t: t[0].lower())})
    S.append({"cle": "sources", "titre": "Sources de données",
              "texte": " · ".join(["DVF"] * bool(dvf_med) + [lib for k, lib in (("loyers_annonce", "DHUP (carte des loyers)"), ("taxe_fonciere", "DGFiP"),
                                                                                  ("dpe", "ADEME (DPE)"), ("population", "INSEE"), ("zonage_tlv", "Zonage TLV"))
                                                              if (pub.get(k) or {}).get("etat") == "ok"]) or "Hypothèses saisies uniquement ; aucune donnée publique interrogée."})
    # ── sections du dossier investisseur : juste après la synthèse, pièces et état locatif après « Le bien »
    apres_bien = ("etatLocatif", "pieces")
    for cles, ancre in ((apres_bien, "bien"), ([k for k in ajouts or {} if k not in apres_bien], "synthese")):
        i = next(n for n, x in enumerate(S) if x["cle"] == ancre) + 1
        S[i:i] = [{"cle": k, "titre": ajouts[k]["titre"], "blocs": ajouts[k]["blocs"]} for k in cles if k in (ajouts or {})]
    for x in sc:
        x.pop("_dscr", None)
        x.pop("_cf", None)
    return {"gabarit": "renta", "titre_document": f"Rapport d'investissement — {adresse}",
            "cover": {"adresse": adresse, "ville": ville, "date": date_longue(dt.date.today()),
                      **({"sans_donnees": True} if etranger else {})}, "sections": S}
