# Rapport — Lab 4 : packaging du modèle

Auteur : Ayoub Gaouet (travail seul) · Dataset : `german-credit` · Modèle : `scoring-model` v10

## 1. Comparatif des tailles

| Image | Taille sur disque (`docker images`) | Contenu compressé (`docker inspect`) | CVE HIGH + CRITICAL |
|---|---|---|---|
| `scoring-api:naive` | 2,24 Go | 604 Mo | 488 (482 HIGH, 6 CRITICAL) |
| `scoring-api:optimized` | 407 Mo | 99 Mo | 56 (56 HIGH, 0 CRITICAL) |
| `scoring-api:bentoml` | 1,44 Go | 366 Mo | 117 (116 HIGH, 1 CRITICAL) |

Les deux colonnes de taille diffèrent parce que Docker 29 stocke les images avec containerd :
« disk usage » additionne les couches compressées et décompressées. `make check-m4` lit la
colonne compressée. La ligne `optimized` correspond à l'image après la mission autonome
(avant : 535 Mo sur disque, 125 Mo compressée, voir `mission-m4.md`).

## 2. Comparatif des latences

VM Ubuntu 24.04 à 1 vCPU (VirtualBox en mode NEM), Python 3.12.3, 1000 appels par backend après
10 appels de chauffe.

| Backend | P50 (ms) | P95 (ms) | P99 (ms) |
|---|---|---|---|
| sklearn_pipeline | 8.858 | 16.246 | 23.155 |
| onnx_python | 0.180 | 0.416 | 4.365 |
| onnx_batch_100 | 0.453 | 3.815 | 11.248 |

Sur une ligne, ONNX est 49 fois plus rapide au P50. Les P95/P99 sont bruités : un seul vCPU dans
une VM lente. Le pipeline scikit-learn a été chargé depuis une copie locale de l'artefact
`@champion` (même version 10), le serveur MLflow étant arrêté pour libérer la mémoire.

## 3. Interprétation

- **Pourquoi l'image optimisée est plus petite.** Base `python:3.12-slim` au lieu de
  `python:3.12` (qui embarque compilateurs et paquets Debian de développement) ; construction
  multi-stage (seul `/deps` passe dans l'image finale) ; dépendances de serving uniquement et
  épinglées ; copie fichier par fichier au lieu de `COPY . /app`. L'image naïve copie aussi le
  fichier `.env` (vérifié avec `ls -a`) et tourne en root : elle ne doit jamais être poussée.
- **Pourquoi ONNX est plus rapide.** Pour une seule ligne, le pipeline scikit-learn passe surtout
  du temps hors du calcul : validation du DataFrame, sélection des colonnes par nom, un appel
  Python par transformateur. ONNX Runtime exécute un graphe figé en C++. Le lot de 100 lignes
  coûte 0,45 ms au P50, soit environ 0,005 ms par ligne.
- **Ce que montrent les scans.** Trivy : moins il y a de paquets, moins il y a de CVE (488 contre
  56). ModelScan : aucun problème sur `model.onnx`, mais le fichier est « skipped » (ONNX n'est
  pas lu, il est sûr parce qu'il ne contient pas de code) ; sur les pickles de démonstration,
  1 problème CRITICAL (`posix.system` dans `malicious.pkl`) ; sur le champion au format skops,
  fichiers ignorés et un seul type hors liste de confiance, `numpy.dtype`.

## 4. Choix recommandé

L'image **`optimized`** (FastAPI + ONNX). Elle est la plus petite, a le moins de CVE, tourne en
non-root avec un `HEALTHCHECK`, ne charge aucun pickle et valide les entrées (422). La variante
BentoML est plus rapide à écrire et donne la même probabilité (à 10⁻⁷ près), mais son image est
3,5 fois plus grosse, son modèle est un pickle et elle répond 400 au lieu de 422 : elle ne
conserve pas exactement le contrat de l'API.

## 5. Pistes d'amélioration

- **Reconstruire régulièrement l'image de base et l'épingler par digest.** Mesure : nombre de CVE
  HIGH + CRITICAL du rapport Trivy avant et après (56 aujourd'hui).
- **Tester une base distroless** pour retirer shell et gestionnaire de paquets. Mesure : taille,
  nombre de CVE, et `make check-m4` toujours vert.
- **Plusieurs workers uvicorn** (ou plusieurs réplicas). Mesure : requêtes par seconde et P95
  avec le scénario Locust (non exécuté dans ce lab), mémoire du conteneur.
