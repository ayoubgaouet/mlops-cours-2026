"""Schémas du Lab 7 (PNG) : flux du lab, architecture d'observabilité, budget d'erreur.

Régénérer (depuis la racine du repo) :
    uv run --no-project --with matplotlib python tools/diagrams/lab7_diagrams.py
Sortie : labs/m7-monitoring/img/*.png
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from lab0_diagrams import (  # noqa: E402
    LIGHT, MUTED, NAVY, ORANGE, PALE_NAVY, PALE_ORANGE, PALE_TEAL, TEAL, WHITE,
    arrow, box, canvas, plt, title,
)

OUT = Path(__file__).resolve().parents[2] / "labs" / "m7-monitoring" / "img"
RED = "#DC2626"
PALE_RED = "#FEE2E2"


def save(fig, name):
    OUT.mkdir(parents=True, exist_ok=True)
    fig.savefig(OUT / name, dpi=150, facecolor=WHITE)
    plt.close(fig)


def flux_lab7():
    fig, ax = canvas(16, 7)
    title(ax, "Le Lab 7 en un coup d'œil",
          "Voir ce que fait le modèle en production, alerter quand ça compte, décider sur des faits.")
    steps = [
        ("1", "/metrics", "métriques\nmétier +\njournal JSON"),
        ("2", "Déployer", "CI → staging\npuis canary\npar Git"),
        ("3", "Stack", "Prometheus\nGrafana\nAlertmanager"),
        ("4", "PodMonitor", "chaque\nrévision\nscrapée"),
        ("5", "Dashboard", "trafic, P95,\nscores,\nrefus"),
        ("6", "Dérive", "CronJob\nEvidently\n(PSI)"),
        ("7", "Logs", "Loki +\nAlloy"),
        ("8", "Alertes", "SLO, burn\nrate,\nrunbooks"),
        ("9", "Démo", "dérive →\nalerte →\nré-entraîn."),
        ("10", "Canary", "6 garde-fous\n→ promotion\nou retour"),
    ]
    for k, (num, name, sub) in enumerate(steps):
        x = 2 + k * 15.8
        seance = k < 5
        box(ax, x, 12, 14, 36, name, sub, fill=PALE_TEAL if seance else PALE_NAVY,
            edge=TEAL if seance else NAVY, ssize=8.5, tsize=10.5)
        ax.text(x + 7, 51, num, ha="center", fontsize=13, color=TEAL if seance else NAVY, fontweight="bold")
        if k:
            arrow(ax, x - 1.8, 30, x, 30, "", color=NAVY, lw=1.2)
    ax.text(40, 4, "En séance : étapes 1 à 5", ha="center", fontsize=12, color=TEAL, fontweight="bold")
    ax.text(120, 4, "En autonomie : étapes 6 à 10 et la mission", ha="center", fontsize=12, color=NAVY,
            fontweight="bold")
    save(fig, "00-lab7-flux.png")


def architecture():
    fig, ax = canvas(16, 9)
    title(ax, "Qui produit quoi, qui lit quoi",
          "Prometheus va lire (pull) ; ce qui ne peut pas être lu (un job qui s'arrête) passe par le Pushgateway.")
    box(ax, 4, 44, 36, 18, "API de scoring (KServe)", "GET /metrics : compteurs,\nhistogrammes\n"
        "stdout : 1 ligne JSON\npar prédiction", fill=PALE_TEAL, edge=TEAL, tsize=11.5, ssize=9.5)
    box(ax, 62, 44, 36, 18, "Prometheus", "scrape toutes les 15 s\n(PodMonitor : chaque révision)\n"
        "règles d'alerte", fill=PALE_NAVY, edge=NAVY, tsize=12, ssize=9.5)
    arrow(ax, 62, 53, 40, 53, "lit /metrics", color=NAVY, lw=1.8, lsize=9.5)
    box(ax, 120, 52, 36, 12, "Grafana", "tableau de bord\n(Prometheus + Loki)", fill=LIGHT, edge=NAVY,
        tsize=11.5, ssize=9.5)
    box(ax, 120, 34, 36, 12, "Alertmanager", "→ Slack, selon la\ngravité + runbook", fill=PALE_RED,
        edge=RED, tsize=11.5, ssize=9.5)
    arrow(ax, 98, 56, 120, 58, "requêtes PromQL", color=MUTED, lw=1.3, lsize=9)
    arrow(ax, 98, 47, 120, 41, "alertes", color=RED, lw=1.5, lsize=9)
    box(ax, 4, 14, 36, 14, "Alloy → Loki", "logs de tous les pods\n(rétention 72 h)", fill=LIGHT, edge=MUTED,
        tsize=11.5, ssize=9.5)
    arrow(ax, 22, 44, 22, 28, "journal JSON", color=MUTED, lw=1.4, lsize=9, loff=(8, 0))
    box(ax, 50, 10, 40, 18, "CronJob Evidently (15 min)", "demandes de la dernière heure (Loki)\n"
        "vs train.csv (DVC) → PSI\npar variable", fill=PALE_ORANGE, edge=ORANGE, tsize=11.5, ssize=9.5)
    arrow(ax, 40, 20, 50, 20, "relit", color=MUTED, lw=1.4, lsize=9)
    box(ax, 100, 12, 26, 12, "Pushgateway", "ml_drift_score\nml_drift_detected", fill=LIGHT, edge=NAVY,
        tsize=11, ssize=9)
    arrow(ax, 90, 18, 100, 18, "pousse", color=ORANGE, lw=1.5, lsize=9)
    arrow(ax, 108, 24, 86, 44, "lit", color=NAVY, lw=1.4, lsize=9, loff=(4, 0))
    save(fig, "01-architecture.png")


def budget():
    fig, ax = canvas(16, 7)
    title(ax, "SLO, budget d'erreur et burn rate",
          "On n'alerte pas sur un pic : on alerte quand le budget du mois part trop vite.")
    ax.add_patch(plt.Rectangle((6, 30), 148, 12, facecolor=PALE_TEAL, edgecolor=TEAL, lw=1.5))
    ax.text(80, 36, "SLO : 99,5 % des requêtes /predict sans erreur sur 30 jours", ha="center", va="center",
            fontsize=12, color=NAVY, fontweight="bold")
    ax.add_patch(plt.Rectangle((144, 30), 10, 12, facecolor=PALE_RED, edgecolor=RED, lw=1.5))
    ax.text(149, 46, "budget :\n0,5 %", ha="center", fontsize=10, color=RED, fontweight="bold")
    box(ax, 6, 6, 44, 18, "Burn rate = 1", "le budget dure exactement\n30 jours : tout va bien",
        fill=LIGHT, edge=TEAL, tsize=11.5, ssize=9.5)
    box(ax, 58, 6, 44, 18, "Burn rate = 6 (6 h et 30 min)", "budget épuisé en 5 jours :\nalerte (fuite lente)",
        fill=PALE_ORANGE, edge=ORANGE, tsize=11.5, ssize=9.5)
    box(ax, 110, 6, 44, 18, "Burn rate = 14,4 (1 h et 5 min)", "budget épuisé en 2 jours :\nalerte critique",
        fill=PALE_RED, edge=RED, tsize=11.5, ssize=9.5)
    save(fig, "02-budget.png")


if __name__ == "__main__":
    flux_lab7()
    architecture()
    budget()
    print(f"OK : {OUT}")
