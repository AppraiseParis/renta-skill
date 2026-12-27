# Fiche de lecture d'une proposition (PDF)

Ce que l'assistant relève dans le PDF pour `scripts/proposition.py`. Tous les blocs sont facultatifs, sauf `nom` et
au moins un chiffre à refaire. Remplissez ceux que le document permet, laissez les autres absents.

## Écrire une donnée

```json
"prix": {"valeur": 1200000, "page": 3, "citation": "Prix d'acquisition : 1 200 000 €"}
```

- `citation` : un passage court, recopié mot pour mot. Le script le cherche dans le PDF. S'il est introuvable, le
  rapport l'écrit et la commande le signale : relisez la page avant de livrer.
- Un nombre seul (`"prix": 1200000`) est admis pour ce qui se répète dans un tableau déjà cité.
- Pourcentages en décimal : `0.0575` pour 5,75 %. Dates : `AAAA-MM-JJ`.
- Un chiffre lu sur un graphique, une carte ou une photo se cite avec sa page, sans `citation`.
- Une valeur déduite ne se saisit pas. Une surface totale absente reste absente, même si le prix au m² est affiché.

## Les blocs

| Bloc | Champs |
|---|---|
| `etude` | `date` (jour de l'étude), `horizon_ans` (murs loués, 10 par défaut) |
| `bien` | `adresse`, `ville`, `pays`, `devise` (code ISO), `surface`, `surface_unite` (`m2` ou `sqft`), `lots` (nombre de logements) |
| `acquisition` | `date`, `prix`, `emplois` : liste de `{libelle, montant, promoteur}`. Le prêt repris est en négatif ; `"promoteur": true` marque une commission versée au promoteur |
| `pret` | `capital_initial`, `taux`, `taux_fixe`, `base` (`actual/360` si c'est écrit), `amortissement_mois`, `debut` (premier jour d'intérêts), `mensualite`, `echeance`, `capital_echeance` |
| `exploitation` | une ligne par année : `annee`, `revenu_net` (NOI, avant la dette), `flux` (après la dette, s'il est annoncé) |
| `loyers` | par mois : `base_mensuel`, `total_mensuel`, `base_marche_mensuel` (loyer de marché cité par le dossier), `base_projete_mensuel`, `total_projete_mensuel` |
| `vente` | `date`, `taux` (cap rate de sortie), `taux_autres` (autres scénarios du dossier), `frais_pct`, `capital_restant` |
| `partage` | `capital` des investisseurs, `priorite` (rendement servi d'abord), `part_investisseurs` au-delà, `mise_promoteur` (0 seulement si le dossier dit que les investisseurs apportent tout) |
| `revenu` | murs loués : `loyer_annuel`, `revenu_net` ou `charges_annuelles`, `prix` (demandé ou valeur centrale), `offre` (reçue par écrit), `frais_pct`, `frais_fixes`, `table_taux` : liste de `{taux, valeur}` |
| `bail` | `debut`, `fin`, `premiere_sortie` du locataire |
| `programme` | programme neuf : liste de `{nom, nombre, surface, prix, a_partir_de}` |
| `valeurs` | valeurs avancées : `{libelle, valeur, revenu_net, taux}`. Les deux derniers quand la valeur est un revenu divisé par un taux |
| `annonces` | les résultats que le dossier affiche, à comparer : voir la liste plus bas |
| `autres_chiffres` | tout autre chiffre mis en avant : `{libelle, valeur, format (eur, pct, x, txt), raison}`, où `raison` dit pourquoi il n'est pas vérifiable |

`annonces` admet : `prix_m2`, `prix_lot`, `levee`, `loyer_m2`, `rendement_brut`, `rendement_net`, `cout_total`, `taux_entree`,
`taux_entree_2`, `mensualite`, `service_dette`, `capital_du_achat`, `capital_du_fin`, `couverture_1`, `couverture_2`, `prix_vente`,
`produit_vente`, `total_investisseurs`, `profit_investisseurs`, `rendement_total`, `rendement_moyen`, `multiple`, `tri`.
Un rendement « par an » va dans `rendement_moyen` si le dossier divise le gain par le nombre d'années, dans `tri` s'il écrit TRI ou IRR.

## Ce que l'assistant interprète

Le script trouve seul ce qui se calcule : moyenne présentée comme un rendement annuel, priorité non couverte, prêt qui finit
avant la vente, loyers projetés au-dessus du marché cité, valeur fondée sur un revenu futur, part du promoteur, durée ferme du
bail. Le reste demande une lecture :

- `constats` : `{cote, titre, texte, page, citation, poids}`. `cote` vaut `solide`, `fragile` ou `contradiction` ; `poids`
  de 1 à 3 règle l'ordre. `contradiction` est réservé au document qui se contredit lui-même. Cherchez : un titre que le
  tableau dément, une note de bas de page qui change le sens d'un chiffre, des comparaisons avec d'autres types de biens, une
  promesse sans chiffre, un document périmé. Notez aussi ce qui tient : un rapport qui ne voit que des défauts n'est pas objectif.
- `manques` : `{titre, texte, poids}`, ce qu'un acheteur devrait trouver et qui n'y est pas.
- `questions` : cinq questions au plus, précises, à poser au vendeur.
- `lecture` : une phrase facultative ajoutée en tête de la fiche.

Restez factuel. Un écart est à faire expliquer, il ne prouve pas une tromperie. Pas de conseil d'achat, pas de prix d'offre, pas
de loyer ni de taux de votre part.
