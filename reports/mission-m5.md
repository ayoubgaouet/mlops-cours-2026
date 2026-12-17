# Mission Lab 5 — tenir la charge mieux, sans changer de machine

Auteur : Ayoub Gaouet (travail seul)

## 1. Le problème

À 1000 utilisateurs, le service sature (P95 de 20 s ou plus, plusieurs % de `502`). La VM n'a
qu'un vCPU : lancer des pods supplémentaires n'ajoute aucune capacité, et leur démarrage ainsi que
leur fonctionnement prennent du CPU aux requêtes.

## 2. La démarche

Même charge à chaque essai (1000 utilisateurs, 100/s, 3 min), image 2.0.0, un seul paramètre
changé par rapport à la référence (1 à 5 pods, `scaleTarget: 200`).

| Essai | Changement | Requêtes/s | P95 (ms) | P99 (ms) | Erreurs (%) |
|---|---|---|---|---|---|
| base | référence | 122.6 | 21000 | 31000 | 4.85 |
| base2 | référence, répétée | 104.0 | 20000 | 32000 | 6.03 |
| max1 | `maxReplicas: 1` | 149.2 | 12000 | 25000 | 0.95 |
| min3 | `minReplicas: 3` | 145.8 | 16000 | 22000 | 3.13 |
| min3bis | `minReplicas: 3`, répété | 82.5 | 28000 | 36000 | 5.79 |
| probe | sonde : `periodSeconds` et `timeoutSeconds` à 10 | 138.7 | 18000 | 29000 | 5.08 |
| target1000_1 | `scaleTarget: 1000` | 154.2 | 11000 | 66000 | 0.64 |
| target1000_2 | `scaleTarget: 1000`, répété | 155.7 | 10000 | 54000 | 0.98 |

Ce qui n'a pas marché :
- `min3` semblait réduire les erreurs, mais la répétition ne le confirme pas : écarté.
- la sonde plus patiente reste au niveau de la référence (deux réglages changés ensemble, car ils
  forment une seule sonde).
- `max1` marche (un seul essai) mais `make check-m5` exige `maxReplicas` ≥ 2 : écarté. Il a
  suggéré la piste suivante : rester à un pod sans interdire d'en créer d'autres.

## 3. La preuve

Commandes (la référence puis le réglage retenu) :

```bash
sed '/canaryTrafficPercent/d' serving/scoring-isvc-canary.yaml | kubectl apply -f -  # référence : v2 à 100 %, sans la ligne canaryTrafficPercent
kubectl apply -f serving/scoring-isvc-v2-tuned.yaml    # scaleTarget: 1000
ISVC_HOST=scoring-model-predictor.scoring.example.com uv run locust -f serving/locustfile.py \
  --host http://localhost:30080 --users 1000 --spawn-rate 100 --run-time 3m --headless \
  --only-summary --csv=reports/m5/mission_<essai>
uv run python serving/locust_report.py "reports/m5/mission_<essai>"
```

Avant : `mission_base` P95 21000 ms, 4,85 % d'erreurs ; `mission_base2` P95 20000 ms, 6,03 %.
Après : `mission_target1000_1` P95 11000 ms, 0,64 % ; `mission_target1000_2` P95 10000 ms, 0,98 %.

Gain : P95 de **−45 % à −52 %**, erreurs de **−80 % à −89 %**, au-delà des 25 % demandés. Pendant
les deux essais, le trafic allait à 100 % sur la révision `00010` et un seul pod a tourné
(18 relevés sur 18). Les CSV sont dans `reports/m5/mission_*_stats.csv`.

Coût : un seul pod (moins de mémoire qu'avec plusieurs) ; démarrage à froid sans objet ici
(`minReplicas: 1`, comme la référence).

## 4. Les limites

- **Le P99 se dégrade** : 54 à 66 s contre 31 à 32 s. Une petite part des requêtes attend bien plus
  longtemps dans la file du pod unique.
- Le réglage est propre à cette VM à 1 vCPU : `scaleTarget: 1000` empêche en pratique de monter en
  charge. Sur une machine avec plusieurs cœurs, il serait mauvais.
- Un seul pod : pas de redondance.
- Deux répétitions seulement, avec une forte variance sur cette VM (voir `min3`).
- Locust partage le CPU avec le service : le débit mesuré n'est pas celui du service seul.
- Pendant les essais, `kubectl wait` sur l'InferenceService dépassait son délai alors que les pods
  étaient prêts : `status.observedGeneration` (11) restait en retard sur `metadata.generation`
  (12), probablement après un changement qui ne modifiait pas le Knative Service. Le routage a été
  vérifié sur la Route. Après les essais, l'InferenceService a été supprimé puis recréé depuis
  `serving/scoring-isvc-v2-tuned.yaml`, et `make check-m5` passe à 14/14. La répartition canary
  et les essais ci-dessus datent d'avant cette recréation.
