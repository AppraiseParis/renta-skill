"""Frais propres au mode d'achat : vente notariale interactive, enchères notariales (renta.immo 1.55.0).

Port à l'identique du bloc « frais-mode-achat » de l'application (JS : fraisModeAchat). Le taux « frais de
notaire » décrit une vente amiable ; on calcule ici ce qu'un autre mode y AJOUTE, sans rien compter deux fois :
- vente interactive : honoraires de négociation du notaire, libres depuis le décret du 26 février 2016. Sans
  montant saisi, ordre de grandeur de l'ancien barème réglementé (5 % HT jusqu'à 45 735 €, 2,5 % au-delà, TVA 20 %) ;
- enchères : l'émolument d'adjudication (art. A444-102-1 C. com.) REMPLACE l'émolument de vente (art. A444-91) déjà
  compris dans le taux : seule la différence s'ajoute, plus les frais préalables (2,4 % du prix par défaut).
Dans ces deux modes il n'y a pas d'agence : les honoraires d'agence ne comptent pas.
"""
LIBELLES = {"amiable": "Vente amiable", "interactive": "Vente notariale interactive", "encheres": "Vente aux enchères notariale"}
INF = float("inf")
EMOL_VENTE = [(6500, 0.03870), (17000, 0.01596), (60000, 0.01064), (INF, 0.00799)]
EMOL_ADJUDICATION = [(6500, 0.0774), (17000, 0.03192), (60000, 0.02129), (INF, 0.01597)]
FRAIS_PREALABLES = 0.024
TVA = 1.2


def par_tranches(assiette, tranches):
    p, e, bas = max(0, assiette or 0), 0.0, 0
    for haut, taux in tranches:
        if p > bas:
            e += (min(p, haut) - bas) * taux
        bas = haut
    return e


def negociation_indicative(prix):
    p = max(0, prix or 0)
    return (min(p, 45735) * 0.05 + max(0, p - 45735) * 0.025) * TVA


def frais_mode_achat(mode, prix, negociation=None, frais_prealables_pct=None):
    """{"mode", "total", "estime", "lignes": [[libellé, calcul, montant]]} ; total nul en vente amiable."""
    mode, p = mode or "amiable", max(0, prix or 0)
    r = {"mode": mode, "total": 0.0, "estime": False, "lignes": []}
    if mode == "interactive":
        r["estime"] = negociation is None
        r["total"] = negociation_indicative(p) if negociation is None else max(0, negociation)
        r["lignes"] = [["Honoraires de négociation du notaire", "ordre de grandeur : ancien barème 5 % / 2,5 % HT + TVA"
                        if r["estime"] else "montant saisi (TTC)", r["total"]]]
    elif mode == "encheres":
        r["estime"] = frais_prealables_pct is None
        taux = FRAIS_PREALABLES if frais_prealables_pct is None else max(0, frais_prealables_pct)
        adj, vente = par_tranches(p, EMOL_ADJUDICATION) * TVA, par_tranches(p, EMOL_VENTE) * TVA
        r["total"] = adj - vente + p * taux
        r["lignes"] = [["Émolument d'adjudication (barème réglementé)", "7,74 % → 1,597 % + TVA 20 %", adj],
                       ["− Émolument de vente déjà compté dans le taux notaire", "3,870 % → 0,799 % + TVA 20 %", -vente],
                       ["Frais préalables et de publicité", f"{taux * 100:.1f}".replace(".", ",") + " % du prix", p * taux]]
    elif mode != "amiable":
        raise ValueError(f"mode d'achat inconnu : « {mode} » (admis : {', '.join(LIBELLES)})")
    return r


def du_projet(achat):
    return frais_mode_achat(achat.get("mode"), achat.get("prix"), achat.get("negociation_notaire"), achat.get("frais_prealables_pct"))
