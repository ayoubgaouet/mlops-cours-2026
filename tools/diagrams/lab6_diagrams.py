"""Schémas du Lab 6 (PNG) : flux du lab, trois chaînes autour de Git, boucle GitOps, cycle CT.

Régénérer (depuis la racine du repo) :
    uv run --no-project --with matplotlib python tools/diagrams/lab6_diagrams.py
Sortie : labs/m6-cicd/img/*.png
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from lab0_diagrams import (  # noqa: E402
    LIGHT,
    MUTED,
    NAVY,
    ORANGE,
    PALE_NAVY,
    PALE_ORANGE,
    PALE_TEAL,
    TEAL,
    WHITE,
    arrow,
    box,
    canvas,
    plt,
    title,
)

OUT = Path(__file__).resolve().parents[2] / "labs" / "m6-cicd" / "img"
RED = "#DC2626"
PALE_RED = "#FEE2E2"


def save(fig, name):
    OUT.mkdir(parents=True, exist_ok=True)
    fig.savefig(OUT / name, dpi=150, facecolor=WHITE)
    plt.close(fig)


# 0. Le Lab 6 en un coup d'œil ---------------------------------------------------------------
def flux_lab6():
    fig, ax = canvas(16, 7)
    title(
        ax,
        "Le Lab 6 en un coup d'œil",
        "Plus aucune commande manuelle entre un git push (ou une dérive des données) et la production.",
    )
    steps = [
        ("1", "Tests et\nmanifests", "pytest sans\nMLflow ni\ncluster"),
        ("2", "CI GitHub\nActions", "lint, tests,\nimage publiée\nsur GHCR"),
        ("3", "Argo CD", "installé\ndans le\ncluster kind"),
        ("4", "Applications", "staging et\nprod suivent\nGit"),
        ("5", "Déployer\npar git push", "fusion de PR\n→ staging\nmis à jour"),
        ("6", "Dérive", "rapport\nEvidently\n→ webhook"),
        ("7", "Ré-entraîner", "pipeline KFP\n+ gate\n→ @champion"),
        ("8", "Canary\npar Git", "10 %, puis\n100 % ou\nretour"),
        ("9", "Démo et\nrapport", "dérive → prod\nsans humain"),
    ]
    for k, (num, name, sub) in enumerate(steps):
        x = 2 + k * 17.5
        seance = k < 5
        box(ax, x, 12, 15.5, 36, name, sub, fill=PALE_TEAL if seance else PALE_NAVY,
            edge=TEAL if seance else NAVY, ssize=8.5, tsize=10.5)
        ax.text(x + 7.75, 51, num, ha="center", fontsize=13, color=TEAL if seance else NAVY,
                fontweight="bold")
        if k:
            arrow(ax, x - 2.2, 30, x, 30, "", color=NAVY, lw=1.3)
    ax.text(45, 4, "En séance : étapes 1 à 5", ha="center", fontsize=12, color=TEAL, fontweight="bold")
    ax.text(124, 4, "En autonomie : étapes 6 à 9 et la mission", ha="center", fontsize=12, color=NAVY,
            fontweight="bold")
    save(fig, "00-lab6-flux.png")


# 1. Trois chaînes qui ne se parlent que par Git ---------------------------------------------
def chaines():
    fig, ax = canvas(16, 9)
    title(
        ax,
        "Trois chaînes, un seul point de rencontre : Git",
        "Ni GitHub ni le webhook ne touchent le cluster : ils écrivent dans Git, Argo CD applique.",
    )
    box(ax, 62, 30, 36, 24, "Votre repo GitHub", "main = ce qui est déployé\nk8s/overlays/staging\n"
        "k8s/overlays/prod\npackaging/model/", fill=PALE_ORANGE, edge=ORANGE, tsize=13, ssize=9.5)
    # CI
    box(ax, 4, 56, 44, 16, "CI : GitHub Actions", "déclenchée par chaque push / PR :\nruff, pytest, build, "
        "test de fumée", fill=PALE_TEAL, edge=TEAL, tsize=12, ssize=9.5)
    arrow(ax, 48, 64, 68, 54, "commit du nouveau tag", color=TEAL, lw=1.8, lsize=9.5, loff=(4, 2))
    box(ax, 4, 34, 30, 12, "ghcr.io", "scoring-api:2.1.N", fill=LIGHT, edge=MUTED, tsize=11, ssize=9.5)
    arrow(ax, 20, 56, 20, 46, "publie", color=MUTED, lw=1.3, lsize=9, loff=(5, -1))
    # CD
    box(ax, 112, 56, 44, 16, "CD : Argo CD (dans le cluster)", "relit Git toutes les 1 à 2 min\net applique les "
        "différences", fill=PALE_NAVY, edge=NAVY, tsize=12, ssize=9.5)
    arrow(ax, 112, 62, 98, 50, "tire (pull)", color=NAVY, lw=1.8, lsize=9.5, loff=(6, 0))
    box(ax, 112, 28, 44, 20, "Cluster kind", "scoring-staging : staging\nscoring : prod (canary KServe)\n"
        "images tirées de ghcr.io", fill=LIGHT, edge=NAVY, tsize=12, ssize=9.5)
    arrow(ax, 134, 56, 134, 48, "applique", color=NAVY, lw=1.6, lsize=9, loff=(7, -1))
    # CT
    box(ax, 50, 4, 60, 16, "CT : sur votre poste", "dérive Evidently → webhook → KFP (ré-entraînement + "
        "gate)\n→ bot : commit de packaging/model/", fill=PALE_RED, edge=RED, tsize=12, ssize=9.5)
    arrow(ax, 80, 20, 80, 30, "commit du\nmodèle", color=RED, lw=1.8, lsize=9.5, loff=(7, -2))
    save(fig, "01-trois-chaines.png")


# 2. La boucle GitOps et selfHeal -------------------------------------------------------------
def gitops():
    fig, ax = canvas(16, 8)
    title(
        ax,
        "GitOps : le cluster s'aligne sur Git, jamais l'inverse",
        "Un changement de prod = un commit. Une modification à la main est annulée (selfHeal).",
    )
    box(ax, 6, 26, 36, 26, "Git (état voulu)", "k8s/overlays/prod :\ntag 2.1.7\ncanary 10 %", fill=PALE_ORANGE,
        edge=ORANGE, tsize=12.5, ssize=10)
    box(ax, 62, 26, 36, 26, "Argo CD", "compare Git\net cluster,\ncorrige l'écart", fill=PALE_NAVY,
        edge=NAVY, tsize=12.5, ssize=10)
    box(ax, 118, 26, 36, 26, "Cluster (état réel)", "InferenceService\nscoring-model", fill=LIGHT,
        edge=NAVY, tsize=12.5, ssize=10)
    arrow(ax, 62, 42, 42, 42, "lit", color=NAVY, lw=1.8)
    arrow(ax, 98, 42, 118, 42, "applique", color=NAVY, lw=1.8)
    arrow(ax, 118, 32, 98, 32, "observe", color=MUTED, lw=1.4)
    box(ax, 118, 4, 36, 14, "kubectl patch à la main", "canary 50 %", fill=PALE_RED, edge=RED, tsize=11,
        ssize=10, dashed=True)
    arrow(ax, 136, 18, 136, 26, "", color=RED, lw=1.4)
    ax.text(100, 10, "annulé en moins\nd'une minute", ha="center", fontsize=10.5, color=RED,
            fontweight="bold")
    box(ax, 6, 4, 36, 14, "La bonne façon", "gitops.py deploy --canary 10\n= un commit relisible", fill=PALE_TEAL,
        edge=TEAL, tsize=11, ssize=9.5)
    arrow(ax, 24, 18, 24, 26, "", color=TEAL, lw=1.6)
    save(fig, "02-gitops.png")


# 3. Le cycle CT et sa gate -------------------------------------------------------------------
def ct():
    fig, ax = canvas(16, 8)
    title(
        ax,
        "Le ré-entraînement continu (CT) et sa gate",
        "Un nouveau modèle ne devient champion que s'il fait mieux ; il n'arrive en prod que par Git.",
    )
    items = [
        ("Dérive", "Evidently compare\nle lot récent\nà la référence", PALE_RED, RED),
        ("Webhook", "reçoit l'événement\n(jeton exigé)\nlance KFP", LIGHT, NAVY),
        ("Pipeline KFP", "ré-entraîne sur\nréférence + lot\nrécent étiqueté", PALE_NAVY, NAVY),
        ("Gate", "métrique ≥ seuil\nET coût métier\n≤ champion", PALE_ORANGE, ORANGE),
        ("@champion", "nouvelle version\ndans le Registry\nMLflow", PALE_NAVY, NAVY),
        ("Bot GitOps", "commit de\npackaging/model/\n→ CI → staging", PALE_TEAL, TEAL),
    ]
    for k, (name, sub, fill, edge) in enumerate(items):
        x = 3 + k * 26
        box(ax, x, 26, 22, 26, name, sub, fill=fill, edge=edge, tsize=12, ssize=9.5)
        if k:
            arrow(ax, x - 4, 39, x, 39, "", color=NAVY, lw=1.5)
    box(ax, 81, 4, 22, 13, "Refusé", "le champion\nreste en place", fill=PALE_RED, edge=RED, tsize=11,
        ssize=9.5)
    arrow(ax, 92, 26, 92, 17, "non", color=RED, lw=1.5, lsize=10, loff=(4, -1))
    ax.text(118, 10, "Après la gate, le Registry a changé,\nmais la prod sert toujours l'ancien modèle :\n"
            "rien n'est en prod tant que rien n'est dans Git.", ha="left", fontsize=10, color=NAVY)
    save(fig, "03-ct.png")


if __name__ == "__main__":
    flux_lab6()
    chaines()
    gitops()
    ct()
    print(f"OK : {OUT}")
