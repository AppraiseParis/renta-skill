<p align="center"><img src="docs/banniere.png" alt="Renta : pour les particuliers investisseurs" width="100%"></p>

# Renta

Renta calcule la rentabilité d'un investissement locatif en France, de l'annonce à la revente, avec la source de chaque règle fiscale.

> Avant usage, lisez [l'avertissement](AVERTISSEMENT.md).

## Pour qui

Les particuliers qui préparent un achat locatif et veulent des chiffres vérifiables avant de voir leur banque ou leur comptable.

## Ce que vous pouvez en faire

- Partir d'une annonce ou de quelques chiffres (prix, loyer, crédit, charges) et obtenir le rendement brut et net.
- Voir l'effort d'épargne mois par mois, crédit et impôt compris.
- Comparer les régimes : micro-foncier, foncier réel, micro-BIC, LMNP au réel.
- Projeter la revente année par année, impôt de plus-value compris, jusqu'au TRI.
- Situer le prix au m² face aux ventes du quartier (DVF).
- Sortir l'étude en PDF ou en Excel.

## Installation

Le dépôt est privé : il faut y avoir accès et que `git` sache s'identifier sur GitHub (`gh auth login` puis `gh auth setup-git`).

**Claude Code, ce skill seul.** Dans une session :

```
/plugin marketplace add AppraiseParis/immo-skills
/plugin install renta@immo-skills
```

**Claude Code, les trois skills d'un coup**, copiés dans `~/.claude/skills/` (macOS, Linux) :

```bash
gh api repos/AppraiseParis/immo-skills/contents/installer.sh -H "Accept: application/vnd.github.raw" | bash
```

Sous Windows, dans PowerShell :

```powershell
gh api repos/AppraiseParis/immo-skills/contents/installer.ps1 -H "Accept: application/vnd.github.raw" | Out-String | Invoke-Expression
```

Relancer la même commande met les skills à jour sans toucher à vos fichiers propres (barème, modèle, marque, sources).

**Claude (application web ou de bureau) et ChatGPT.** Ces plateformes n'ont pas d'installation en une commande. Téléchargez `renta.zip` dans la dernière [release](https://github.com/AppraiseParis/renta-skill/releases) (ou produisez-le avec `bash outils/empaqueter.sh`), puis ajoutez-le dans Réglages, Capacités, Skills. ChatGPT lit le même format `SKILL.md` et importe le même `.zip`.

## La famille de skills

| Skill | Pour qui | Ce qu'il fait | Dépôt |
|---|---|---|---|
| Renta | particuliers investisseurs | rentabilité locative, impôt, revente, TRI | [AppraiseParis/renta-skill](https://github.com/AppraiseParis/renta-skill) |
| AVM | agents et mandataires | avis de valeur d'un appartement ou d'une maison | [AppraiseParis/avm-skill](https://github.com/AppraiseParis/avm-skill) |
| Expertisia | experts, notaires et fiscalistes | expertise en valeur vénale, onze types de biens | [AppraiseParis/expertisia-skill](https://github.com/AppraiseParis/expertisia-skill) |

Les trois s'installent d'un coup depuis [AppraiseParis/immo-skills](https://github.com/AppraiseParis/immo-skills).

## Auteur

Anthony Aouate, expert immobilier, cabinet [Appraise Paris](https://www.appraiseparis.com). Pour le joindre, passez par le formulaire de contact du site.

## En détail

Rentabilité d'un investissement locatif pour un particulier, à faire tourner dans Claude, ChatGPT ou en ligne de commande. C'est la version skill de renta.immo.

On part d'une annonce ou de quelques chiffres : prix, loyer, crédit, charges. Le skill calcule le rendement brut et net, l'effort d'épargne mois par mois et l'impôt selon le régime choisi (micro-foncier, foncier réel, micro-BIC, LMNP au réel). Il projette ensuite l'impôt de plus-value et la revente année par année jusqu'au TRI. Il compare aussi le prix au m² aux ventes du quartier (DVF). L'étude sort en PDF ou en Excel.

Les règles fiscales sont dans `bareme/fiscalite.yaml`, avec leur date et leur source : prélèvements sociaux (18,6 % sur le LMNP depuis la LFSS 2026, 17,2 % sur le foncier et les plus-values), abattements des régimes micro, plafond du déficit foncier, abattements pour durée de détention, réintégration des amortissements LMNP depuis la loi de finances 2025. On les met à jour à chaque loi de finances sans toucher au code.

## Ce qui est dans le dossier

| Fichier | Rôle |
|---|---|
| `SKILL.md` | le déroulé que suit l'assistant |
| `bareme/fiscalite.yaml` | paramètres fiscaux et hypothèses par défaut |
| `scripts/renta.py` | le calcul |
| `modeles/` | trame de l'étude |
| `exemples/projet-exemple.json` | un projet pour essayer |

## Personnaliser le rapport

Le PDF reprend par défaut la présentation du rapport que l'application Renta exporte : même page de garde, mêmes polices, mêmes couleurs, mêmes tableaux. Vous n'avez rien à régler pour l'obtenir. Trois fichiers permettent de le mettre à votre image.

### Votre profil, enregistré une fois

Votre nom, vos coordonnées, vos numéros (SIRET, carte professionnelle ou RSAC), votre assurance RCP, vos logos et votre signature vivent dans un seul fichier : `~/.config/immo-skills/marque.yaml`, c'est-à-dire le dossier `.config/immo-skills` de votre dossier personnel. Au premier rapport, le skill vous demande si vous voulez personnaliser vos rapports. Si vous répondez oui, il vous pose les questions et enregistre le profil. Si vous répondez non, il utilise le thème par défaut, ne vous reposera plus la question (il le note dans `~/.config/immo-skills/etat.yaml`) et vous rappelle d'une ligne que vous pouvez personnaliser à tout moment en le demandant. Une fois le profil créé, chaque dossier le reprend sans rien redemander, et les trois skills (avm, expertisia, renta) partagent le même profil. Pour le changer, dites-le simplement : « change mon adresse », « voici mon nouveau logo ». Le patron du fichier est `renta/modeles/marque-exemple.yaml` (données fictives).

### Couleurs, logo, police et style

Dans ce même fichier :

- `logo` : l'image de votre logo (PNG ou JPG) ;
- `couleur_principale` et `couleur_secondaire` : vos couleurs, à la place de celles du thème (titres, fonds de tableau) ;
- `police` : le nom d'une police installée sur votre ordinateur ;
- `css` : une feuille de style à vous, appliquée après le thème, pour aller plus loin (marges, tailles, encadrés).

Sans ces lignes, le thème par défaut s'applique tel quel.

### Les rubriques et leur ordre

Le fichier de modèle (`modeles/modele-defaut.yaml`) règle ce que contient le dossier : quelles rubriques, dans quel ordre, avec quels intitulés, et les textes qui reviennent à chaque fois (réserves, mentions). Copiez-le sous le nom `modeles/mon-modele.yaml` pour le modifier. Par exemple, retirez une rubrique en ajoutant `masquer: true` sous son nom.

### Reprendre le style d'un de vos rapports

À venir : vous donnerez au skill un PDF de vos rapports, et il en reprendra la mise en page (couleurs, polices, disposition) dans une feuille de style à votre nom.

### Mise en page du PDF

Par défaut, le PDF reproduit le rapport d'investissement de l'application renta.immo : mêmes rubriques dans le même ordre, mêmes titres, mêmes tableaux. Les gabarits Jinja2 sont dans `renta/scripts/immo_commun/gabarits/`, une rubrique par fichier, et chacun cite la fonction de l'application qu'il recopie. Votre marque (`--marque`) remplace le nom de l'application : nom, logo, couleur des titres, police. L'option `--generique` revient à la mise en page du modèle (`--modele`).

### Ce qu'il faut pour le PDF

Le PDF est produit à partir d'une page HTML. Le moteur utilisé est WeasyPrint, installé par `requirements.txt` ; sur Mac, il a besoin de la bibliothèque Pango (`brew install pango`), et sur Linux des paquets Pango habituels. À défaut, le skill se sert de Chrome ou Chromium s'il en trouve un sur l'ordinateur (la variable `IMMO_CHROME` peut indiquer son chemin). Sans aucun des deux, il produit une version plus simple de la mise en page avec reportlab, et le dit. L'option `--html fichier.html` garde aussi la page HTML, qui s'ouvre dans un navigateur.

## Ligne de commande et données DVF

Les ventes DVF ne sont jamais téléchargées. Le script interroge l'API de data.gouv.fr et ne demande que les ventes du secteur du bien, année par année. Quand l'environnement d'exécution n'a pas accès à internet (c'est le cas de ChatGPT), l'assistant passe par le serveur MCP public de data.gouv.fr (`https://mcp.data.gouv.fr/mcp`), à ajouter comme connecteur. La marche à suivre est dans `renta/references/dvf.md`.

En ligne de commande, sans assistant :

```bash
cd renta
pip install -r requirements.txt
python scripts/renta.py exemples/projet-exemple.json --sortie sortie/ --dvf
cd scripts && python -m immo_commun.rapport ../sortie/rapport.json \
    --modele ../modeles/modele-defaut.yaml --pdf ../sortie/etude.pdf --xlsx ../sortie/etude.xlsx
```

Aucune clé d'API n'est nécessaire.

## Choix des comparables

Les ventes du quartier se comptent souvent par centaines. Le skill n'en garde que les 8 à 12 ventes les plus semblables au bien :

1. Il écarte celles qui ne se comparent pas : vente de plus de 24 mois, surface hors de ± 15 %,
   écart de plus d'une pièce, vente avec cave ou parking quand le bien n'en a pas, prix au m²
   aberrant. En zone peu dense, les seuils passent à 36 mois et ± 30 %.
2. Il note les autres de 0 à 100 selon la distance, la date, l'écart de surface, les pièces, et
   l'étage quand il est connu (DVF ne le donne pas).
3. Il garde les meilleures notes. S'il en manque, il élargit le rayon, puis l'ancienneté, puis la
   surface, et l'écrit.

Poids et seuils sont dans le barème, sous `selection:`, chacun avec sa justification. Le même
dossier donne toujours la même sélection. L'étude donne la médiane des ventes retenues face au prix demandé. La liste, avec score et motif de chaque vente, est dans `comparables.json`.

L'utilisateur peut écarter ou imposer une vente par son identifiant de mutation :

```json
"comparables_choix": {
  "exclure": {"2025-1382686": "vente entre apparentés, acte consulté"},
  "inclure": {"2026-607766": "même immeuble, même étage"},
  "nombre": [10, 15]
}
```
Le motif est facultatif, mais il figure au dossier s'il est donné.

## Étude de marché

Une note sur la commune ou le quartier (tension locative, évolution des loyers et des prix, vacance, projets qui pèsent sur la demande. Le modèle ne propose aucun loyer : le loyer reste le vôtre) peut s'ajouter au rapport, rubrique
« Marché locatif et immobilier ». Chaque chiffre y renvoie à une source nommée, datée, avec son adresse
web. La note n'entre pas dans le calcul et ne donne jamais la valeur du bien.

Dans Claude ou ChatGPT, l'assistant la rédige avec la recherche web de l'hôte et l'écrit dans
`marche.json`, à côté du dossier : `{"texte": "… [1] …", "sources": [{"titre", "url", "date"}]}`.
En ligne de commande, depuis `scripts/` :

```bash
python -m immo_commun.marche --skill renta --commune "Paris 11e" --sortie ../marche.json
```

Les sources à lire d'abord sont dans `marche/sources.yaml` : notaires (nationaux et chambres
régionales de Paris, Lyon, Marseille et Bordeaux), INSEE, Banque de France (taux moyens par durée,
taux d'usure), courtiers, ADIL et observatoires des loyers, logements vacants, permis de construire,
prix des terrains à bâtir, observatoires de l'immobilier d'entreprise, projets urbains, avec pour chacune sa portée (nationale ou liste de
départements), les skills et types de biens concernés, une priorité, une fraîcheur maximale et une
consigne de lecture. L'assistant les lit dans l'ordre et signale ce qu'il a trouvé ailleurs ; la
commande en ligne les transmet au modèle de la même façon (`--insee` pour retenir les sources
locales). Le fichier se modifie à la main ou en le demandant à l'assistant ; un `mes-sources.yaml`
posé à côté est fusionné par-dessus (même nom : remplacée ; `retirer: true` : écartée).
`python -m immo_commun.marche verifier` contrôle le tout.

Sans clé d'API, la commande ne fait rien et affiche la consigne. Une note dont un chiffre n'a pas
de source, ou qui estime le bien, est refusée. Sans `marche.json`, la rubrique est omise.

## Données publiques

Avec `--donnees`, le script interroge aussi des sources publiques en accès libre, sans clé ni inscription. Elles alimentent la rubrique « Données publiques de la commune » du dossier.

| Donnée | Source | Ce qu'en fait le skill |
|---|---|---|
| Taux global de taxe foncière | DGFiP, fiscalité locale (data.gouv.fr) | si le projet ne donne pas la taxe foncière, elle est estimée et marquée « estimation, hors avis d'imposition » |
| Zone tendue (zonage TLV) | décret n° 2025-1267 (data.gouv.fr) | point d'attention sur la hausse du loyer à la relocation |
| Encadrement du niveau des loyers | loyers de référence de la Ville de Paris (opendata.paris.fr) ; ailleurs, référentiel national des loyers de référence (data.gouv.fr, ODbL), chaque ligne renvoyant à son arrêté préfectoral | alerte si le loyer saisi dépasse le loyer de référence majoré du secteur |
| Loyer d'annonce de la commune | carte des loyers de la DHUP (data.gouv.fr) | référence affichée, jamais un loyer proposé |
| DPE publié à l'adresse | base des DPE de l'ADEME | point d'attention si un DPE F ou G y est publié |
| Vacance du parc privé | LOVAC (data.gouv.fr) | contexte |
| Population et son évolution | INSEE | contexte |
| Ventes et prix médian de la commune | statistiques DVF (data.gouv.fr) | contexte |
| Indice de référence des loyers | INSEE | contexte |

Chaque donnée porte sa source, son adresse web, son millésime et sa date de consultation. Un appel qui échoue est écrit « indisponible » avec la raison : le script ne comble pas le trou et continue. En dehors des usages indiqués, ces données n'entrent pas dans le calcul.

Sans `--donnees`, rien n'est interrogé ; une clé `donnees_publiques` dans le projet est reprise telle quelle. Sans taxe foncière ni données publiques, le dossier signale qu'elle compte pour zéro.

L'encadrement couvre les neuf territoires concernés : Paris ; Lyon et Villeurbanne ; Lille, Hellemmes et Lomme ; Bordeaux ; Montpellier ; Plaine Commune ; Est Ensemble ; Grenoble-Alpes Métropole ; Pays basque. À Grenoble même, la carte des deux secteurs n'est pas publiée : le rapport donne le plafond le plus élevé et le signale.

Ne sont pas repris : la qualité de l'air (le service régional demande des identifiants), les indices des Notaires (publiés en PDF, sans interface de données), la délinquance (écartée volontairement) et les annonces immobilières.

## Modèle d'IA testé et politique d'usage

La lecture des pièces a été testée en conditions réelles avec `google/gemini-3.5-flash-lite`,
appelé par une clé OpenRouter, et `google/gemini-3.1-flash-lite` en secours. Pour l'étude de
marché, nous conseillons le même modèle, avec `mistralai/mistral-medium-3.1` en secours. Sonar a
été écarté parce qu'il ne figure pas au catalogue européen d'OpenRouter.

La clé est facultative : dans Claude ou ChatGPT, le modèle de votre abonnement fait ce travail.
En ligne de commande, chacun configure son propre fournisseur, compatible « chat completions ».
Le code n'a aucune valeur par défaut et n'est lié à aucune clé ni à aucun compte de l'auteur :

| Variable | Rôle |
|---|---|
| `IMMO_LLM_API_KEY` | votre clé ; sans elle, rien n'est appelé |
| `IMMO_LLM_URL` | adresse de l'API, obligatoire dès qu'une clé est posée |
| `IMMO_LLM_MODELE` | nom du modèle, obligatoire dès qu'une clé est posée |
| `IMMO_LLM_OPTIONS` | objet JSON ajouté tel quel à la requête (paramètres propres au fournisseur) |
| `IMMO_LLM_OPTIONS_MARCHE` | remplace le précédent pour l'étude de marché seule |

Pour notre propre usage, nous demandons au fournisseur de ne pas collecter les données
(`provider.data_collection = "deny"` : ni entraînement, ni journalisation) et de ne rien conserver
(`provider.zdr = true`), et nous ne choisissons que des modèles du catalogue européen
d'OpenRouter. Nous vous recommandons les mêmes réglages :

```bash
export IMMO_LLM_API_KEY="…"   # votre clé, jamais versionnée
export IMMO_LLM_URL="https://openrouter.ai/api/v1/chat/completions"
export IMMO_LLM_MODELE="google/gemini-3.5-flash-lite"
export IMMO_LLM_OPTIONS='{"provider": {"data_collection": "deny", "zdr": true}}'
# étude de marché : même politique, plus la recherche web
export IMMO_LLM_OPTIONS_MARCHE='{"provider": {"data_collection": "deny", "zdr": true}, "plugins": [{"id": "web"}]}'
```

Nous utilisons l'adresse mondiale d'OpenRouter parce que l'adresse européenne,
`eu.openrouter.ai`, est réservée à son offre Enterprise. Le lieu d'hébergement effectif dépend donc
du fournisseur que le routeur retient pour chaque requête : l'outil ne le garantit pas, et nous
n'affirmons pas que les données restent en Europe.

## Choix techniques et leurs raisons

- Données publiques interrogées en direct à leur source officielle, chacune avec son millésime ; une source muette est écrite « indisponible », jamais remplacée par une valeur par défaut.
- DVF interrogé par l'API publique de data.gouv.fr, sans téléchargement : seules les ventes du secteur du bien sont demandées, et les données sont celles du dernier millésime publié.
- Moteur de calcul déterministe. L'IA lit et met en forme ; elle ne donne jamais de valeur. Le même dossier donne toujours le même résultat.
- Comparables choisis par un score documenté, pas par l'IA : on sait pourquoi chaque vente est retenue ou écartée.
- Barème YAML séparé du code, chaque coefficient avec sa plage et sa justification : il se relit et s'adapte sans programmer.
- Export PDF et Excel, sans interface graphique : le skill tourne dans un assistant ou en ligne de commande, sans serveur à maintenir.

## Limites

Simulation indicative : pas de quotient familial, report de déficit simplifié, résidence principale non traitée. Pour une SCI ou un cas complexe, voyez un comptable.

## Le socle commun

`renta/scripts/immo_commun/` est partagé par les trois skills (Renta, AVM, Expertisia) et recopié à l'identique dans chacun pour qu'ils s'installent seuls. Il contient l'interrogation des ventes DVF, le géocodage, le chargement du barème YAML, la consigne de lecture des pièces, l'export PDF (thèmes `rapport_html.py` et `themes/`, polices sous licence OFL) et Excel et l'envoi par e-mail. Il porte aussi le choix des comparables (`selection.py`) l'étude de marché (`marche.py`) et les données publiques (`donnees.py`). Sa version est dans `immo_commun/VERSION`. Une correction faite ici doit être reportée dans les deux autres dépôts.

## Tests

```bash
IMMO_SCRIPTS=renta/scripts python -m unittest discover -s tests
```

Les tests tournent sur des ventes fictives et sans réseau. Ils passent aussi à chaque push (GitHub Actions).

## Licence

AGPL-3.0, voir `LICENSE`. Lisez aussi [l'avertissement](AVERTISSEMENT.md) : absence de garantie, responsabilité de l'utilisateur, données personnelles et obligations de la licence.
