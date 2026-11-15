# Mise à jour – Couche de sécurité Ada/SPARK

**Auteur :** Ibrahim · **Date :** 15 novembre 2026 · **Branche :** `ibrahim-spark-verification`

## En bref

Ma partie (section 9.2 du plan) est terminée :

- **Règles de sécurité** : autorisation, validation, anti-rejeu, transitions
  d'état, validation du ML.
- **Contrôleur avec état** : SPARK garde lui-même le dernier numéro de
  séquence et l'état du système, et passe dans un **état sûr** (arrêt, seul
  `STATUS` accepté) après 5 rejets récents.
- **ML facultatif** : sans évaluation ML, seules les règles déterministes
  décident (configuration « SPARK seul »). Une sortie ML hors plage ou
  incohérente est rejetée.
- **GNATprove** : 16/16 vérifications prouvées, aucune hypothèse ni
  justification manuelle. Les 8 propriétés de la section 6 du plan sont
  couvertes.
- **Programme exécutable** qui lit le JSON de `spark_adapter.py` sur stdin et
  répond en JSON sur stdout.
- **Client Python** `integration/spark_process.py` et **31 tests** de bout en
  bout (`tests/test_spark_process.py`).

Détails : [README.md](README.md) (utilisation, protocole) et
[VERIFICATION.md](VERIFICATION.md) (rapport du livrable 10.5).

## Pour Sami et Ryan (intégration)

1. Compiler une fois dans `spark/` : `alr build`.
2. Utiliser la couche SPARK depuis Python :

   ```python
   from integration.spark_process import SparkSecurityLayer

   with SparkSecurityLayer(stateful=True) as spark:
       result = spark.decide(spark_request)  # requête de build_spark_request()
   ```

3. **Deux modes** :
   - sans état (par défaut) : chaque ligne du jeu de données est évaluée
     seule, avec son `Previous_Sequence` et son `Current_State` ;
   - `stateful=True` : pour la simulation en direct, SPARK suit l'état
     lui-même. Le simulateur ne doit exécuter que les commandes acceptées.
4. **Configuration « SPARK seul »** : ne pas envoyer `Classification`,
   `Threat_Score` ni `Confidence`.

## Changements à prévoir côté Python

- **Températures décimales** : SPARK accepte maintenant une décimale
  (ex. 22.5). La vérification « Decimal temperature requires team
  agreement » dans `spark_adapter.py` peut être retirée.
- **Plage 16–30 °C** : le simulateur accepte encore 10–35 °C
  (`MIN_TEMPERATURE` / `MAX_TEMPERATURE` dans `simulator/simulator.py`).
- **Champ `Source`** (facultatif) : s'il est envoyé, SPARK n'accepte que
  `authorized_user`.
- Les tests `tests/test_ml_spark_pipeline.py` ont besoin du modèle entraîné
  `results/random_forest_model.joblib`, qui n'est pas dans le dépôt.
