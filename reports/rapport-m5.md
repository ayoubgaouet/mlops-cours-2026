# Rapport — Lab 5 : serving avec KServe

Auteur : Ayoub Gaouet (travail seul) · Dataset : german-credit · Modèle : `scoring-model` v10 ·
Seuil de décision servi : 0.3182

## 1. Résumé

L'InferenceService `scoring-model` (mode Knative, image FastAPI + ONNX Runtime du Lab 4) est servi
par la passerelle Kourier sur `localhost:30080`, avec autoscaling KPA sur le débit. La version
2.0.0 a reçu 10 % du trafic puis a été promue. Réglage final (mission) :
`serving/scoring-isvc-v2-tuned.yaml`, `scaleTarget: 1000`, de 1 à 5 pods.

Conditions de mesure, différentes de l'énoncé : VM à **1 vCPU** et 12 Go (hyperviseur Windows
actif, mode NEM), Locust sur la même machine que le cluster. Faute de CPU réservable, les
`requests` CPU ont été baissées à 100m pour l'activator, la passerelle Kourier, le contrôleur
net-kourier et le modèle (autoscaling et canary). Les `limits` sont inchangées.

## 2. Benchmark de latence

Sortie de `serving/locust_report.py` (requêtes `/predict` seulement), image 1.0.0, cible
200 requêtes/s par pod, 0 à 5 pods.

| Run | Requêtes | RPS | P50 (ms) | P95 (ms) | P99 (ms) | Erreurs (%) |
|---|---|---|---|---|---|---|
| run_100 | 11536 | 98.0 | 710 | 1400 | 3000 | 0.01 |
| run_500 | 19101 | 107.1 | 3200 | 9700 | 22000 | 0.68 |
| run_1000 | 15261 | 85.7 | 9400 | 24000 | 33000 | 9.96 |

Point de saturation : dès 100 utilisateurs. Le débit reste autour de 100 requêtes/s quand la charge
est multipliée par 10, et c'est la latence qui absorbe la différence (P99 de 3 s à 33 s). RPS max
observé sur ces trois runs : 107. Les erreurs sont toutes des `502 Bad Gateway`. Le facteur
limitant le plus probable est le processeur unique, partagé entre Locust, le cluster et les pods.
Le débit mesuré inclut donc la limite du générateur de charge.

## 3. Scale-up observé

| Run | Pods (max observé) | CPU moyen par pod | Temps pour atteindre ce nombre de pods |
|---|---|---|---|
| run_100 | 2 | 215m | 46 s (2e pod prêt à 115 s) |
| run_500 | 2 | 134m | 12 s |
| run_1000 | 3 | 146m | 13 s |

Les 5 pods ne sont jamais atteints : l'autoscaler vise 140 requêtes/s par pod (70 % de 200) et le
débit total ne dépasse pas 107 requêtes/s. Sous charge, les pods perdent souvent leur état prêt
(0 pod prêt pendant une grande partie de run_1000). Chaque run démarre avec les pods laissés par le
précédent. CPU : moyenne des relevés `kubectl top` supérieurs à 30m, échantillon toutes les 10 s.

Scale-to-zero : 0 pod **94 s** après que la révision est prête, sans trafic · démarrage à froid
(`curl -w`) : **6,7 s**, puis 0,006 s à chaud.

## 4. Analyse canary

- Répartition observée sur 200 requêtes : **179 × 1.0.0 / 21 × 2.0.0**.
- Cohérent avec 90/10 : on attend 20 réponses v2, écart type √(200 × 0,1 × 0,9) ≈ 4,2 ; 21 est
  à moins d'un quart d'écart type.
- Les adresses `latest-…` et `prev-…` répondent bien 2.0.0 et 1.0.0.
- Décision : **promotion à 100 %**. La v2 ne change pas le modèle (v10, même seuil), seulement
  la route `/version` et le champ `api_version`. Limite : décision prise sur la répartition et des
  réponses correctes, sans suivi de la latence ni du taux d'erreur par version.

## 5. Points d'amélioration

- Mesurer avec Locust hors de la machine du cluster, sur au moins 4 vCPU : le RPS max d'un pod
  serait alors connu, et `scaleTarget` pourrait être fixé à partir de cette mesure.
- Répéter chaque essai au moins trois fois et comparer les médianes : sur cette VM, un réglage qui
  paraissait bon (3 pods minimum, 3,13 % d'erreurs) a donné 5,79 % à la seconde mesure.
- Faire le canary avec des métriques par révision (taux d'erreur, P95) et un rollback automatique.
  Preuve : une v2 volontairement défaillante doit être retirée sans intervention.

## 6. (Optionnel) Comparatif des serveurs et bonus batch

Non réalisé : Triton demande environ 15 Go de disque, indisponibles dans la VM.
