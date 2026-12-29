<p align="center"><img src="docs/banniere.png" alt="Renta : pour les particuliers investisseurs" width="100%"></p>

# Renta

Renta calcule la rentabilité d'un investissement locatif, de l'annonce à la revente, avec la source de chaque règle fiscale. Il refait aussi les chiffres d'un dossier d'investisseur.

> Avant usage, lisez [l'avertissement](AVERTISSEMENT.md).

## Pour qui

Les particuliers qui préparent un achat locatif et veulent des chiffres vérifiables avant de voir leur banque ou leur comptable.

## Le rapport en images

Pages tirées de deux dossiers fictifs, livrés dans `renta/exemples/` (`proposition-montage.json` et `projet-exemple.json`). Cliquez pour agrandir.

<table>
<tr>
<td width="33%" valign="top"><a href="docs/captures/fiche-critique.png"><img src="docs/captures/fiche-critique.png" alt="Fiche de synthèse critique : chiffres annoncés et refaits, ce qui tient, ce qui est fragile, ce qui manque, questions à poser"></a></td>
<td width="33%" valign="top"><a href="docs/captures/scenarios.png"><img src="docs/captures/scenarios.png" alt="Tableau des scénarios : prix de vente, gain et TRI selon six hypothèses"></a></td>
<td width="33%" valign="top"><a href="docs/captures/synthese.png"><img src="docs/captures/synthese.png" alt="Synthèse d'une étude locative : score de 40 sur 100, trois scénarios"></a></td>
</tr>
<tr>
<td valign="top"><b>La fiche critique</b> d'une proposition reçue en PDF : chiffres annoncés et refaits, points fragiles avec leur page, questions à poser.</td>
<td valign="top"><b>Les scénarios</b> du même dossier : le TRI de 13,7 % tombe à 1,23 % quand les deux aléas testés se cumulent.</td>
<td valign="top"><b>La synthèse</b> d'une étude locative. Ce studio d'exemple obtient 40/100, et l'étude dit pourquoi.</td>
</tr>
</table>


## Ce que fait le skill

**Les biens.** Appartements et maisons en location nue ou meublée, immeubles de rapport, murs de commerce et bureaux. Studio, duplex, triplex, loft et souplex comptent comme appartements, pavillon et villa comme maisons ; tout autre type est refusé (« type non couvert par cette version »).

**Le dossier d'investisseur.** Donnez la plaquette ou la fiche du vendeur (PDF ou captures). Le skill relève les chiffres avec leur page et les refait. Le rapport montre les écarts, vérifie le dossier avec ses propres chiffres et liste les charges qu'il ne compte pas. Il chiffre ensuite les scénarios à regarder (départ d'un locataire, loyer ramené à la référence, prix stable, crédit plus cher, travaux plus chers) et finit par les pièces à demander. L'adresse doit figurer au dossier ; sinon l'assistant vous la demande.

**La proposition en PDF.** Donnez le PDF tel quel : montage avec partage des gains, murs loués ou programme neuf. L'assistant le lit et relève chaque chiffre avec sa page ; le script cherche la citation dans le PDF, puis refait les calculs (prêt, versements annuels, vente, partage avec le promoteur, valeur selon le rendement, prix au m²). Le rapport s'ouvre sur une fiche critique d'une page : ce qui tient, ce qui est fragile, ce qui manque, les questions à poser. Suivent le détail des indicateurs (annoncé, refait, formule, page), les scénarios et l'origine de chaque donnée. « Juste » signifie que le calcul se retrouve, pas que les données d'origine sont exactes.

**Immeuble, commerce, bureaux.** L'état locatif se saisit lot par lot et les lots vacants ne comptent pas dans le loyer. Si vous fournissez un taux de capitalisation, la valeur par le revenu est calculée avec le moteur d'Expertisia. Sans taux, l'étude indique celui que donne le prix demandé.

**Hors de France.** Le skill refait les calculs avec les chiffres du dossier, dans sa devise. Il n'a ni ventes comparables, ni loyers de référence, ni fiscalité locale : une réserve en tête du rapport le dit.

**Le calcul.** `renta/scripts/renta.py`, déterministe : le même projet donne toujours le même résultat. Il calcule le coût total de l'achat (frais de notaire, travaux, meubles), le crédit (mensualité, assurance, frais de dossier et de garantie), le rendement brut et net, l'effort d'épargne mois par mois, et une projection année par année jusqu'à la revente : impôt sur les loyers, plus-value et son impôt, gain net, TRI.

**La fiscalité.** Quatre régimes : micro-foncier, foncier réel (déficit imputable sur le revenu global plafonné à 10 700 €, report sur 10 ans), micro-BIC et LMNP au réel (amortissement du bâti et des meubles, sans créer de déficit). Prélèvements sociaux, abattements pour durée de détention sur la plus-value, réintégration des amortissements LMNP à la revente. Chaque règle est datée et sourcée dans `renta/bareme/fiscalite.yaml`, qui se met à jour à chaque loi de finances sans toucher au code.

**Les hypothèses et leurs réglages.** Les charges de la première année suivent celles de l'application renta.immo, ligne à ligne : vacance, impayés, assurance loyers impayés, entretien, gros travaux (CapEx), CFE, expert-comptable au réel, frais de relocation, imprévus sur travaux. Leurs valeurs par défaut sont celles de l'application (`hypotheses_defaut`) ; chacune se remplace dans le projet. La valorisation du bien se règle par période (court, moyen et long terme).

**Les indicateurs.** Rendement brut et net, cash-flow mensuel, DSCR, taux de capitalisation, cash-on-cash, seuil d'occupation, point mort de revente, scénarios, sensibilité prix × taux, et une notation sur 100 détaillée ligne par ligne. Une donnée de la notation qui manque prend la valeur par défaut de l'application, marquée « (défaut) ».

**Le choix des comparables.** Avec `--dvf`, le skill compare le prix au m² à celui des 12 ventes les plus proches et les plus semblables, au plus. À Paris, il part du bien et s'arrête à la 30e vente semblable, à 1 km au plus. S'il trouve moins de 5 ventes, il compare à la médiane de la commune et l'écrit. L'utilisateur peut écarter ou imposer une vente. La comparaison n'entre pas dans le calcul de rentabilité.

**Les données publiques.** Avec `--donnees` : taxe foncière (estimée si vous ne la donnez pas, et marquée comme telle), zone tendue, encadrement des loyers (alerte si le loyer saisi dépasse le loyer de référence majoré), loyer d'annonce de la commune, DPE publié à l'adresse, vacance, population et son âge (dynamique démographique), ventes de la commune, IRL. Chaque donnée porte sa source et sa date.

**La lecture des pièces.** L'assistant relève dans l'annonce (texte, capture ou PDF) l'adresse, la surface, le prix, les travaux, le meublé, le loyer espéré, les charges et la taxe foncière. Il ne propose jamais de loyer : le loyer est le vôtre.

**L'étude de marché.** Si l'assistant a une recherche web, une note sourcée sur le marché locatif et immobilier de la commune s'ajoute à l'étude. Elle n'entre pas dans le calcul.

**Le secteur dans la note.** Le chômage de la commune n'est plus une hypothèse fixe : c'est celui que les habitants déclarent au recensement (11,4 % en France), et au-delà de 16 % la ligne retire un point. Une ligne de malus s'ajoute pour les logements vacants (dès 10 %), et la part de logements sociaux est celle de la commune. Ces critères forment la note de secteur renta.immo, que les skills AVM et Expertisia peuvent afficher.

**Le rapport.** Un PDF au format du rapport d'investissement de renta.immo (synthèse, hypothèses face au marché, chiffres clés, trésorerie, scénarios, sensibilité, notation), et un fichier Excel avec le tableau année par année complet.

**Le profil et la personnalisation.** Votre nom, vos coordonnées, votre logo et vos couleurs, enregistrés une fois et repris à chaque étude ; le profil est commun aux trois skills.

**L'envoi.** Par e-mail, depuis un connecteur de messagerie ou votre serveur SMTP, seulement après votre accord.

## Mode d'emploi

### 1. Installer le skill

**Comme plugin**, pour rester à jour sans réinstaller. À faire une seule fois :

- **Claude (web, bureau, Cowork)** : ouvrez [la page des plugins](https://claude.ai/customize/plugins), Add, Add marketplace, saisissez `AppraiseParis/immo-skills`, puis ajoutez renta. Activez « Sync automatically » si l'option vous est proposée ; sinon, « Check for updates » récupère la dernière version.
- **Claude Code** : les deux commandes ci-dessous, puis `/plugin`, onglet Marketplaces, immo-skills, et activez la mise à jour automatique (elle est coupée par défaut).

```
/plugin marketplace add AppraiseParis/immo-skills
/plugin install renta@immo-skills
```

**En une ligne de commande** (macOS, Linux). Si Claude Code est présent, elle installe le plugin et active sa mise à jour automatique ; sinon, elle copie le skill dans `~/.claude/skills/` :

```bash
curl -fsSL https://raw.githubusercontent.com/AppraiseParis/immo-skills/main/installer.sh | bash -s -- renta
```

Sans `-s -- renta`, la commande installe les trois skills (renta, avm, expertisia). Sous Windows, dans PowerShell :

```powershell
$env:IMMO_SKILLS="renta"; irm https://raw.githubusercontent.com/AppraiseParis/immo-skills/main/installer.ps1 | iex
```

Aucun compte GitHub n'est nécessaire. Un skill copié se met à jour en relançant la commande. Gardez une seule méthode par ordinateur, pour ne pas avoir le skill en double.

**Par le zip, pour ChatGPT** (ou Claude sans plugin) : le zip ne se met pas à jour seul, il faut réimporter chaque version. Téléchargez `renta.zip` dans la dernière [release](https://github.com/AppraiseParis/renta-skill/releases), ou produisez-le avec `bash outils/empaqueter.sh`, puis ajoutez-le dans Réglages, Capacités, Skills. ChatGPT lit le même format et importe le même `.zip`. Pour les ventes DVF, ChatGPT a besoin du connecteur public de data.gouv.fr (`https://mcp.data.gouv.fr/mcp`, voir `renta/references/dvf.md`).

### 2. Faire une première demande

Collez une annonce ou donnez vos chiffres. Par exemple :

> Je veux acheter un studio de 28 m² au 10 rue Oberkampf à Paris 11e, 290 000 €, 12 000 € de travaux, pour le louer meublé 1 150 € par mois. J'apporte 40 000 €, crédit sur 20 ans à 3,4 %. Je suis dans la tranche à 30 %. Est-ce rentable ?

### 3. Répondre aux questions

L'assistant demande en une fois ce qui manque : apport, taux et durée du crédit (à défaut, 20 ans au taux du moment, et il le dit), location nue ou meublée, tranche d'imposition (0, 11, 30, 41 ou 45 %), durée de détention prévue. Il propose le régime fiscal le plus simple qui convient, puis le compare au réel.

### 4. Lire le résultat

L'assistant résume en cinq lignes : rendement brut et net, effort mensuel, impôt la première année, gain net et TRI à l'horizon, prix au m² face au quartier. Il signale les points d'attention (plafond du micro dépassé, loyer au-dessus de l'encadrement…) et propose une ou deux variantes (autre apport, autre régime, autre loyer), qu'il relance.

### 5. Accepter ou non la personnalisation

À la première étude, l'assistant vous demande si vous voulez personnaliser vos rapports (nom, coordonnées, logo, couleurs ; tout est facultatif sauf le nom). Si vous répondez oui, il enregistre le profil dans `~/.config/immo-skills/marque.yaml`. Si vous répondez non, l'étude sort au thème par défaut et la question n'est plus reposée.

### 6. Récupérer le PDF ou l'Excel

L'assistant produit `etude.pdf` et `etude.xlsx` et vous propose de les télécharger.

### 7. Envoyer l'étude

Demandez l'envoi. L'assistant prépare un brouillon (destinataire que vous tapez, objet, message court), vous le montre, et n'envoie qu'après votre accord. En ligne de commande, l'envoi passe par votre serveur SMTP (`python -m immo_commun.envoi`) et ne part qu'avec l'option `--confirmer`.

### 8. Modifier le profil, le barème fiscal ou le modèle

Pour le profil, dites ce qui change (« change mon adresse »). Les règles fiscales sont dans `renta/bareme/fiscalite.yaml` : à mettre à jour à chaque loi de finances, ou à remplacer pour un projet avec l'option `--fiscalite`. Pour les rubriques de l'étude, copiez `renta/modeles/modele-defaut.yaml` sous le nom `~/.config/immo-skills/mon-modele-renta.yaml` et modifiez-le (par exemple `masquer: true` sous une rubrique).

## La famille de skills

| Skill | Pour qui | Ce qu'il fait | Dépôt |
|---|---|---|---|
| Renta | particuliers investisseurs | rentabilité locative, impôt, revente, TRI | [AppraiseParis/renta-skill](https://github.com/AppraiseParis/renta-skill) |
| AVM | agents et mandataires | avis de valeur d'un appartement ou d'une maison | [AppraiseParis/avm-skill](https://github.com/AppraiseParis/avm-skill) |
| Expertisia | experts, notaires et fiscalistes | expertise en valeur vénale, onze types de biens | [AppraiseParis/expertisia-skill](https://github.com/AppraiseParis/expertisia-skill) |

Les trois s'installent d'un coup depuis [AppraiseParis/immo-skills](https://github.com/AppraiseParis/immo-skills).

## Ce que fait chaque skill

| | Renta | AVM | Expertisia |
|---|---|---|---|
| Pour qui | particuliers investisseurs | agents et mandataires | experts, notaires, fiscalistes |
| Question posée | l'investissement locatif est-il rentable ? | à quel prix mettre le bien en vente ? | quelle est la valeur vénale, défendable ? |
| Biens | appartement, maison, immeuble, commerce, bureaux | appartement, maison | onze types : logement, immeuble, terrain, commerce, bureaux, hôtel, exploitation, exception, rural, viager |
| Calcul | rentabilité, crédit, fiscalité (4 régimes), revente, TRI, notation sur 100 | moteur de l'application Expertisia, réglages par questions fermées | moteur de l'application Expertisia, curseurs réglés par l'expert |
| Méthodes de valeur | prix comparé aux ventes DVF proches | comparaison, capitalisation si loué | toutes celles de la Charte de l'expertise, pondérées |
| Résultat | cash-flow, rendements, DSCR, scénarios, note | valeur, fourchette ± 8 %, prix de présentation, fiabilité | valeur vénale, fourchette, décotes justifiées, réserves |
| Données publiques | taxe foncière, zone tendue, encadrement, loyers, DPE, vacance, population et dynamique démographique, logements et emploi, ventes, IRL | taxe foncière, DPE, argiles, bruit, antennes, ventes, population et dynamique démographique, logements et emploi, zone tendue, encadrement | les mêmes, plus PLU, risques, IRL |
| Âge de la population | note : malus si plus de seniors que de jeunes | ligne de contexte | ligne de contexte |
| Logements, emploi, revenus (INSEE) | note : chômage réel, malus si chômage ou vacance élevés | ligne de contexte | ligne de contexte |
| Note de secteur renta.immo | dans la note sur 100 | rubrique facultative, au choix de l'agent | rubrique facultative, au choix de l'expert |
| Lecture des pièces | annonce, dossier d'investisseur | annonce, DPE, titre, plans, notes de visite | titre, diagnostics, bail, PV d'AG, plans, comptes ; extraits surlignés en annexe |
| Rapport | PDF d'étude d'investissement + Excel | PDF d'avis de valeur + Excel | PDF de rapport d'expertise ou d'avis court + Excel |
| Envoi par e-mail | oui, après accord | oui, au vendeur, après accord | oui, après accord |

L'IA ne fixe jamais la valeur ni le loyer : elle lit les pièces et rédige, le calcul est déterministe.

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
| `scripts/dossier.py` | la comparaison avec un dossier d'investisseur et les scénarios |
| `scripts/proposition.py` | l'analyse critique d'une proposition reçue en PDF |
| `scripts/moteur_app/` | le moteur des immeubles, commerces et bureaux, copié d'Expertisia |
| `references/fiche-dossier.yaml` | les champs à relever dans un dossier |
| `references/fiche-proposition.md` | ce que l'assistant relève dans une proposition |
| `exemples/` | un projet simple, trois dossiers d'investisseur et trois propositions, tous fictifs |

## Personnaliser le rapport

Le PDF reprend par défaut la présentation du rapport que l'application Renta exporte : même page de garde, mêmes polices, mêmes couleurs, mêmes tableaux. Vous n'avez rien à régler pour l'obtenir. Deux fichiers permettent de le mettre à votre image : votre profil et le modèle.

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

Le fichier de modèle (`modeles/modele-defaut.yaml`) règle ce que contient le dossier : quelles rubriques, dans quel ordre, avec quels intitulés, et les textes qui reviennent à chaque fois (réserves, mentions). Copiez-le sous le nom `~/.config/immo-skills/mon-modele-renta.yaml` pour le modifier : hors du dossier du skill, il survit aux mises à jour. Par exemple, retirez une rubrique en ajoutant `masquer: true` sous son nom.

### Reprendre le style d'un de vos rapports

À venir : vous donnerez au skill un PDF de vos rapports, et il en reprendra la mise en page (couleurs, polices, disposition) dans une feuille de style à votre nom.

### Mise en page du PDF

Par défaut, le PDF reproduit le rapport d'investissement de l'application renta.immo : mêmes rubriques dans le même ordre, mêmes titres, mêmes tableaux. Les gabarits Jinja2 sont dans `renta/scripts/immo_commun/gabarits/`, une rubrique par fichier, et chacun cite la fonction de l'application qu'il recopie. Votre marque (`--marque`) remplace le nom de l'application : nom, logo, couleur des titres, police. L'option `--generique` revient à la mise en page du modèle (`--modele`).

### Ce qu'il faut pour le PDF

Le PDF est produit à partir d'une page HTML. Le moteur utilisé est WeasyPrint, installé par `requirements.txt` ; sur Mac, il a besoin de la bibliothèque Pango (`brew install pango`), et sur Linux des paquets Pango habituels. À défaut, le skill se sert de Chrome ou Chromium s'il en trouve un sur l'ordinateur (la variable `IMMO_CHROME` peut indiquer son chemin). Sans aucun des deux, il produit une version plus simple de la mise en page avec reportlab, et le dit. L'option `--html fichier.html` garde aussi la page HTML, qui s'ouvre dans un navigateur.

## Ligne de commande et données DVF

Aucune base de ventes n'est à installer. Le script lit en ligne les ventes du secteur du bien : les fichiers officiels des arrondissements à Paris, l'API du Cerema ailleurs. Quand l'environnement d'exécution n'a pas accès à internet (c'est le cas de ChatGPT), l'assistant passe par le serveur MCP public de data.gouv.fr (`https://mcp.data.gouv.fr/mcp`), à ajouter comme connecteur. La marche à suivre est dans `renta/references/dvf.md`.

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

La règle est celle de l'application renta.immo. Le skill garde au plus 12 ventes, les plus proches du bien et les plus semblables :

1. À Paris, le cercle part du bien et s'arrête à la 30e vente semblable (même type, surface à ± 15 %, moins
   de deux ans), à 1 km au plus. Ailleurs, la recherche s'élargit de 1 à 2 puis 5 km, puis à la commune.
2. Il écarte les ventes de plus de 24 mois, d'une surface hors de ± 15 %, trop éloignées, au prix au m²
   aberrant, ou hors Paris vendues avec une annexe. En zone peu dense, les seuils passent à 36 mois et ± 30 %.
3. Il classe les autres selon la distance, la surface et la date, et prend la médiane des 12 premières.
   Le prix de vente n'est pas actualisé.
4. S'il reste moins de 5 ventes, il compare à la médiane de la commune sur cinq ans, et le rapport l'écrit.

La règle est dans `renta/scripts/ventes_proches.py`. Les mêmes ventes donnent toujours la même sélection. La liste,
avec le motif de chaque vente, est dans `comparables.json`.

L'utilisateur peut écarter ou imposer une vente par son identifiant de mutation :

```json
"comparables_choix": {
  "exclure": {"2025-1382686": "vente entre apparentés, acte consulté"},
  "inclure": {"2026-607766": "même immeuble, même étage"},
  "nombre": [5, 15]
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
locales). Pour ajouter ou retirer une source, demandez-le à l'assistant ou écrivez
`~/.config/immo-skills/mes-sources.yaml` : il est fusionné par-dessus et survit aux mises à jour (même nom : remplacée ; `retirer: true` : écartée).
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
| Âge de la population : seniors (65 ans et plus) pour 100 jeunes (moins de 20 ans), évolution annuelle, soldes naturel et migratoire | INSEE, recensement (API Melodi) | notation : −1 point si les seniors sont plus nombreux que les jeunes, −2 si la population baisse aussi ou au-delà de 130 |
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
- Ventes DVF lues en ligne à chaque étude (fichiers de data.gouv.fr à Paris, API du Cerema ailleurs) : seules celles du secteur du bien servent, et les données sont celles du dernier millésime publié.
- Moteur de calcul déterministe. L'IA lit et met en forme ; elle ne donne jamais de valeur. Le même dossier donne toujours le même résultat.
- Comparables choisis par un score documenté, pas par l'IA : on sait pourquoi chaque vente est retenue ou écartée.
- Règles fiscales dans un fichier YAML séparé du code, chacune datée et sourcée : elles se relisent et se mettent à jour sans programmer.
- Export PDF et Excel, sans interface graphique : le skill tourne dans un assistant ou en ligne de commande, sans serveur à maintenir.

## Limites

Pour un immeuble, un commerce ou des bureaux, l'étude ne donne pas de note sur 100 et aucune vente publique ne permet de comparer le prix. Hors de France, ni le prix ni le loyer ne sont vérifiés.

Simulation indicative : pas de quotient familial, report de déficit simplifié, résidence principale non traitée. Pour une SCI ou un cas complexe, voyez un comptable.

## Le socle commun

`renta/scripts/immo_commun/` est partagé par les trois skills (Renta, AVM, Expertisia) et recopié à l'identique dans chacun pour qu'ils s'installent seuls. Il contient l'interrogation des ventes DVF, le géocodage, le chargement des fichiers YAML, la consigne de lecture des pièces, l'export PDF (thèmes `rapport_html.py` et `themes/`, polices sous licence OFL) et Excel et l'envoi par e-mail. Il porte aussi le choix des comparables (`selection.py`), l'étude de marché (`marche.py`) et les données publiques (`donnees.py`). Sa version est dans `immo_commun/VERSION`. Une correction faite ici doit être reportée dans les deux autres dépôts, sauf les gabarits `gabarits/renta/`, propres à ce skill.

Le moteur des immeubles, commerces et bureaux, et la lecture des ventes (`moteur_app/selection.py`), sont des copies de ceux d'Expertisia. `python outils/synchro_moteur.py --expertisia ../expertisia-skill` signale un écart, et `--maj` recopie.

## Tests

```bash
IMMO_SCRIPTS=renta/scripts python -m unittest discover -s tests
```

Les tests tournent sur des ventes fictives et sans réseau. Ils passent aussi à chaque push (GitHub Actions).

## Licence

AGPL-3.0, voir `LICENSE`. Lisez aussi [l'avertissement](AVERTISSEMENT.md) : absence de garantie, responsabilité de l'utilisateur, données personnelles et obligations de la licence.
