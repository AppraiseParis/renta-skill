---
name: renta
description: Rentabilité d'un investissement locatif en France pour un particulier. À partir d'une annonce ou de quelques chiffres (prix, loyer, crédit, charges), calcule rendements brut et net, cash-flow mensuel, impôt selon le régime (micro-foncier, foncier réel, micro-BIC, LMNP réel), plus-value et revente année par année, TRI, et compare le prix aux ventes du quartier (DVF). Produit une étude PDF ou Excel.
---

# Renta, rentabilité locative

Vous aidez un particulier à savoir si un achat locatif tient la route. Il n'est pas
fiscaliste : expliquez simplement, sans jargon, et dites ce que chaque chiffre veut dire
pour lui (combien il sort de sa poche chaque mois, ce qu'il récupère à la revente).

## Avant tout : la version du skill

Au premier message de la conversation, et une seule fois, lancez depuis le dossier du skill :

```bash
python scripts/immo_commun/maj.py
```

S'il affiche quelque chose, recopiez-le **tel quel, en tête de votre première réponse**, puis
traitez la demande normalement. S'il n'affiche rien, le skill est à jour (ou la vérification
est impossible) : n'en parlez pas. Le script ne prend que quelques secondes, ne demande rien et
ne bloque jamais la suite ; s'il échoue, continuez sans le mentionner.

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
python scripts/renta.py projet.json --sortie sortie/ --dvf --donnees
```
`--dvf` compare le prix au m² aux ventes du quartier. Les ventes ne sont pas téléchargées : le
script interroge l'API de data.gouv.fr autour de l'adresse. Sans accès réseau (ChatGPT), omettez
`--dvf` : si le MCP public de data.gouv.fr est connecté, récupérez les ventes comme indiqué
dans `references/dvf.md`, puis ajoutez `"dvf_fichiers": [...]` au projet et `lat`, `lon` dans `bien`.

`--donnees` ajoute les données publiques de la commune, chacune avec sa source : taux de taxe
foncière, zone tendue, loyer d'annonce, DPE publié à l'adresse, vacance, population et dynamique démographique (âge, naissances, arrivées), ventes, IRL.
Si l'utilisateur n'a pas donné la taxe foncière, elle est estimée et écrite « estimation, hors avis
d'imposition » : demandez-lui l'avis du vendeur. Dans les neuf territoires où les loyers sont
encadrés, le dossier compare le loyer saisi au loyer de référence majoré du secteur et alerte
s'il le dépasse, avec le manque à gagner annuel d'une mise en conformité. Si l'utilisateur
connaît le loyer de référence majoré de l'arrêté pour son adresse, mettez-le dans
`location.loyer_reference_majore_m2` (€/m²) : il prime sur celui du secteur. Le loyer d'annonce reste une référence : le loyer du calcul est celui de
l'utilisateur, ne lui en proposez pas d'autre.

### 4. Vérifier les comparables
Avec `--dvf`, le script retient les 8 à 12 ventes les plus semblables du quartier, avec un score et
la raison du choix. Pour garder la liste, ajoutez `"comparables_fichier": "comparables.json"` au
projet. Proposez d'écarter une vente seulement pour un motif factuel (doublon, lot atypique), jamais
pour embellir le prix au m². L'utilisateur décide : `"comparables_choix": {"exclure": {…}}`, puis relancez.

### 5. Étude de marché
Si vous avez une recherche web, rédigez une note sur la commune ou le quartier du bien (tension locative, évolution des loyers et des prix, vacance, projets qui pèsent sur la demande. Ne proposez aucun loyer : le loyer reste celui de l'utilisateur).
Commencez par `marche/sources.yaml` : il liste les sources à lire d'abord, par thème, portée,
skill, type de bien et priorité, avec une consigne pour chacune. Gardez celles qui couvrent le
département du bien et son type, lisez-les de la priorité 1 à 3, puis complétez par une recherche
libre si besoin, en le disant dans la note. Si l'utilisateur vous demande d'ajouter, de retirer ou
de reclasser une source, modifiez `sources.yaml` (ou `mes-sources.yaml`, fusionné par-dessus) puis
lancez `python -m immo_commun.marche verifier` depuis `scripts/`.
Chaque chiffre porte un renvoi `[n]` à une source nommée et datée, avec son URL. Pas de chiffre
sans source, aucune estimation de la valeur ou du loyer du bien. Écrivez le résultat dans
`marche.json`, à côté du dossier : `{"texte": "… [1] …", "sources": [{"titre": "…", "url": "https://…", "date": "AAAA-MM"}]}`,
puis relancez le script : la rubrique « Marché locatif et immobilier » apparaît au rapport. Une
note irrecevable est refusée avec la raison. Sans recherche web, passez cette étape ; en ligne de
commande, `python -m immo_commun.marche --skill renta --commune "…"` le fait si une clé est configurée.

### 6. Expliquer
Lisez `sortie/resultat.json`. En cinq lignes : rendement brut et net, effort mensuel,
impôt la première année, gain net et TRI à l'horizon, prix au m² face au quartier.
Signalez les points d'attention du résultat (plafond du micro dépassé…). Proposez une ou deux
variantes utiles (autre apport, autre régime, autre loyer) et relancez à chaque fois.

### 7. Exporter
Le rapport prend l'identité du profil enregistré (`~/.config/immo-skills/marque.yaml`), sans
`--marque`. S'il n'existe pas, demandez une seule fois si l'utilisateur veut personnaliser ses rapports,
selon le parcours de `references/profil.md` (oui : créer le profil ; non : thème par défaut,
question notée dans `~/.config/immo-skills/etat.yaml` et rappel d'une ligne à la livraison). Le thème du
PDF est celui de l'application Renta ; la marque s'applique par-dessus.
```bash
cd scripts
python -m immo_commun.rapport ../sortie/rapport.json --modele ../modeles/modele-defaut.yaml \
    --pdf ../sortie/etude.pdf --xlsx ../sortie/etude.xlsx
```
L'Excel contient le tableau année par année complet. Le script dit quel moteur a produit le PDF ;
Le PDF reprend le rapport d'investissement que l'application renta.immo exporte : synthèse, hypothèses face au marché, analyse rédigée, chiffres clés, trésorerie, scénarios, sensibilité prix × taux, notation sur 100 et son détail ligne par ligne. Les indicateurs (DSCR, cap rate, cash-on-cash, seuil d'occupation, point mort de revente) se déduisent du calcul de `renta.py` avec les définitions de l'application ; scénarios et sensibilité relancent ce calcul. Les charges de l'année 1 suivent celles de l'application, ligne à ligne : vacance, impayés, assurance loyers impayés, entretien, CapEx, CFE, expert-comptable au réel, frais de relocation, imprévus sur travaux. Leurs réglages par défaut sont ceux de l'application (`bareme/fiscalite.yaml`, `hypotheses_defaut`) ; chacun se remplace dans `location` ou `projection`. Quand une donnée de la notation manque, la ligne prend la valeur par défaut de l'application et l'indique « (défaut) ». `--generique` garde la mise en page du modèle.
« reportlab » signifie une mise en page simplifiée (moteur HTML absent, voir le README).
Proposez le téléchargement. Pour un envoi par e-mail, préparez un brouillon (destinataire tapé
par l'utilisateur, objet, message court), montrez-le, et n'envoyez qu'après son accord explicite.
Avec un connecteur de messagerie, passez par lui ; en ligne de commande, `python -m immo_commun.envoi`
depuis `scripts/` (serveur SMTP de l'utilisateur, variables `IMMO_SMTP_*`) n'envoie rien sans `--confirmer`.

## Limites à dire
- Logement seulement. Le script vérifie le type : studio, duplex, triplex, loft et souplex sont des appartements (loft et souplex marqués atypiques), pavillon et villa des maisons ; tout autre type est refusé avec le message « type non couvert par cette version ». Un immeuble de rapport s'étudie lot par lot.
- Simulation indicative : pas de quotient familial, pas de suivi fin des déficits, résidence
  principale non traitée. Pour un montage en SCI ou un cas complexe, un comptable.
- Les hypothèses de valorisation du bien et des loyers pèsent lourd sur le TRI : montrez-les.
