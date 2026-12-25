#!/usr/bin/env python3
"""Garde le moteur des immeubles, commerces et bureaux identique à celui du skill Expertisia.

Les fichiers de `renta/scripts/moteur_app/` sont recopiés tels quels depuis expertisia-skill.
`SOURCE.json` garde la version d'origine et l'empreinte de chaque fichier.

  python outils/synchro_moteur.py                                   # vérifie que la copie n'a pas été modifiée
  python outils/synchro_moteur.py --expertisia ../expertisia-skill  # compare à l'original, code 1 si écart
  python outils/synchro_moteur.py --expertisia ../expertisia-skill --maj   # recopie et enregistre
"""
import argparse
import hashlib
import json
import os
import shutil
import sys

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ICI = os.path.join(RACINE, "renta", "scripts", "moteur_app")
SOURCE = os.path.join(ICI, "SOURCE.json")


def empreinte(chemin):
    with open(chemin, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()[:16]


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--expertisia", help="dépôt expertisia-skill")
    ap.add_argument("--maj", action="store_true", help="recopie les fichiers et enregistre leur version")
    a = ap.parse_args()
    if a.maj and not a.expertisia:
        sys.exit("--maj demande --expertisia")
    with open(SOURCE, encoding="utf-8") as f:
        src = json.load(f)
    ecarts = [n for n, e in src["empreintes"].items() if empreinte(os.path.join(ICI, n)) != e]
    if ecarts and not a.maj:
        sys.exit("Copie modifiée sur place : " + ", ".join(ecarts))
    if not a.expertisia:
        return print("Moteur conforme à SOURCE.json")
    skill = os.path.join(a.expertisia, "expertisia")
    orig = os.path.join(skill, "scripts", "moteur_app")
    with open(os.path.join(orig, "defauts.json"), encoding="utf-8") as f:
        formulaire = json.load(f)["f"]
    differe = [n for n in src["empreintes"] if empreinte(os.path.join(orig, n)) != empreinte(os.path.join(ICI, n))]
    regles = sorted(k for k, v in src["formulaire"].items() if formulaire.get(k) != v)
    if not differe and not regles:
        print("Moteur identique à celui d'Expertisia")
    elif not a.maj:
        sys.exit(f"Expertisia a changé. Fichiers : {', '.join(differe) or 'aucun'}. Réglages : {', '.join(regles) or 'aucun'}. "
                 "Relisez, puis relancez avec --maj")
    if a.maj:
        for n in src["empreintes"]:
            shutil.copyfile(os.path.join(orig, n), os.path.join(ICI, n))
            src["empreintes"][n] = empreinte(os.path.join(ICI, n))
        src["formulaire"].update({k: formulaire[k] for k in src["formulaire"] if k in formulaire})
        with open(os.path.join(skill, "VERSION"), encoding="utf-8") as f:
            src["expertisia_skill"] = f.readline().strip()
        with open(os.path.join(orig, "SOURCE.json"), encoding="utf-8") as f:
            s = json.load(f)
        src["application"] = s.get("version") or s.get("application") or src["application"]
        with open(SOURCE, "w", encoding="utf-8") as f:
            json.dump(src, f, ensure_ascii=False, indent=1)
            f.write("\n")
        print("Copie mise à jour ; relancez les tests")


if __name__ == "__main__":
    main()
