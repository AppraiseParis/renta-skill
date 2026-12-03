# Renta (skill)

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

## Installer le skill

Le dossier `renta/` est le skill : un fichier `SKILL.md`, des scripts Python et des fichiers YAML. Il s'installe tel quel.

Dans Claude (application web ou de bureau) : compressez le dossier `renta/` en `.zip` (ou lancez `bash outils/empaqueter.sh`, qui produit `dist/renta.zip`), puis ajoutez-le dans Réglages, Capacités, Skills.

Dans Claude Code : copiez le dossier dans `~/.claude/skills/` (pour tous vos projets) ou dans `.claude/skills/` d'un projet.

Dans ChatGPT : le format `SKILL.md` est le même, importez le même `.zip`.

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

## Limites

Simulation indicative : pas de quotient familial, report de déficit simplifié, résidence principale non traitée. Pour une SCI ou un cas complexe, voyez un comptable.

## Le socle commun

`renta/scripts/immo_commun/` est partagé par les trois skills (Renta, AVM, Expertisia) et recopié à l'identique dans chacun pour qu'ils s'installent seuls. Il contient l'interrogation des ventes DVF, le géocodage, le chargement du barème YAML, la consigne de lecture des pièces, l'export PDF et Excel et l'envoi par e-mail. Sa version est dans `immo_commun/VERSION`. Une correction faite ici doit être reportée dans les deux autres dépôts.

## Tests

```bash
IMMO_SCRIPTS=renta/scripts python -m unittest discover -s tests
```

Les tests tournent sur des ventes fictives et sans réseau. Ils passent aussi à chaque push (GitHub Actions).

## Licence

MIT, voir `LICENSE`.
