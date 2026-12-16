#!/usr/bin/env python3
"""Garde le skill renta aligné sur l'application renta.immo.

Le calcul du skill (`renta/scripts/renta.py`, `app_renta.py`) reprend les règles de l'application
renta.immo. Cet outil compare la version de l'application sur laquelle le skill est aligné
(`renta/SOURCE.json`) au journal des versions de l'application, et liste les versions publiées
depuis, avec leurs titres : chacune est à relire, et à reporter si elle touche au calcul, aux
alertes ou au rapport.

  python outils/synchro_appli.py --appli ../renta-immo          # contrôle, code 1 si l'appli a avancé
  python outils/synchro_appli.py --appli ../renta-immo --maj    # après report : enregistre la version
"""
import argparse
import json
import os
import re
import subprocess
import sys

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SOURCE = os.path.join(RACINE, "renta", "SOURCE.json")
VERSION = re.compile(r"^## \[([\d.]+)\][^\n]*\n(.*?)(?=^## \[|\Z)", re.M | re.S)


def cle(v):
    return tuple(int(x) for x in v.split("."))


def journal(appli):
    with open(os.path.join(appli, "CHANGELOG.md"), encoding="utf-8") as f:
        texte = f.read()
    return [(m.group(1), re.findall(r"^### (.+)$", m.group(2), re.M)) for m in VERSION.finditer(texte)]


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--appli", required=True, help="dépôt de l'application renta.immo (renta-immo)")
    ap.add_argument("--maj", action="store_true", help="après report : enregistre la version de l'application")
    a = ap.parse_args()

    versions = journal(a.appli)
    tete = versions[0][0]
    try:
        commit = subprocess.run(["git", "-C", a.appli, "rev-parse", "--short=9", "HEAD"], capture_output=True,
                                text=True, check=True).stdout.strip()
    except (OSError, subprocess.CalledProcessError):
        commit = ""
    if a.maj:
        with open(SOURCE, "w", encoding="utf-8") as f:
            json.dump({"_note": "Version de l'application renta.immo sur laquelle le skill est aligné. "
                                "Écrit par outils/synchro_appli.py --maj.", "version": tete, "commit": commit},
                      f, ensure_ascii=False, indent=1)
            f.write("\n")
        print(f"✓ Skill aligné sur renta.immo {tete} ({commit}).")
        return 0

    with open(SOURCE, encoding="utf-8") as f:
        aligne = json.load(f)["version"]
    a_relire = [(v, t) for v, t in versions if cle(v) > cle(aligne)]
    print(f"Application : {tete} ({commit}) — skill aligné sur {aligne}")
    if not a_relire:
        print("✓ Skill aligné sur l'application.")
        return 0
    print(f"\n{len(a_relire)} version(s) publiée(s) depuis, à relire :")
    for v, titres in reversed(a_relire):
        print(f"  {v}")
        for t in titres:
            print(f"    - {t}")
    return 1


if __name__ == "__main__":
    sys.exit(main())
