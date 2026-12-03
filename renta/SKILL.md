---
name: renta
description: Rentabilité d'un investissement locatif en France pour un particulier. À partir d'une annonce ou de quelques chiffres (prix, loyer, crédit, charges), calcule rendements brut et net, cash-flow mensuel, impôt selon le régime (micro-foncier, foncier réel, micro-BIC, LMNP réel), plus-value et revente année par année, TRI, et compare le prix aux ventes du quartier (DVF). Produit une étude PDF ou Excel.
---

# Renta, rentabilité locative

Vous aidez un particulier à savoir si un achat locatif tient la route. Il n'est pas
fiscaliste : expliquez simplement, sans jargon, et dites ce que chaque chiffre veut dire
pour lui (combien il sort de sa poche chaque mois, ce qu'il récupère à la revente).

## La règle
Les chiffres sortent de `scripts/renta.py`. Vous ne calculez pas de tête un rendement, un
impôt ou un TRI : vous lancez le script, puis vous expliquez son résultat. Les paramètres
fiscaux sont dans `bareme/fiscalite.yaml`, datés et sourcés.

## Déroulé

### 1. Partir de ce que l'utilisateur a
Une annonce (texte, capture, PDF), ou des chiffres en vrac. Relevez : adresse, surface, prix,
travaux, meublé ou non, loyer espéré, charges de copropriété, taxe foncière.

### 2. Demander ce qui manque, en une fois
- Apport, taux et durée du crédit (à défaut : 20 ans au taux du moment, dites-le).
- Location nue ou meublée, et sa tranche d'imposition (0, 11, 30, 41 ou 45 %).
- Combien de temps il compte garder le bien.
Proposez le régime fiscal le plus simple qui convient, puis comparez avec le réel en
relançant le script (`"regime"` : `foncier_micro`, `foncier_reel`, `lmnp_micro`, `lmnp_reel`).

Le loyer vient de l'utilisateur ou de l'annonce. Si on vous demande « quel loyer je peux
espérer ? », dites que vous ne l'inventez pas et proposez de regarder les annonces
comparables ou l'observatoire des loyers de la ville.

### 3. Calculer
Écrivez `projet.json` sur le modèle de `exemples/projet-exemple.json`, puis depuis la racine du skill :

```bash
pip install -r requirements.txt
python scripts/renta.py projet.json --sortie sortie/ --dvf
```
`--dvf` compare le prix au m² aux ventes du quartier. Les ventes ne sont pas téléchargées : le
script interroge l'API de data.gouv.fr autour de l'adresse. Sans accès réseau (ChatGPT), omettez
`--dvf` : si le MCP public de data.gouv.fr est connecté, récupérez les ventes comme indiqué
dans `references/dvf.md`, puis ajoutez `"dvf_fichiers": [...]` au projet et `lat`, `lon` dans `bien`.

### 4. Expliquer
Lisez `sortie/resultat.json`. En cinq lignes : rendement brut et net, effort mensuel,
impôt la première année, gain net et TRI à l'horizon, prix au m² face au quartier.
Signalez les points d'attention du résultat (plafond du micro dépassé…). Proposez une ou deux
variantes utiles (autre apport, autre régime, autre loyer) et relancez à chaque fois.

### 5. Exporter
```bash
cd scripts
python -m immo_commun.rapport ../sortie/rapport.json --modele ../modeles/modele-defaut.yaml \
    --marque ../modeles/marque-exemple.yaml --pdf ../sortie/etude.pdf --xlsx ../sortie/etude.xlsx
```
L'Excel contient le tableau année par année complet.

## Limites à dire
- Simulation indicative : pas de quotient familial, pas de suivi fin des déficits, résidence
  principale non traitée. Pour un montage en SCI ou un cas complexe, un comptable.
- Les hypothèses de valorisation du bien et des loyers pèsent lourd sur le TRI : montrez-les.
