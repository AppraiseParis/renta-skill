# Ventes DVF : où les lire, lesquelles retenir

**Quelles ventes servent de repère.** La règle est celle de l'application renta.immo :

- Paris : le cercle part du bien et s'arrête à la 30e vente semblable (même type, surface à ± 15 %, moins
  de deux ans), 1 km au plus. Ailleurs : l'API DVF du Cerema, à 1, 2 puis 5 km, puis la commune.
- Le script retient les 12 meilleures au plus, selon la distance, la surface et la date.
- Sous 5 ventes valables, il compare à la médiane de la commune sur cinq ans, et le rapport l'écrit.

Les ventes de Paris viennent du jeu « Demandes de valeurs foncières géolocalisées » (DGFiP, publié sur
data.gouv.fr). Le script lit les fichiers officiels des arrondissements voisins, année par année, sans
rien garder sur le disque. S'ils ne répondent pas, il interroge l'API tabulaire de data.gouv.fr.

## Voie 1 : le script lit les ventes en ligne (cas normal)

À Paris, le script demande les ventes du kilomètre autour du bien, sur les trois dernières années.
Les arrondissements et communes voisins sont pris d'office. Il n'y a ni clé, ni compte, ni quota à
gérer. Compter quinze à trente secondes.

La liste des ressources par année est relue dans le catalogue de data.gouv.fr à chaque
usage : un nouveau millésime est pris en compte sans modifier le skill.

Pour lister des ventes à la main (cette commande a ses propres filtres, le rapport ne s'en sert pas) :

```bash
python -m immo_commun.dvf --lat 48.863 --lon 2.3685 --type appartement --surface 62 --annees 2022-2025
```

## Voie 2 : le MCP public de data.gouv.fr (pas d'internet dans l'environnement d'exécution)

Si le script ne peut pas joindre data.gouv.fr (ChatGPT, poste fermé), passez par le serveur
MCP public de data.gouv.fr (`https://mcp.data.gouv.fr/mcp`), s'il est connecté.

1. `list_dataset_resources` avec le jeu `5cc1b94a634f4165e96436c1` donne l'identifiant de
   chaque année (« DVF 2025 », etc.). Ignorez le « fichier unique » et la ligne d'archive.
2. Pour chaque année utile, `query_resource_data` sur cette ressource, filtrée sur la commune :
   `filter_column` = `nom_commune`, `filter_value` = le nom tel que DVF l'écrit (« Paris 11 »,
   « Ahun »), `page_size` = 200. Si le client transforme un code INSEE en nombre, filtrez sur
   le nom plutôt que sur `code_commune`. Le MCP n'accepte qu'un filtre à la fois.
3. Enregistrez chaque réponse telle quelle dans un fichier (`dvf-2025-p1.txt`…), une page par
   fichier, et suivez les pages tant que la réponse annonce « More data available ».
4. Donnez ces fichiers au script avec `"dvf_fichiers": ["dvf-2025-p1.txt", …]` dans le JSON du
   dossier. Le script relit le format texte du MCP comme le JSON de l'API, puis applique les
   mêmes règles. Hors ligne, la médiane de la commune n'est pas lue : sous 5 ventes, le rapport n'affiche
   aucun repère de prix. Indiquez aussi `code_commune` dans `bien`.

Une grande commune compte des milliers de lignes par an. Les trois années les plus
récentes suffisent, et dites à l'utilisateur sur quelle période portent les ventes.

## Voie 3 : fichier fourni par l'utilisateur

Un CSV au format geo-dvf déjà en sa possession se donne de la même façon, dans
`"dvf_fichiers"`. 

## Ce que DVF ne couvre pas

L'Alsace-Moselle et Mayotte ne sont pas dans DVF. Le jeu paraît deux fois par an, avec
environ six mois de retard : en septembre, aucune vente de l'année en cours.
