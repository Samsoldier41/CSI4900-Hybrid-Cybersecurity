# Rapport de vérification du projet

**Auteur :** Ibrahim · **Date :** 29 novembre 2026 · **Version testée :** `main` au commit `82f57b2` (PR #4, #5 et #6 fusionnées)

## Méthode

Le projet a été vérifié **en partant de zéro**, comme le ferait le
professeur : suppression des données, des modèles et du programme SPARK
compilé, puis tout regénéré en suivant les instructions des README.

Machine : macOS (Apple Silicon), Python 3.9, GNAT FSF 16.1.0, gnatprove 16.1.0.

## Résultat global

| Vérification | Commande | Résultat |
|---|---|---|
| Génération du trafic normal | `cd simulator && python command_generator.py` | ✅ |
| Jeu de données ML | `python ml/dataset_builder.py` | ✅ |
| Jeu de données avec attaques | `python attacks/build_dataset.py` | ✅ |
| Random Forest | `python ml/random_forest_model.py` | ✅ précision 0,93 |
| Régression logistique | `python ml/logistic_regression_model.py` | ✅ précision 0,89 |
| Comparaison des modèles | `python ml/compare_models.py` | ✅ |
| Détection par type d'attaque | `python ml/attack_type_evaluation.py` | ✅ |
| Importance des variables | `python ml/feature_importance.py` | ✅ |
| Détecteur ML | `python ml/detector.py` | ✅ |
| Compilation SPARK | `cd spark && alr build` | ✅ aucun avertissement |
| Preuves formelles | `alr exec -- gnatprove -P spark_security.gpr --level=2` | ✅ **16/16 prouvées** |
| Contrôle par mutation | `python spark/demo/mutation_check.py` | ✅ **5/5 bugs détectés** |
| Tests automatisés | `python -m pytest` | ✅ **75/75 passent** |
| Démo SPARK seul | `spark/bin/spark_security_main --stateful < spark/demo/requests.jsonl` | ✅ |
| Démo complète | `python integration/demo.py` | ✅ **10/10 étapes** |
| Comparaison des 3 configurations | `python integration/evaluate_configs.py` | ✅ |

Les objectifs 1 à 11 du plan sont couverts. Reste l'objectif 12 : rapport
final, présentation et démonstration.

## Comparaison des configurations

Flux de 700 événements (466 normaux, 234 attaques). « Attaque » = positif,
« rejet » = prédiction positive.

| Configuration | Précision | Rappel | F1 | Taux de faux positifs | Attaques acceptées |
|---|---:|---:|---:|---:|---:|
| ML seul | 0,87 | 0,72 | 0,79 | 5,4 % | 66 |
| SPARK seul | 0,80 | 0,41 | 0,58 | 0,0 % | 138 |
| **Hybride ML + SPARK** | **0,93** | **1,00** | **0,91** | 10,1 % | **0** |
| Hybride, opérateur têtu | 0,48 | 1,00 | 0,56 | 77,9 % | 0 |

### Par type de trafic (normal = % accepté, attaques = % bloqué)

| Trafic | ML seul | SPARK seul | Hybride |
|---|---:|---:|---:|
| Normal | 94,6 % | 100 % | 89,9 % |
| Rejeu | 11,1 % | 100 % | 100 % |
| Non autorisé | 100 % | 100 % | 100 % |
| Inondation | 100 % | 0 % | 100 % |
| Température hors plage | 0 % | 100 % | 100 % |
| Transition interdite | 0 % | 100 % | 100 % |
| Message malformé | 28,6 % | 100 % | 100 % |

**À retenir :**
- **66 attaques sur 234** ont été classées « normales » par le ML mais
  bloquées par SPARK (19 transitions, 16 rejeux, 16 températures,
  15 messages malformés).
- **SPARK seul laisse passer l'inondation** (pas d'horloge) ; le ML la
  détecte à 100 %.
- **Le ML ne détecte presque pas le rejeu** (11 %) ; SPARK le bloque à 100 %.
- L'hybride ne laisse passer **aucune attaque**, au prix de 47 faux
  positifs du ML.

### Performance

| Configuration | ML (ms) | SPARK (ms) | Total (ms) | Commandes/s |
|---|---:|---:|---:|---:|
| ML seul | 10,71 | – | 10,71 | 93 |
| SPARK seul | – | 0,017 | 0,020 | 46 232 |
| Hybride | 10,72 | 0,031 | 10,76 | 93 |

SPARK ajoute moins de 0,3 % au temps de traitement ; le ML représente
presque tout le coût.

### Pannes du ML (7/7 conformes)

| Cas | Décision | Raison |
|---|---|---|
| ML indisponible, commande valide | ACCEPT | `VALID_COMMAND` |
| Score de 7,0 | REJECT | `INVALID_ML_ASSESSMENT` |
| Classe qui contredit le score | REJECT | `INVALID_ML_ASSESSMENT` |
| ML dit « normal », source non autorisée | REJECT | `UNAUTHORIZED_SOURCE` |
| ML dit « normal », 80 °C | REJECT | `INVALID_TEMPERATURE` |
| ML dit « normal », séquence rejouée | REJECT | `REPLAYED_COMMAND` |
| ML dit « suspect », commande valide | REJECT | `ML_THREAT_DETECTED` |

## Problèmes trouvés

| # | Problème | Gravité | Responsable |
|---|---|---|---|
| 1 | **Les résultats changent à chaque exécution** : le simulateur et le générateur d'attaques n'ont pas de graine aléatoire fixe. La précision du Random Forest est passée de 0,96 (25 nov.) à 0,93, et les attaques bloquées par SPARK seulement de 69 à 66. Il faut des chiffres reproductibles pour le rapport. | Importante | Sami, Ryan |
| 2 | **Le README principal est périmé** : il affiche encore les résultats de développement (Random Forest à 100 %), des limites déjà réglées, et une structure sans `spark/`, `integration/`, `tests/` ni `docs/`. | Importante | Sami |
| 3 | **Plage de température non alignée** : le simulateur et `rule_ok` (`live_simulation.py`) utilisent encore 10–35 °C au lieu des 16–30 °C choisis. | Moyenne | Sami, Ryan |
| 4 | **État sûr et faux positifs du ML** : avec un opérateur qui n'envoie jamais `STATUS`, seulement 22 % des commandes normales sont acceptées, car les faux positifs du ML déclenchent l'état sûr. C'est un compromis voulu (sécurité contre disponibilité), à expliquer dans les limites du rapport. | À documenter | Ibrahim |
| 5 | `results/*.jsonl` (journaux de sécurité) n'est pas dans le `.gitignore`. | Mineure | – |

Avertissements sans conséquence : 14 avertissements de dépréciation dans
matplotlib/pyparsing pendant les tests, et un `FutureWarning` de pandas dans
`evaluate_configs.py`.

## Reproduire cette vérification

```bash
rm -rf data results spark/bin spark/obj
cd simulator && python command_generator.py && cd ..
python ml/dataset_builder.py
python attacks/build_dataset.py
python ml/random_forest_model.py
cd spark && alr build && alr exec -- gnatprove -P spark_security.gpr --level=2 && cd ..
python -m pytest
python spark/demo/mutation_check.py
python integration/demo.py
python integration/evaluate_configs.py
```
