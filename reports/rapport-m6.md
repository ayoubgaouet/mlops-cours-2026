# Rapport — Lab 6 : CI/CD/CT de bout en bout

Auteur : Ayoub Gaouet (travail seul) · Fork : `ayoubgaouet/mlops-cours-2026` ·
Dataset : `german-credit` (`name` de dataset.yaml) · Image en prod à la fin du lab :
`ghcr.io/ayoubgaouet/mlops-cours-2026/scoring-api:2.1.8` · `@champion` : v 12

## 1. Architecture

```text
 vous (git push) ──► GitHub (fork, branche main)
                        │  (1) push déclenche
                        ▼
                  GitHub Actions « CI scoring »  ── lint + tests ──► build + test de fumée
                        │                                                │ (2) pousse l'image
                        │ (3) commit « gitops(staging) » sur main        ▼
                        │     (jeton GITHUB_TOKEN du workflow)         GHCR (ghcr.io, public)
                        ▼
                    Git : k8s/overlays/{staging,prod}  ◄── gitops.py : commits « canary / promote »
                        ▲  (4) Argo CD tire (poll 60 s)                   (bot du webhook, avec mes droits)
                        │
                     Argo CD (kind) ──► KServe InferenceService staging / prod (Knative) ◄── kubelet tire l'image de GHCR

 Evidently (trigger_ct detect) ──► MLflow (lot + rapport, expérience scoring-drift)
        │ (5) POST /drift + jeton
        ▼
 Webhook CT (FastAPI, 127.0.0.1:8095) ──► KFP (7 composants, gate) ──► MLflow (@challenger → @champion)
        │ (6) si PROMUE : export ONNX, commit « ct: scoring-model vN », attend la CI,
        │     vérifie staging, canary 10 %, analyse naïve, promotion à 100 %
        └──► git push sur origin/main (copie de travail jetable)
```

Qui pousse, qui tire :

| Flèche | Qui pousse | Qui tire |
|---|---|---|
| Code → GitHub | moi (`git push`) ou le bot du webhook (mes droits) | GitHub Actions (déclencheur) |
| Image → GHCR | la CI (`docker/build-push-action`, `GITHUB_TOKEN`) | kubelet des nœuds kind |
| Tag staging → Git | la CI (commit `gitops(staging)`) | Argo CD (poll toutes les 60 s) |
| Canary / promotion → Git | `pipelines.gitops` (moi ou le bot) | Argo CD |
| Rapport de dérive → MLflow | `trigger_ct detect` | webhook (via `data_uri`), KFP |
| Événement de dérive → webhook | `trigger_ct send` (jeton Bearer) | le webhook (vérifie le jeton) |
| Modèle → registre | KFP (`register-challenger`, `promotion-gate`) | le webhook (`promoted_version`), l'export ONNX |

Argo CD tire toujours depuis Git : le cluster n'a pas besoin d'être joignable depuis Internet.

## 2. Temps du cycle

Démo de l'étape 9 (VM, horloge UTC) : dérive × 1,7, run KFP `91a3ba0d`.
Sources : journal du webhook, `git log --format='%cd %s'`, API KFP, onglet Actions.

| Étape | Début | Fin | Durée |
|---|---|---|---|
| Dérive détectée → run KFP lancé | 21:00:22 | 21:00:46 | 24 s |
| Pipeline CT (ingest → gate) | 21:00:46 | 21:10:41 | 9 min 55 s |
| Commit du modèle → image publiée (CI) | 21:11:03 | 21:13:22 | 2 min 19 s |
| Image publiée → staging servi | 21:13:22 | 21:15:47 | 2 min 25 s |
| Canary 10 % → promotion 100 % | 21:15:47 | 21:16:59 | 1 min 12 s |
| **Cycle complet** | 21:00:22 | 21:16:59 | **16 min 37 s** |

Le pipeline CT domine (60 %), car la VM n'a qu'un processeur et le pipeline tourne dans des
pods qui se partagent ce cœur (7 composants, dont la validation des données avec Great
Expectations et l'entraînement). Pour le raccourcir : cache KFP des étapes inchangées, image de
composants préchargée, plus de CPU, et un jeu d'entraînement échantillonné. La CI (2 min) et
Argo CD (poll 60 s) pèsent peu en comparaison.

Une première tentative avec la dérive × 2 s'est arrêtée à la 2ᵉ étape : le contrat de données
(`validate-data`) a refusé le lot (bornes de `age` et `duration` dépassées : borne haute = max +
(max − min), environ 131 pour `age` alors que × 2 monte à 150). C'est la protection qui joue son
rôle, mais l'énoncé annonce un succès avec × 2 : j'ai donc refait la démo avec × 1,7, qui reste
dans le contrat.

## 3. Gates et décisions

- Gate de promotion (KFP, `promotion-gate`) : règles `roc_auc >= 0,7` et
  `business_cost <= coût du champion`. Challenger v12 : roc_auc 0,8094, coût métier 108.
  Champion v11 : roc_auc 0,8099, coût métier 113. Décision : **v12 PROMUE** (coût plus bas,
  AUC équivalente).
- Canary : 10 % du trafic vers `2.1.8` en prod, puis analyse naïve du webhook (50 prédictions
  sur la nouvelle révision, aucune erreur tolérée) : aucune erreur, décision **promotion à
  100 %** (`gitops(prod): promote 100% 2.1.8`). Contrôle final : 60 requêtes sur 60 servies par
  `2.1.8` avec `model_version` 12. Le canary manuel de l'étape 8 (2.1.7) a mesuré 181 / 19 sur
  200 requêtes (attendu environ 90 / 10).

## 4. Points d'attention

- Sécurité du webhook : le jeton `CT_WEBHOOK_TOKEN` est dans `.env` (non versionné) ; un appel
  sans jeton renvoie 401. Le webhook n'écoute que sur 127.0.0.1 : il ne faut pas l'exposer tel
  quel. Il tourne avec mes droits Git, donc quiconque peut l'appeler avec le jeton peut pousser
  sur `main`.
- Gate humaine ou automatique : en mode automatique (étape 9), la promotion est décidée par la
  gate puis par une analyse naïve, sans humain. C'est acceptable pour un exercice ; en
  production, `CT_AUTO_RELEASE=0` (arrêt avant la mise en production) ou une PR à approuver.
- Retour arrière : trois niveaux. Trafic (`canary 0 --push`, la révision précédente reste chaude),
  alias `@champion` (`rollback --push` le restaure) et Git (`git revert` d'un commit `gitops(prod)`).
  Les trois sont des commits : Argo CD applique, rien n'est fait à la main sur le cluster
  (l'auto-réparation annule les `kubectl patch`, vérifié : canary passé à 50 % puis remis à 100 %
  par Argo CD en moins de deux minutes).
- Secrets : le jeton du webhook (`.env`), le jeton de la CI (`GITHUB_TOKEN`, éphémère) et mon
  accès Git (clé SSH) sont les seuls. Aucun n'est dans Git. Le jeton du webhook est lisible par
  quiconque a accès à la VM.
- Incidents rencontrés : le pod SeaweedFS portait une adresse IP d'un autre nœud (réseau entre
  nœuds kind rompu après un redémarrage de la VM) : détection de dérive bloquée sur l'envoi
  d'artefacts à MLflow ; corrigé en recréant le pod (données sur volume persistant).

## 5. Différences avec la prod

- Secrets managés (External Secrets, coffre) à la place d'un `.env`, et un bot dans le cluster
  avec un jeton à droits limités (une seule branche, un seul dossier), plutôt que mes droits.
- Une PR relue plutôt qu'un commit direct sur `main` pour les promotions (le webhook ouvrirait
  une PR, une gate humaine l'approuverait) ; protection de la branche `main`.
- Environnements séparés : clusters distincts staging et prod, pas de kind sur une VM à un cœur.
- Analyse du canary par vraies métriques (Lab 7) plutôt que 50 requêtes sans erreur.
- Registre privé avec signature d'images (cosign) et épinglage par digest (le tag mutable
  `2.1.8` n'est pas immuable).
- Données réellement récentes et étiquetées : ici la « dérive » est fabriquée en multipliant des
  colonnes, et le ré-entraînement réutilise les mêmes étiquettes.
- Audit, sauvegardes (DR) et métriques métier suivies dans le temps.

## 6. Captures d'écran

À joindre dans `reports/` (je ne peux pas les prendre moi-même, l'interface d'Argo CD et de KFP
n'est accessible que dans la VM) :

- Argo CD : Applications `scoring-staging` et `scoring-prod` Synced / Healthy ;
- KFP : run `91a3ba0d` réussi, avec le rapport de la gate (v12 PROMUE) ;
- onglet Actions : runs verts (n° 6, 7, 8 sur `main`) ;
- `kubectl get isvc -n scoring` pendant le canary.
