# Guide pour tout comprendre – partie Ada/SPARK

Lis ce guide dans l'ordre. Chaque partie s'appuie sur la précédente. À la
fin, un quiz te permet de vérifier que tu sais tout expliquer sans notes.

Temps de lecture : environ 1 h. Garde les fichiers du code ouverts à côté.

---

## Partie 1 – Le problème qu'on résout

Le système est un **thermostat simulé** (en Python). Il reçoit 4 commandes :

| Commande | Effet |
|---|---|
| `START` | démarre le chauffage |
| `STOP` | l'arrête |
| `SET_TEMPERATURE` | change la température voulue |
| `STATUS` | demande l'état |

Un attaquant peut :
- **rejouer** une ancienne commande valide (attaque par rejeu) ;
- envoyer une commande **sans autorisation** ;
- **inonder** le système de commandes ;
- envoyer des valeurs dangereuses (80 °C), des transitions illégales
  (`START` alors que ça tourne déjà) ou des messages mal formés.

On a deux défenses :

1. **Le ML (Sami)** : un Random Forest qui regarde le *comportement*
   (rythme des commandes, historique) et dit « normal » ou « suspect »
   avec un score. Il est bon pour repérer ce qui *a l'air* anormal,
   mais il peut se tromper, tomber en panne ou être manipulé.
2. **SPARK (toi)** : des règles exactes, **prouvées mathématiquement**.
   C'est lui qui a le dernier mot.

**L'idée clé du projet :** le ML *conseille*, SPARK *décide*. Le ML peut
ajouter un rejet, mais il ne peut jamais faire accepter une commande que
les règles refusent.

### Le chemin d'une commande

```
Simulateur ──► ML (Random Forest) ──► SPARK ──► ALLOW ? ──► le simulateur exécute
 (Python)       "normal" / "suspect"   règles     REJECT ? ──► rien ne se passe
                 score, confiance      + preuve               (et c'est journalisé)
```

En pratique : Python lance ton programme SPARK compilé
(`spark/bin/spark_security_main`) et lui parle en **JSON**, une ligne par
commande. Le programme répond une ligne JSON avec la décision.

---

## Partie 2 – Ada et SPARK en 5 minutes

**Ada** est un langage de programmation très strict, utilisé dans
l'aviation, le ferroviaire, le spatial. **SPARK** est un sous-ensemble
d'Ada qu'on peut **prouver** avec un outil : **GNATprove**.

### Tester vs prouver

- **Tester** : on essaie quelques entrées et on regarde si le résultat est
  bon. Si on n'a pas testé le bon cas, le bug passe.
- **Prouver** : GNATprove raisonne mathématiquement sur **toutes** les
  entrées possibles. S'il dit « prouvé », il n'existe aucune entrée qui
  casse la propriété.

### Les mots à connaître

| Mot | Sens | Exemple dans ton code |
|---|---|---|
| **Contrat** | Une promesse écrite dans le code, vérifiée par GNATprove | – |
| **Précondition** (`Pre`) | Ce qui doit être vrai *avant* d'appeler | `Pre => Consistent (C)` |
| **Postcondition** (`Post`) | Ce qui sera vrai *après*, pour toute entrée | « si une règle échoue, REJECT » |
| **Invariant** | Propriété toujours vraie sur un état | « état sûr ⇒ système arrêté » |
| **`'Old`** | La valeur *avant* l'appel | `C'Old.Last_Sequence` |
| **`'Result`** | La valeur renvoyée | `Validate_Command'Result.Decision` |
| **Erreur à l'exécution** | Débordement, valeur hors plage… | GNATprove prouve qu'il n'y en a pas |
| **Fonction expression** | Fonction écrite en une expression, utilisable dans les contrats | `Is_Fresh` |

### Les fichiers `.ads` et `.adb`

- `.ads` = la **spécification** : les types, les signatures, les contrats.
  C'est le « quoi ».
- `.adb` = le **corps** : le code qui fait le travail. C'est le « comment ».

GNATprove vérifie que le `.adb` respecte ce que promet le `.ads`.

---

## Partie 3 – `security.ads` : les règles

Ouvre `spark/src/security.ads`.

### Les types : rendre l'impossible impossible

```ada
type Command_Type is (STATUS, SET_TEMPERATURE, START, STOP);
type System_State is (STOPPED, RUNNING);
type Probability is delta 0.0001 range 0.0 .. 1.0;
```

Une commande est forcément une des 4 valeurs : une commande `REBOOT` ne
*peut pas exister* dans ce type. De même, un score de probabilité est
forcément entre 0 et 1. Les valeurs bizarres sont arrêtées **à l'entrée**,
avant d'arriver aux règles.

Les températures sont en **dixièmes de degré** (`Min_Temperature = 160`,
`Max_Temperature = 300`, donc 16,0 à 30,0 °C) : des entiers exacts, plus
simples à prouver que des nombres à virgule.

### `ML_Status` : les 3 cas du ML

```ada
type ML_Status is (ML_AVAILABLE, ML_UNAVAILABLE, ML_MALFORMED);
```

- `ML_AVAILABLE` : le ML a répondu correctement.
- `ML_UNAVAILABLE` : le ML n'a rien envoyé (panne, ou mode « SPARK seul »).
- `ML_MALFORMED` : le ML a envoyé n'importe quoi (score 7.0, classe inconnue).

### Les règles, une par fonction

```ada
function Is_Authorized (Data : Command_Data) return Boolean is
  (Data.Authorized and then Data.Source /= UNKNOWN);          -- règle 2

function Is_Fresh (Data : Command_Data) return Boolean is
  (Data.Sequence_Number > Data.Previous_Sequence);            -- règle 3 : anti-rejeu

function Valid_Temperature (Data : Command_Data) return Boolean is
  (Data.Command /= SET_TEMPERATURE
   or else (Data.Has_Temperature
            and then Data.Requested_Temperature
                       in Min_Temperature .. Max_Temperature)); -- règle 4

function Valid_Transition (Data : Command_Data) return Boolean is
  (case Data.Command is
      when START  => Data.Current_State = STOPPED,
      when STOP   => Data.Current_State = RUNNING,
      when others => True);                                    -- règle 5
```

**Comment l'anti-rejeu marche :** chaque commande porte un numéro de
séquence qui augmente toujours (1, 2, 3…). Une commande rejouée porte un
*ancien* numéro, donc `Sequence_Number > Previous_Sequence` est faux.

Les règles 1 à 5 sont regroupées :

```ada
function Deterministic_Rules_Pass (Data : Command_Data) return Boolean is
  (Data.Message_Valid and then Is_Authorized (Data) and then Is_Fresh (Data)
   and then Valid_Temperature (Data) and then Valid_Transition (Data));
```

### Le ML : valide, et à quelles conditions il laisse passer

```ada
function ML_Assessment_Valid (ML : ML_Assessment) return Boolean is
  (ML.Status = ML_AVAILABLE
   and then ML.Confidence >= 0.5
   and then (case ML.Classification is
               when SUSPICIOUS => ML.Threat_Score >= 0.5,
               when NORMAL     => ML.Threat_Score <= 0.5));
```

Pourquoi `Confidence >= 0.5` ? Le ML de Sami donne comme confiance la
probabilité de la classe choisie. Avec 2 classes, la classe choisie a
toujours au moins 50 %. Une confiance de 0,2 est donc **impossible** pour
un ML qui marche : c'est un signe de bug ou de manipulation.

Pourquoi la classe doit concorder avec le score ? « Normal » avec un score
de menace de 0,9, c'est contradictoire. Même raisonnement.

```ada
function ML_Allows (ML : ML_Assessment) return Boolean is
  (ML.Status = ML_UNAVAILABLE
   or else (ML_Assessment_Valid (ML) and then ML.Classification = NORMAL));
```

Le ML « laisse passer » si : il est absent (alors les règles décident
seules), **ou** il est valide et dit « normal ».

### LA postcondition – le cœur du projet

```ada
function Validate_Command (Data : Command_Data) return Validation_Result
with Post =>
  (if not Deterministic_Rules_Pass (Data) then
     Validate_Command'Result.Decision = REJECT
     and then Validate_Command'Result.Reason in Deterministic_Reason)
  and then
    (Validate_Command'Result.Decision = ALLOW) =
      (Deterministic_Rules_Pass (Data) and then ML_Allows (Data.ML))
  and then ...
```

Lis-la à voix haute :

1. « **Si une règle échoue, la décision est REJECT**, avec une raison
   déterministe. » → Le ML ne peut **jamais** sauver une commande
   illégale. C'est la propriété 6 du plan.
2. « La décision est ALLOW **si et seulement si** les règles passent **et**
   le ML laisse passer. » → Il n'existe aucun chemin dans le code qui
   accepte autre chose.
3. La raison est `VALID_COMMAND` si et seulement si c'est `ALLOW`.
4. Une température acceptée est toujours entre 160 et 300, écrit **en dur**
   (on verra pourquoi en partie 7).

GNATprove prouve que c'est vrai **pour toutes les entrées possibles**.

---

## Partie 4 – `security.adb` : le code

Ouvre `spark/src/security.adb`. C'est simple : on vérifie les règles dans
l'ordre, et la première qui échoue donne la raison :

```
message invalide ?        → REJECT INVALID_MESSAGE
non autorisé ?            → REJECT UNAUTHORIZED_SOURCE
numéro pas frais ?        → REJECT REPLAYED_COMMAND
température hors plage ?  → REJECT INVALID_TEMPERATURE
transition interdite ?    → REJECT INVALID_TRANSITION
ML absent ?               → ALLOW (les règles suffisent)
ML invalide ?             → REJECT INVALID_ML_ASSESSMENT
ML dit suspect ?          → REJECT ML_THREAT_DETECTED
sinon                     → ALLOW VALID_COMMAND
```

**Point important :** le ML n'est regardé qu'**après** les 5 règles. C'est
pour ça qu'il ne peut qu'ajouter un rejet.

---

## Partie 5 – `security-controller` : la mémoire et l'état sûr

### Pourquoi un contrôleur ?

`Validate_Command` reçoit `Previous_Sequence` et `Current_State` **de
Python**. Mais si Python ment (bug ou attaque), l'anti-rejeu et les
transitions ne servent à rien. Le contrôleur **garde lui-même** ces deux
valeurs :

```ada
type Controller_State is record
   State             : System_State    := STOPPED;
   Last_Sequence     : Natural         := 0;
   Recent_Rejections : Rejection_Count := 0;
   Safe_Mode         : Boolean         := False;
end record;
```

Et avant d'appliquer les règles, il **remplace** ce que Python a envoyé :

```ada
function Effective (C : Controller_State; Data : Command_Data) return Command_Data is
  ((Data with delta
      Previous_Sequence => C.Last_Sequence,
      Current_State     => C.State));
```

### L'état sûr

- Chaque rejet ajoute 1 au compteur (maximum 5).
- Chaque commande acceptée enlève 1.
- À **5**, on entre en **état sûr** : le système est **arrêté** et seul
  `STATUS` est accepté.
- Quand le compteur retombe à 0, on sort de l'état sûr.

**Pourquoi ?** Le plan demande de « diriger le système vers un état sûr ».
Sous une attaque répétée, on préfère un système arrêté et prévisible.

### L'invariant

```ada
function Consistent (C : Controller_State) return Boolean is
  (if C.Safe_Mode then C.State = STOPPED);
```

« En état sûr, le système est toujours arrêté. » C'est en `Pre` **et** en
`Post` de `Process` : vrai avant, donc vrai après, donc toujours vrai.

### Ce que la postcondition de `Process` garantit

- Toute commande acceptée passe les règles **avec l'état du contrôleur**,
  pas celui de Python.
- En état sûr, seul `STATUS` peut être accepté.
- `Last_Sequence` **ne recule jamais**. Une commande acceptée a un numéro
  plus grand que le précédent, et ce numéro devient le nouveau dernier.
  Donc un même numéro ne peut être accepté **qu'une seule fois**.
- L'état ne change que par une commande acceptée (`START` → `RUNNING`,
  `STOP` → `STOPPED`) ou en entrant en état sûr (→ `STOPPED`).

### Deux modes

| Mode | Qui garde le numéro et l'état ? | Utilisé pour |
|---|---|---|
| Sans état (défaut) | Python les envoie | Évaluer le jeu de données ligne par ligne |
| `--stateful` | Le contrôleur SPARK | La simulation en direct (démo de Ryan) |

---

## Partie 6 – La frontière : JSON, `command_codec`, `json_lite`

Ces fichiers ne sont **pas** en SPARK (`SPARK_Mode => Off`) : ils ne sont
pas prouvés. Ils ne font que **traduire** :

- `json_lite` lit une ligne JSON, de façon **stricte** : clé en double,
  imbrication, texte en trop → refus.
- `command_codec` transforme le JSON en `Command_Data`.

**La règle de sécurité de la frontière :** si quoi que ce soit ne se
décode pas, on met `Message_Valid = False`. Et la règle 1 rejette **toujours**
un message invalide. Donc même un JSON cassé passe par SPARK et est
rejeté (propriété 8 du plan : SPARK décide toujours).

On compense l'absence de preuve par **31 tests** (`tests/test_spark_process.py`).

---

## Partie 7 – Les preuves et le contrôle par mutation

### Lire le résultat de GNATprove

```
Success: all checks proved (16 checks).
```

| Catégorie | Nombre | Ce que c'est |
|---|---|---|
| Initialisation | 1 | Aucune variable lue avant d'avoir une valeur |
| Erreurs à l'exécution | 2 | Le compteur ne sort jamais de 0..5 |
| Contrats fonctionnels | 2 | Les 2 postconditions (`Validate_Command`, `Process`) |
| Terminaison | 11 | Chaque fonction se termine |

« 0 justified, 0 unproved » = on n'a **rien** admis sans preuve.

### Le contrôle par mutation : la partie la plus intéressante

**Problème :** une preuve dit « le code respecte la spécification ». Mais si
la spécification est trop faible, la preuve passe quand même ! Comment
vérifier que les contrats sont bons ?

**Solution :** on **casse exprès** le code (on retire une règle) et on
regarde si GNATprove s'en rend compte. Le script
`spark/demo/mutation_check.py` injecte 5 bugs :

| Bug injecté | Détecté ? |
|---|---|
| Anti-rejeu supprimé | ✅ |
| Limite de température passée à 31 °C | ✅ |
| Un ML très confiant contourne les règles | ✅ |
| Le numéro accepté n'est pas enregistré | ✅ |
| L'état sûr n'arrête pas le système | ✅ |

**L'histoire à raconter :** la première fois, le bug n°2 **n'était pas
détecté**. Pourquoi ? La constante `Max_Temperature` servait à la fois au
code *et* à la spécification. En la changeant, on changeait les deux, et
ils restaient d'accord. On a corrigé en réécrivant l'exigence **avec les
valeurs en dur** (`in 160 .. 300`).

**La leçon :** GNATprove vérifie le code contre la spécification, **pas** la
spécification contre les exigences. C'est la limite de toute méthode
formelle, et le montrer prouve que tu as compris.

---

## Partie 8 – Les résultats et comment les interpréter

Chiffres de l'exécution du 29 novembre (`docs/RAPPORT_TESTS.md`).

| Configuration | Attaques acceptées | Faux positifs | Pourquoi |
|---|---:|---:|---|
| ML seul | 66 | 5,4 % | Le ML rate ce qui *a l'air* normal (rejeu, 80 °C…) |
| SPARK seul | 138 | 0 % | SPARK n'a pas d'horloge : il ne voit pas l'inondation |
| **Hybride** | **0** | 10,1 % | Chacun couvre les trous de l'autre |

**Les deux phrases à retenir :**
1. « Le ML voit le **comportement** (l'inondation), SPARK garantit les
   **règles** (rejeu, température, transitions). Ensemble, aucune attaque
   ne passe. »
2. « Le prix : quelques faux positifs du ML, et presque aucun coût en
   temps pour SPARK (0,03 ms contre 10,7 ms pour le ML). »

**Exemple frappant :** le ML ne détecte que **11 %** des rejeux, alors que
SPARK en bloque **100 %**. Un rejeu ressemble exactement à une commande
normale, sauf le numéro de séquence, et c'est précisément ce que SPARK
vérifie.

---

## Partie 9 – Les limites (à dire toi-même, avant qu'on te les demande)

1. **Le ML n'est pas prouvé**, seulement la façon dont on l'utilise (prévu
   par le plan).
2. **Le décodage JSON n'est pas prouvé**, mais conçu pour rejeter en cas de
   doute, et testé.
3. **SPARK fait confiance au drapeau `Authorized`** calculé par le simulateur.
4. **SPARK seul ne voit pas l'inondation** : pas d'horloge.
5. **Un attaquant peut déclencher l'état sûr exprès** avec 5 commandes
   invalides. Choix assumé : sécurité plutôt que disponibilité.
6. **Avec un opérateur qui n'envoie jamais `STATUS`**, les faux positifs du
   ML maintiennent l'état sûr : seulement 22 % des commandes normales
   passent. C'est le revers du point 5.

---

## Quiz – vérifie que tu sais tout expliquer

Réponds à voix haute **sans regarder**, puis ouvre la réponse.

<details><summary>1. En une phrase, quel est le rôle de SPARK dans le projet ?</summary>
Prendre la décision finale ALLOW/REJECT avec des règles prouvées ; le ML ne fait que conseiller.
</details>

<details><summary>2. Quelle différence entre tester et prouver ?</summary>
Tester vérifie quelques entrées ; prouver vérifie toutes les entrées possibles.
</details>

<details><summary>3. Comment est-on sûr que le ML ne peut pas faire accepter une commande illégale ?</summary>
La postcondition de Validate_Command dit : si Deterministic_Rules_Pass est faux, la décision est REJECT. GNATprove le prouve pour toutes les entrées. Et dans le code, le ML n'est consulté qu'après les règles.
</details>

<details><summary>4. Comment marche l'anti-rejeu ?</summary>
Chaque commande a un numéro de séquence croissant. Une commande n'est acceptée que si son numéro est strictement plus grand que le dernier accepté. Un rejeu porte un ancien numéro, il est donc rejeté.
</details>

<details><summary>5. Que se passe-t-il si le ML tombe en panne ? Et s'il envoie un score de 7.0 ?</summary>
Panne (rien envoyé) : les règles décident seules. Score de 7.0 : rejet INVALID_ML_ASSESSMENT, car ça peut être une manipulation.
</details>

<details><summary>6. Pourquoi une confiance de 0,2 est-elle suspecte ?</summary>
Avec 2 classes, la classe choisie a toujours au moins 50 % de probabilité. Une confiance sous 0,5 est impossible pour un ML qui fonctionne.
</details>

<details><summary>7. Pourquoi le contrôleur garde-t-il lui-même le numéro de séquence et l'état ?</summary>
Pour ne pas faire confiance à Python sur les deux valeurs dont dépendent l'anti-rejeu et les transitions.
</details>

<details><summary>8. Qu'est-ce que l'état sûr et comment en sort-on ?</summary>
Après 5 rejets récents, le système s'arrête et n'accepte que STATUS. Chaque commande acceptée enlève 1 au compteur ; à 0, on en sort.
</details>

<details><summary>9. Quel est l'invariant du contrôleur ?</summary>
Consistent : en état sûr, le système est toujours arrêté.
</details>

<details><summary>10. Qu'est-ce qui n'est pas prouvé ?</summary>
Le modèle ML, le décodage JSON et la boucle d'entrée/sortie, et le drapeau Authorized (calculé par le simulateur).
</details>

<details><summary>11. Une preuve réussie veut-elle dire que le système est sûr ?</summary>
Non : elle veut dire que le code respecte la spécification. Si la spécification est fausse, la preuve passe quand même. On l'a vu avec la limite de température, et on l'a corrigé en écrivant l'exigence avec des valeurs en dur. Le contrôle par mutation vérifie que les contrats détectent les bugs.
</details>

<details><summary>12. Pourquoi SPARK seul laisse-t-il passer l'inondation ?</summary>
Chaque commande d'une inondation est valide prise seule ; l'inondation ne se voit que dans le rythme, et SPARK n'a pas d'horloge. C'est le ML qui la détecte.
</details>

<details><summary>13. Pourquoi ALLOW et pas ACCEPT ?</summary>
accept est un mot réservé en Ada ; Python traduit ALLOW en ACCEPT.
</details>

<details><summary>14. Pourquoi les températures en dixièmes de degré ?</summary>
Pour avoir des entiers exacts dans les preuves au lieu de nombres à virgule flottante.
</details>

<details><summary>15. Qu'apporte l'hybride par rapport au ML seul ?</summary>
Il bloque les 66 attaques que le ML jugeait normales (rejeu, température, transitions, messages malformés) : aucune attaque ne passe en hybride.
</details>
