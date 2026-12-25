# Mission autonome — Lab 6 : une régression que la chaîne ne voit pas

Auteur : Ayoub Gaouet (travail seul, pas de binôme) · Fork : `ayoubgaouet/mlops-cours-2026` ·
PR : `ayoubgaouet/mlops-cours-2026#12`

## 1. Le problème

Le seuil de décision livré avec le modèle (`packaging/model/metadata.json`, clé `threshold`) peut
passer de 0,32 à 0,9 sans qu'aucun test, aucune étape de la CI ni aucune gate ne réagisse. L'API
ne signale alors plus aucun mauvais payeur, alors que `dataset.yaml` dit qu'un faux négatif coûte
5 et un faux positif 1.

## 2. La démarche

- Je suis parti de ce que la chaîne vérifie : les tests de `tests/test_serve.py`, le contrat du
  modèle versionné (`test_modele_versionne_conforme_au_contrat`), le test de fumée de l'image
  (le conteneur démarre, `/version` répond, une prédiction est renvoyée) et les gates du pipeline
  CT. Les gates ne se déclenchent qu'au ré-entraînement : un modèle (ou un fichier de
  métadonnées) modifié et commité à la main n'y passe jamais.
- Premier candidat écarté : changer le format de la réponse de `/predict`. Les tests
  (`test_predict_coherent_avec_le_seuil`, clés vérifiées) le voient.
- Candidat retenu : le seuil. Le seul contrôle existant est `0.0 < seuil < 1.0`, qui accepte
  0,9. Le test de fumée ne regarde que le code HTTP de `/predict`.
- Contrôle ajouté : `test_seuil_versionne_coherent_avec_le_cout_metier` (dans
  `tests/test_serve.py`). Il lit la matrice de coûts dans le contrat (`contract.cost_false_negative`
  et `contract.cost_false_positive`) et exige un seuil ≤ 0,5 quand un faux négatif coûte au moins
  autant qu'un faux positif. Rien n'est écrit en dur : la condition vient de `dataset.yaml`.
- Les PR ne publient aucune image (`github.event_name != 'pull_request'`) : je pouvais donc
  démontrer la régression sur la PR sans rien envoyer à GHCR ni à staging.

## 3. La preuve

Tout se passe dans la PR n° 12, un commit par étape.

**Avant : la régression passe (run vert).** Commit `352be0b`, seuil 0,9.

```text
$ grep -n '"threshold"' packaging/model/metadata.json
9:  "threshold": 0.9,
$ uv run pytest -q tests/test_serve.py
10 passed, 1 warning in 7.52s
```

CI GitHub Actions, PR n° 12 : run « CI scoring » n° 9, **vert**, 1 min 31 s (lint + tests, puis
image construite et test de fumée passés).

Effet réel de la régression, mesuré avec l'API en mémoire (`TestClient`) sur 200 dossiers du
jeu de test (60 vrais mauvais payeurs) :

```text
seuil=0.9    : 0/200 dossiers signales a risque ; 60 vrais mauvais payeurs, 0 detectes
seuil=0.3182 : 115/200 dossiers signales a risque ; 60 vrais mauvais payeurs, 51 detectes
```

**Après : le contrôle bloque (run rouge).** Commit `7ddf504`, même seuil 0,9.

```text
$ uv run pytest -q tests/test_serve.py
E   AssertionError: seuil 0.9 > 0,5 alors qu'un faux négatif coûte 5.0 contre 1.0 pour un faux
    positif : le modèle laisserait passer les mauvais payeurs
1 failed, 10 passed
```

CI : run n° 10, **rouge**, 45 s. Le job `build` dépend de `test` (`needs: test`) : l'image n'est
pas construite, rien n'est publié ni déployé.

**Régression annulée (run vert).** Commit `4d25f4f`, seuil 0,3182 rétabli : run n° 11, **vert**,
1 min 29 s.

## 4. Les limites

- Le contrôle ne vérifie que le seuil. Un modèle dégradé de façon autre (poids faussés,
  mauvaises colonnes ordonnées, modèle d'un autre jeu de données) avec un seuil raisonnable passe
  toujours. Il faudrait un test de performance sur un jeu d'évaluation figé (non versionné ici :
  `data/` est ignoré par Git et absent de la CI).
- La borne 0,5 est volontairement large (le seuil livré est 0,32, le seuil optimal théorique
  1/6). Un seuil à 0,45 serait lui aussi dangereux et passerait.
- Le contrôle ne s'applique qu'aux PR et aux pushs sur `main`. Un `workflow_dispatch` sur une
  branche exécute le même job `test`, mais publie l'image si le test est vert ; seule la
  promotion en staging est limitée à `main`.
- Une modification du seuil par variable d'environnement (`DECISION_THRESHOLD`) dans le
  manifeste de déploiement n'est pas couverte : elle passe par `k8s/`, que ce test ne lit pas.
- La mission a été faite seul ; la démonstration est reproductible avec les trois commits de la
  PR.
