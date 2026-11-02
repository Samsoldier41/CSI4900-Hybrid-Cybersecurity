# Mise à jour – Couche de sécurité Ada/SPARK

**Auteur :** Ibrahim · **Date :** 2 novembre 2026 · **Branche :** `ibrahim-spark-implementation` (PR vers `main`)

## En bref

La couche Ada/SPARK prend maintenant la décision finale `ALLOW` / `REJECT`
avec une raison, applique les règles de sécurité déterministes, valide la
sortie du ML, et **GNATprove prouve formellement** que le ML ne peut jamais
faire accepter une commande rejetée par les règles (7/7 vérifications
prouvées).

Cela couvre les semaines 8 et 9 du plan (types, états, règles, contrats ;
autorisation, validation, rejeu, transitions d'état).

## Ce qui a été fait

### 1. Remise en ordre du projet Alire

- Les sources `security.ads` / `security.adb` étaient à la racine de `spark/`,
  donc **jamais compilées ni prouvées** par le projet. Elles sont maintenant
  dans `spark/src/`.
- Suppression des fichiers compilés à la main (`.o`, `.ali`) et du paquetage
  vide généré par Alire.
- `.gitignore` complété (`obj/`, `lib/`, `alire/`, `config/`, `share/`,
  `*.o`, `*.ali`).

### 2. Le validateur `Validate_Command`

Il reçoit un `Command_Data` et renvoie un `Validation_Result`
(`Decision` + `Reason`). Les règles sont appliquées dans cet ordre ; la
première qui échoue donne la raison du rejet :

| # | Règle | Raison du rejet |
|---|-------|-----------------|
| 1 | Le message doit être valide | `INVALID_MESSAGE` |
| 2 | La source doit être autorisée | `UNAUTHORIZED_SOURCE` |
| 3 | Le numéro de séquence doit être strictement croissant (anti-rejeu) | `REPLAYED_COMMAND` |
| 4 | `SET_TEMPERATURE` doit être entre **16 et 30 °C** | `INVALID_TEMPERATURE` |
| 5 | `START` seulement si `STOPPED`, `STOP` seulement si `RUNNING` | `INVALID_TRANSITION` |
| 6 | L'évaluation ML doit être cohérente (voir ci-dessous) | `INVALID_ML_ASSESSMENT` |
| 7 | Le ML ne doit pas classer la commande `SUSPICIOUS` | `ML_THREAT_DETECTED` |

Si tout passe : `(ALLOW, VALID_COMMAND)`.

**Validation de la sortie ML** (format de `ml/detector.py`) : la
`confidence` doit être ≥ 0.5 (c'est la probabilité de la classe prédite), et
la classification doit concorder avec le `threat_score` (`SUSPICIOUS` ⇒
score ≥ 0.5, `NORMAL` ⇒ score ≤ 0.5). Le ML n'est consulté **qu'après** les
règles 1 à 5.

### 3. Propriétés prouvées par GNATprove

La postcondition de `Validate_Command` garantit, pour toutes les entrées
possibles :

1. **Le ML ne peut jamais annuler une règle déterministe** : si une des
   règles 1 à 5 échoue, la décision est `REJECT` avec une raison
   déterministe, quel que soit le résultat du ML.
2. `ALLOW` est renvoyé **si et seulement si** toutes les règles passent et
   que l'évaluation ML valide est `NORMAL`.
3. La raison est `VALID_COMMAND` **si et seulement si** la décision est
   `ALLOW`.

Une température hors plage n'est donc jamais acceptée, ni une commande non
autorisée, rejouée ou faisant une transition interdite.

Résultat : `Success: all checks proved (7 checks)`.

## Compiler et prouver

Depuis `spark/` (avec Alire installé) :

```bash
alr build
alr exec -- gnatprove -P spark_security.gpr --level=2
```

## Ce qui est attendu de Python (pour l'intégration du 18 nov.)

Champs dont SPARK a besoin pour chaque commande :

| Champ SPARK | Type | Provient de |
|-------------|------|-------------|
| `Command` | `STATUS`, `SET_TEMPERATURE`, `START`, `STOP` | simulateur |
| `Authorized` | booléen | simulateur (source) |
| `Message_Valid` | booléen | simulateur |
| `Sequence_Number` / `Previous_Sequence` | entiers ≥ 0 | simulateur |
| `Requested_Temperature` | entier | simulateur |
| `Current_State` | `STOPPED`, `RUNNING` | simulateur |
| `Classification` | `NORMAL`, `SUSPICIOUS` | `ml/detector.py` |
| `Threat_Score`, `Confidence` | 0.0 à 1.0 | `ml/detector.py` |

Sortie : `decision` (`ALLOW` / `REJECT`) et `reason`.

## Points à discuter en équipe

1. **Plage de température** : SPARK accepte **16–30 °C**, le simulateur
   Python **10–35 °C**. Il faut choisir une seule plage.
2. **`ALLOW` au lieu de `ACCEPT`** : `accept` est un mot réservé en Ada.
   Python devra traduire `ALLOW` → `ACCEPT`.
3. **Températures décimales** : SPARK reçoit un entier, Python envoie des
   décimales (ex. 22.5). Arrondir côté Python ou changer le type côté SPARK ?
4. **Format d'échange Python ↔ SPARK** : je propose du JSON sur entrée/sortie
   standard (le plus simple à tester).
5. **ML invalide** : aujourd'hui, une sortie ML incohérente fait rejeter la
   commande (prudence). Le plan demande aussi une configuration « SPARK
   seul » ; je prévois que le ML devienne facultatif (voir ci-dessous).

## Prochaines étapes (livrable 10.5, dû le 11 nov.)

- [ ] SPARK conserve lui-même le dernier numéro de séquence et l'état du
      système (au lieu de les recevoir de Python), avec invariants prouvés.
- [ ] ML facultatif : s'il est indisponible, seules les règles déterministes
      s'appliquent (sert aussi la configuration « SPARK seul »).
- [ ] Fonction d'entrée qui rejette proprement les valeurs brutes hors plage
      (score ML hors de [0, 1], commande inconnue…).
- [ ] État sûr après plusieurs rejets récents (utile contre l'inondation).
- [ ] Rapport de vérification : résultats GNATprove, propriétés prouvées,
      hypothèses et limites.
