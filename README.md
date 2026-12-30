<p align="center"><img src="docs/banniere.png" alt="Renta : pour les particuliers investisseurs" width="100%"></p>

# Renta

**Un investissement locatif est-il rentable ?** Donnez une annonce, vos chiffres ou la plaquette d'un vendeur : Renta calcule le rendement, l'impôt et la revente, puis sort une étude en PDF et en Excel.

Pour les particuliers qui veulent des chiffres vérifiables avant de voir leur banque ou leur comptable.

[Installer](#installer) · [Première demande](#première-demande) · [Guide complet](docs/guide.md) · [Avertissement](AVERTISSEMENT.md)

## Le rapport en images

<p align="center"><a href="docs/captures/fiche-critique.png"><img src="docs/captures/fiche-critique.png" alt="Fiche de synthèse critique : chiffres annoncés et refaits, points fragiles, pièces manquantes, questions à poser" width="720"></a></p>

**La fiche critique** d'une proposition reçue en PDF : chiffres annoncés et refaits, points fragiles avec leur page, questions à poser.

<table>
<tr>
<td width="50%" valign="top"><a href="docs/captures/scenarios.png"><img src="docs/captures/scenarios.png" alt="Tableau des scénarios : prix de vente, gain et TRI selon six hypothèses" width="100%"></a><br><br><b>Les scénarios</b> : le TRI de 13,7 % tombe à 1,23 % quand les deux aléas se cumulent.</td>
<td width="50%" valign="top"><a href="docs/captures/synthese.png"><img src="docs/captures/synthese.png" alt="Synthèse d'une étude locative : score de 39 sur 100, trois scénarios" width="100%"></a><br><br><b>La synthèse</b> d'une étude locative : ce studio obtient 39/100, et l'étude dit pourquoi.</td>
</tr>
</table>

<sub>Pages tirées de deux dossiers fictifs, livrés dans renta/exemples/. Cliquez pour agrandir.</sub>

## Ce qu'il fait

- **Calcule** le rendement brut et net, l'effort mensuel, l'impôt, la plus-value et le TRI, année par année.
- **Compare** les régimes fiscaux : micro-foncier, foncier réel, micro-BIC, LMNP au réel.
- **Situe le prix** face aux ventes proches et semblables (DVF).
- **Refait les calculs d'un dossier d'investisseur** reçu en PDF, avec la page de chaque chiffre.
- **Note le projet sur 100**, ligne par ligne, et teste plusieurs scénarios.

**Biens couverts.** Appartement, maison, immeuble de rapport, murs de commerce, bureaux. Hors de France, il refait les calculs du dossier, sans ventes comparables ni fiscalité locale.

**Le rôle de l'IA.** Le loyer est le vôtre : l'assistant n'en propose jamais. Il lit les pièces et rédige ; un script fait les calculs, et le même projet donne toujours le même résultat.

## Installer

**Comme plugin**, pour rester à jour sans réinstaller. À faire une seule fois :

- **Claude (web, bureau, Cowork)** : ouvrez [la page des plugins](https://claude.ai/customize/plugins), Add, Add marketplace, saisissez `AppraiseParis/immo-skills`, puis ajoutez renta. Activez « Sync automatically » si l'option vous est proposée ; sinon, « Check for updates » récupère la dernière version.
- **Claude Code** : les deux commandes ci-dessous, puis `/plugin`, onglet Marketplaces, immo-skills, et activez la mise à jour automatique (elle est coupée par défaut).

```
/plugin marketplace add AppraiseParis/immo-skills
/plugin install renta@immo-skills
```

<details>
<summary><b>En une ligne de commande</b> (macOS, Linux, Windows)</summary>

Sous macOS et Linux. Si Claude Code est présent, la commande installe le plugin et active sa mise à jour automatique ; sinon, elle copie le skill dans `~/.claude/skills/` :

```bash
curl -fsSL https://raw.githubusercontent.com/AppraiseParis/immo-skills/main/installer.sh | bash -s -- renta
```

Sans `-s -- renta`, la commande installe les trois skills (renta, avm, expertisia).

Sous Windows, dans PowerShell :

```powershell
$env:IMMO_SKILLS="renta"; irm https://raw.githubusercontent.com/AppraiseParis/immo-skills/main/installer.ps1 | iex
```

Aucun compte GitHub n'est nécessaire. Un skill copié se met à jour en relançant la commande. Gardez une seule méthode par ordinateur, pour ne pas avoir le skill en double.

</details>

<details>
<summary><b>Par le zip, pour ChatGPT</b> ou Claude sans plugin</summary>

Le zip ne se met pas à jour seul, il faut réimporter chaque version. Téléchargez `renta.zip` dans la dernière [release](https://github.com/AppraiseParis/renta-skill/releases), ou produisez-le avec `bash outils/empaqueter.sh`, puis ajoutez-le dans Réglages, Capacités, Skills. ChatGPT lit le même format et importe le même `.zip`. Pour les ventes DVF, ChatGPT a besoin du connecteur public de data.gouv.fr (`https://mcp.data.gouv.fr/mcp`, voir `renta/references/dvf.md`).

</details>

## Première demande

> Je veux acheter un studio de 28 m² au 10 rue Oberkampf à Paris 11e, 290 000 €, 12 000 € de travaux, pour le louer meublé 1 150 € par mois. J'apporte 40 000 €, crédit sur 20 ans à 3,4 %. Je suis dans la tranche à 30 %. Est-ce rentable ?

1. L'assistant demande en une fois ce qui manque : apport, crédit, location nue ou meublée, tranche d'imposition, durée.
2. Il résume le résultat en cinq lignes et signale les points d'attention.
3. Vous changez une hypothèse, il relance le calcul.
4. Vous récupérez le PDF et l'Excel. L'envoi par e-mail attend votre accord.

Au premier rapport, l'assistant vous propose d'ajouter votre nom, votre logo et vos couleurs. Ce profil sert aux trois skills.

## Aller plus loin

- [Tout ce que fait le skill](docs/guide.md#ce-que-fait-le-skill)
- [Personnaliser le rapport (logo, couleurs, rubriques)](docs/guide.md#personnaliser-le-rapport)
- [Ligne de commande et données DVF](docs/guide.md#ligne-de-commande-et-données-dvf)
- [Données publiques utilisées](docs/guide.md#données-publiques)
- [Limites](docs/guide.md#limites)

## Les trois skills

| Skill | Pour qui | Ce qu'il fait |
|---|---|---|
| [Renta](https://github.com/AppraiseParis/renta-skill) | particuliers investisseurs | rentabilité locative, impôt, revente |
| [AVM](https://github.com/AppraiseParis/avm-skill) | agents et mandataires | avis de valeur, appartement ou maison |
| [Expertisia](https://github.com/AppraiseParis/expertisia-skill) | experts, notaires, fiscalistes | expertise en valeur vénale |

Le [tableau comparatif](https://github.com/AppraiseParis/immo-skills#ce-que-fait-chaque-skill) et l'installation des trois d'un coup sont dans [immo-skills](https://github.com/AppraiseParis/immo-skills).

## Auteur et licence

Anthony Aouate, expert immobilier, cabinet [Appraise Paris](https://www.appraiseparis.com). Pour le joindre, passez par le formulaire de contact du site.

AGPL-3.0, voir `LICENSE`. Lisez aussi [l'avertissement](AVERTISSEMENT.md) : absence de garantie, responsabilité de l'utilisateur, données personnelles et obligations de la licence.
