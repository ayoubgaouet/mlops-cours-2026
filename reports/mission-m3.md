# Mission autonome du Lab 3 : un défaut que le contrat laissait passer

**Auteur :** Ayoub Gaouet (travail individuel) · **Date :** 9/12/2026 · **Dataset :** german-credit

## 1. Le problème

Le contrat Great Expectations (`scoring_contract`, 67 expectations) accepte un fichier où les
**montants de crédit sont exprimés en milliers d'euros** au lieu d'euros (`credit_amount` ÷ 1000,
soit des valeurs de 0,25 à 18,4 au lieu de 250 à 18 424). C'est une erreur d'unité classique chez
un fournisseur de données, et elle fausse complètement le modèle (les montants paraissent
1000 fois trop petits). La cause est dans la génération de la suite (`src/validate_data.py`) : la
borne basse des colonnes numériques est **0** (`min_value=0.0` quand toutes les valeurs
d'entraînement sont positives), et la borne haute est large (`max + étendue`). Toute valeur
positive est donc admise, quelle que soit son échelle.

## 2. La démarche

1. Relu le générateur de la suite : repéré le plancher à 0 de la section 3, annoncé comme
   attrapant « les erreurs grossières (signe, unité) ». Le signe est bien attrapé (test 1.4 du
   lab), mais pas une unité plus petite.
2. Fabriqué le fichier faux (`credit_amount` ÷ 1000, arrondi à 3 décimales, reste inchangé).
   Première tentative du script en échec (`ModuleNotFoundError: src`, lancé hors de la racine du
   repo), corrigée avec `PYTHONPATH`.
3. Choisi la correction : une règle d'**échelle** sur la médiane de chaque colonne numérique
   (`ExpectColumnMedianToBeBetween`), entre 1/2 et 2 fois la médiane d'entraînement. La médiane,
   plutôt que la moyenne, est robuste aux valeurs extrêmes. Le facteur 2 est un compromis : assez
   serré pour refuser une erreur d'unité, assez large pour ne pas bloquer le drift ordinaire que
   `detect_drift` traite (le scénario simulé du lab, montants × 1,4, doit rester accepté par le
   contrat).
4. Ajouté la règle dans le **générateur** (`median_bounds` et une boucle « 3 bis » dans
   `build_expectations`) plutôt qu'à la main dans `gx/` : la suite reste générée depuis les
   données d'entraînement, et `--build-suite` la régénère (74 expectations au lieu de 67).

## 3. La preuve

Avant (contrat à 67 expectations) :

```text
$ python ~/mission_defaut.py /tmp/dataset_milliers.csv
colonne : credit_amount | avant : min=250 médiane=2319.5 max=18424
colonne : credit_amount | après : min=0.25 médiane=2.3195 max=18.424
$ python -m src.validate_data /tmp/dataset_milliers.csv
  "success": true,  "n_checks": 67,  "n_failed": 0      (code retour 0 : le fichier faux passe)
```

Après (contrat à 74 expectations, `python -m src.validate_data --build-suite`) :

```text
fichier propre (raw)          : "success": true,  "n_checks": 74, "n_failed": 0
fichier en milliers d'euros   : "success": false, "n_failed": 1
    expect_column_median_to_be_between(credit_amount) : médiane entre 1158 et 4634   (code 1)
données corrompues (simulate) : "success": false, "n_failed": 4  (les 3 d'origine + la médiane de duration)
drift simulé (test × 1,4…)    : "success": true,  "n_failed": 0  (toujours accepté par le contrat)
```

`make check-m3` reste à 20/20. La suite régénérée est dans `gx/expectations/scoring_contract.json`
(`git diff gx/` ne change que la suite, plus deux identifiants internes de GX).

## 4. Les limites

Le contrôle n'attrape **que les changements d'échelle supérieurs à un facteur 2**. Trois fichiers
fabriqués pour le tester passent encore (`success: true`), ce qui est prouvé, pas supposé :
- montants × 1,5 (par exemple une conversion de devise) : sous le seuil, donc accepté ;
- 900 doublons exacts sur 1000 lignes (un export rejoué 10 fois) : aucune règle d'unicité, et
  german-credit n'a pas de clé primaire sur laquelle l'exiger ;
- montants mélangés entre clients (mêmes valeurs, mauvaises lignes) : la distribution, donc la
  médiane, est inchangée ; seul un test de cohérence entre colonnes le verrait.

D'autres limites : le facteur 2 est choisi à la main (un jeu d'entraînement très asymétrique
demanderait un autre seuil) ; pour une colonne dont la médiane d'entraînement est **nulle**,
la règle ne détecte pas une réduction d'échelle : une médiane nulle le reste quel que soit le
facteur (le repli sur une fraction de l'étendue ne protège que d'une dérive de la médiane).
Aucune colonne numérique de german-credit n'est dans ce cas ; sur un autre jeu, il faudrait une
statistique d'échelle non nulle (écart interquartile ou MAD), comme le suggère la revue automatique ; et les
images du pipeline (1.2.0) ont été construites **avant** ce changement : la règle ne s'applique
dans KFP qu'après une reconstruction avec un nouveau tag, que je n'ai pas faite ici.
