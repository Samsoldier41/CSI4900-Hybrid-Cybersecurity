# Préparation aux questions – partie Ada/SPARK

Questions probables du professeur, avec une réponse courte et l'endroit du
code à montrer. Entraîne-toi à répondre **sans lire**.

## Les bases

**1. Pourquoi SPARK et pas simplement des tests en Python ?**
Un test vérifie quelques entrées ; une preuve vérifie *toutes* les entrées
possibles. Pour la couche qui prend la décision finale, on veut une garantie,
pas un échantillon. On a quand même 31 tests en plus, pour la partie qui
n'est pas prouvée (le décodage JSON).

**2. Qu'est-ce que GNATprove prouve exactement ?**
Que le code respecte ses contrats (préconditions, postconditions,
invariant), qu'il n'y a aucune erreur à l'exécution (débordement, valeur
hors plage) et que chaque fonction se termine. Résultat : 16/16, sans
hypothèse ni justification manuelle.
*Montrer :* `spark/proof/gnatprove.out`.

**3. Qu'est-ce qu'une postcondition ?**
Une propriété qui doit être vraie à la sortie d'une fonction, pour toutes
les entrées. Exemple : « si une règle échoue, la décision est REJECT ».
*Montrer :* `security.ads`, le `Post` de `Validate_Command`.

**4. Pourquoi `ALLOW` et pas `ACCEPT` ?**
`accept` est un mot réservé en Ada (pour les tâches). L'adaptateur Python
traduit `ALLOW` en `ACCEPT`.

## La conception

**5. Comment garantis-tu que le ML ne peut pas annuler une règle ?**
Le ML n'est consulté qu'*après* les règles 1 à 5. Et c'est prouvé : la
postcondition dit que si `Deterministic_Rules_Pass` est faux, la décision est
`REJECT`, quel que soit le ML. Le ML peut ajouter un rejet, jamais en
retirer un.

**6. Que se passe-t-il si le ML tombe en panne ?**
Deux cas. S'il n'envoie rien : les règles décident seules (c'est aussi le
mode « SPARK seul »). S'il envoie quelque chose d'invalide (score 7.0,
classe qui contredit le score) : on rejette, parce que ça peut être une
manipulation.

**7. Pourquoi rejeter un ML invalide au lieu de l'ignorer ?**
Une sortie incohérente n'arrive pas avec un modèle qui fonctionne
normalement : c'est soit un bug, soit une attaque sur le ML. Dans le doute,
on choisit la sécurité (fail-safe).

**8. Pourquoi deux modes, avec et sans état ?**
Sans état : chaque ligne du jeu de données est évaluée seule, avec son
numéro précédent et son état. Avec état (en direct) : SPARK garde lui-même
le dernier numéro et l'état, pour ne pas faire confiance à Python sur les
deux valeurs dont dépendent l'anti-rejeu et les transitions.

**9. C'est quoi l'état sûr ?**
Après 5 rejets récents, le système s'arrête et n'accepte plus que
`STATUS`. Chaque commande acceptée enlève un rejet du compteur ; quand il
revient à 0, on sort de l'état sûr. C'est prouvé : en état sûr, le système
est toujours arrêté (invariant `Consistent`).
*Montrer :* `security-controller.ads`.

**10. Un attaquant ne peut-il pas déclencher l'état sûr exprès ?**
Oui, avec 5 commandes invalides. C'est un choix assumé : on préfère un
système arrêté et prévisible à un système qui tourne sous attaque. On a
échangé de la disponibilité contre de la sécurité. C'est dans les limites
du rapport.

**11. Pourquoi les températures en dixièmes de degré ?**
Pour éviter les nombres à virgule flottante dans les preuves (arrondis,
cas particuliers). 22,5 °C devient 225, un entier exact.

**12. Pourquoi ton propre parseur JSON ?**
Le protocole n'a besoin que d'objets plats. Un parseur strict refuse tout
ce qui est ambigu (clés en double, imbrication, données en trop) au lieu de
deviner. Et toute erreur de décodage devient un message invalide, que SPARK
rejette toujours.

## Les limites (question piège classique)

**13. Qu'est-ce qui n'est PAS prouvé ?**
- Le modèle ML lui-même (prévu par le plan).
- Le décodage JSON et la boucle d'entrée/sortie : testés, pas prouvés.
- Le drapeau `Authorized` : calculé par le simulateur, SPARK lui fait
  confiance.

**14. Une preuve réussie veut-elle dire que le système est sûr ?**
Non : elle veut dire que le code respecte la spécification. Si la
spécification est fausse, la preuve passe quand même. On l'a vu
nous-mêmes : en changeant la limite de température, la preuve passait encore,
parce que la constante servait au code *et* à la spécification. On a donc
réécrit l'exigence avec les valeurs en dur, et on a vérifié avec 5 bugs
injectés que les contrats les détectent tous.
*Montrer :* `spark/demo/mutation_check.py`, `proof/mutation_check.txt`.

**15. Pourquoi SPARK seul laisse-t-il passer l'inondation ?**
SPARK n'a pas d'horloge : chaque commande d'une inondation est valide prise
seule. L'inondation ne se voit que dans le rythme des commandes, et c'est le
ML qui la détecte. C'est exactement pourquoi on combine les deux.

## Les résultats

**16. Qu'apporte SPARK dans le système hybride ?**
69 attaques sur 234 que le ML a classées « normales » ont été bloquées par
SPARK (transitions, messages malformés, rejeux, températures). En ML seul,
elles passent. *(Chiffres à confirmer avec la dernière exécution
d'`evaluate_configs.py`.)*

**17. Est-ce que SPARK ralentit le système ?**
Non : 0,03 ms par décision, contre 10,6 ms pour le ML. Moins de 0,3 % du
temps total.

**18. Pourquoi y a-t-il 39 commandes valides rejetées en hybride ?**
Ce sont des faux positifs du ML. SPARK ne peut pas les corriger, puisque le
ML a le droit d'ajouter des rejets. C'est le coût de l'architecture
hybride, à mettre en balance avec les 69 attaques bloquées.

## Ce qu'il faut savoir montrer dans le code

| Fichier | Ce que tu dois pouvoir expliquer |
|---------|----------------------------------|
| `spark/src/security.ads` | Les 5 règles, `ML_Allows`, la postcondition de `Validate_Command` |
| `spark/src/security.adb` | L'ordre des vérifications |
| `spark/src/security-controller.ads` | `Consistent`, `Effective`, la postcondition de `Process` |
| `spark/src/security-controller.adb` | Le compteur de rejets et l'entrée en état sûr |
| `spark/VERIFICATION.md` | Le tableau propriétés ↔ contrats |
