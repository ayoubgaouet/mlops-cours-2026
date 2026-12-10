# Mission autonome — Lab 4 : une image plus légère

Auteur : Ayoub Gaouet (travail seul)

## 1. Le problème

L'image `scoring-api` occupait 535 Mo sur disque, dont l'essentiel dans `/deps` (264 Mo). Le plus
gros paquet, pandas (75 Mo), n'est jamais utilisé par l'API : il était importé uniquement parce
que `src/dataset_config.py` l'importait en tête de module.

## 2. La démarche

**Mesure de départ** (`docker history`, puis `du -sm *` dans `/deps`) :

```text
276MB   COPY /deps /deps        |  75  pandas
87.7MB  base Debian             |  67  onnxruntime
41.4MB  compilation de Python   |  43  numpy  (+ 27 numpy.libs)
4.93MB  apt-get                 |  17  uvloop
```

**Leviers essayés, chacun dans une image séparée :**

| Variante | Sur disque | Compressée | `/deps` | Gain (disque) | Retenue ? |
|---|---|---|---|---|---|
| départ | 535 Mo | 125 Mo | 264 Mo | — | — |
| `uvicorn` sans `[standard]` | 507 Mo | 118 Mo | 242 Mo | 5 % | non : perd uvloop et httptools pour peu |
| sans les dossiers `tests` | 468 Mo | 112 Mo | 211 Mo | 12,5 % | oui |
| sans pandas | 427 Mo | 102 Mo | 182 Mo | 20,2 % | oui |
| **sans pandas ni `tests`** | **407 Mo** | **99 Mo** | **166 Mo** | **23,9 %** | **oui** |
| + sans `__pycache__` | 381 Mo | 92 Mo | 147 Mo | 28,8 % | non (voir ci-dessous) |
| base `python:3.12-alpine` | — | — | — | — | échec |

**Ce qui n'a pas marché ou a été écarté :**

- Alpine : le build échoue, `No matching distribution found for onnxruntime==1.30.0` (pas de
  paquet précompilé pour cette base).
- Supprimer `__pycache__` gagne encore 26 Mo, mais avec `PYTHONDONTWRITEBYTECODE=1` Python
  recompile à chaque démarrage. Temps jusqu'à `/health` : 3,9 s avec le cache, 5,0 s sans (une
  seule mesure par variante, sur une VM lente).

**Changements retenus :** import de pandas déplacé dans les fonctions qui l'utilisent
(`src/dataset_config.py`), `pandas` retiré de `packaging/requirements.txt`, suppression des
dossiers `tests`/`test` après `pip install` dans le builder.

## 3. La preuve

| Mesure | Avant | Après | Gain |
|---|---|---|---|
| `docker images` (disque) | 535 Mo | 407 Mo | **−23,9 %** |
| `docker inspect .Size` (compressé) | 125,2 Mo | 99,0 Mo | **−20,9 %** |
| `du -sm /deps` | 264 Mo | 166 Mo | −37 % |

Les deux images lancées côte à côte (ports 8010 et 8011), mêmes requêtes envoyées aux deux :

```text
sample_request: 1 prédictions, écart max = 0.0, réponses identiques = True
test.csv (200 lignes): 200 prédictions, écart max = 0.0, réponses identiques = True
/health identique = True
/metadata identique = True

avant : uid=10001(ml) gid=10001(ml) groups=10001(ml)
après : uid=10001(ml) gid=10001(ml) groups=10001(ml)
pandas dans l'image : None
```

`pytest tests/test_dataset_config.py` : 9 passed. `ruff check src/` : All checks passed.
`make check-m4` : toutes les vérifications passent avec la nouvelle image.

## 4. Les limites

- `src/dataset_config.py` est partagé avec les autres étapes du projet : un nouvel
  `import pandas` en tête de module ferait échouer l'API au démarrage dans cette image. Seul un
  test du conteneur le détecterait.
- Les fonctions qui manipulent des DataFrames ne sont plus utilisables dans l'image de serving.
- La suppression des dossiers `tests` repose sur leur nom : un paquet qui importerait un module
  de ce nom à l'exécution casserait. Vérifié ici seulement sur les routes appelées.
- Les 67 Mo d'onnxruntime et les 70 Mo de numpy restent : aller plus loin demanderait de compiler
  une version réduite d'onnxruntime, hors du temps de la mission.
