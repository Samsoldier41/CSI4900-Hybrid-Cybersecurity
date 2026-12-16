# Script de la démo pour le TA – tout le groupe (environ 12 minutes)

**Qui partage l'écran :** Ibrahim. Il appuie sur Entrée et ouvre les onglets
pendant que chacun parle de sa partie.

| Membre | Partie | Parle aux étapes |
|---|---|---|
| **Ibrahim** | Couche de sécurité Ada/SPARK, preuves | Introduction, 1, 2, 3, fin de 5 |
| **Sami** | Simulateur, jeu de données, modèles ML | 4 (début), 5 (ML), conclusion |
| **Ryan** | Attaques, intégration, évaluation | 4 (suite), 5 (comparaison) |

**Avant l'appel (Ibrahim) :** fermer les onglets CSI4106, ouvrir le terminal
(⌘ J), activer « Ne pas déranger », partager **tout l'écran**. Onglets prêts
dans VS Code : `ml/detector.py`, `attacks/attack_generator.py`,
`integration/ml_spark_pipeline.py`, `spark/src/security.ads`,
`results/config_comparison.png`.

> Les chiffres peuvent varier légèrement d'une exécution à l'autre : chacun
> lit ceux qui s'affichent à l'écran.

---

## 0. Introduction – Ibrahim (1 min)

**Faire :** taper `bash demo_superviseur.sh`, sans encore appuyer sur Entrée.

**Ibrahim :**
> « Bonjour. On va vous montrer que tout le projet fonctionne. Notre système
> protège un thermostat intelligent simulé contre des cyberattaques. Il
> combine deux approches : un modèle d'apprentissage automatique qui détecte
> les comportements anormaux, et une couche de sécurité en Ada/SPARK dont le
> comportement est prouvé mathématiquement. Le ML donne seulement un avis ;
> c'est SPARK qui prend la décision finale. »
>
> « Sami a fait le simulateur et le ML, Ryan les attaques et l'intégration,
> et moi la couche SPARK. Chacun va présenter sa partie. La démo se fait en
> 5 étapes. »

**Faire :** Entrée.

---

## 1/5 Preuve formelle – Ibrahim (1 min)

**À l'écran :** `Success` et le résultat de GNATprove.

**Ibrahim :**
> « D'abord, GNATprove vérifie mathématiquement ma couche SPARK. Les 16
> vérifications sont prouvées, sans exception. Ça veut dire que les règles
> sont respectées pour **toutes** les entrées possibles, pas seulement celles
> qu'on a testées. Par exemple, il est prouvé que si une règle de sécurité
> échoue, la décision est toujours REJECT, peu importe ce que dit le ML. Le ML
> peut ajouter un rejet, mais jamais en retirer un. »

**Si le TA veut voir le code :** onglet `security.ads`, ligne 128.

**Faire :** Entrée.

---

## 2/5 Tests automatisés – Ibrahim (30 s)

**À l'écran :** `75 passed`.

**Ibrahim :**
> « Ensuite, les 75 tests automatiques du groupe : le simulateur, la
> génération des attaques, le ML, le programme SPARK et l'intégration de bout
> en bout. Tout passe. »

**Faire :** Entrée.

---

## 3/5 SPARK seul – Ibrahim (1 min 30)

**À l'écran :** une ligne par commande, avec sa décision et sa raison.

**Ibrahim, en montrant les lignes :**
> « Ici, SPARK fonctionne seul, avec 5 règles : source autorisée, message
> valide, numéro de séquence nouveau, température entre 16 et 30 °C, et
> transition d'état permise. Les commandes normales sont acceptées. Le rejeu
> est rejeté même quand le ML dit que c'est normal. La source non autorisée,
> les 80 °C, le START alors que le système tourne déjà et le score ML
> manipulé sont rejetés, chacun avec sa raison. »
>
> « Après 5 rejets, le système passe en **état sûr** : il s'arrête et
> n'accepte plus que STATUS. C'est pour ça que le STOP de la dernière ligne
> est refusé. »

**Faire :** Entrée.

---

## 4/5 Système complet en direct – Sami puis Ryan (2 min 30)

**À l'écran :** les 5 scénarios de la démo, puis `10/10 checks passed`.

**Sami (pendant que le scénario 1 s'affiche) :**
> « Le simulateur que j'ai fait représente le thermostat : il a un état
> (arrêté ou en marche), une température actuelle et une température cible.
> Il génère des commandes : START, STOP, STATUS et SET_TEMPERATURE. Chaque
> commande passe d'abord par le Random Forest, qui donne une classe
> « normal » ou « suspect », un score de menace et une confiance. On voit ici
> que les commandes normales sont acceptées et que le simulateur les
> exécute. »

**Ibrahim ouvre l'onglet `ml/detector.py` si le TA veut voir la sortie du ML.**

**Ryan (scénarios 2 à 5) :**
> « Ensuite, j'envoie mes attaques en direct. Le rejeu renvoie un ancien
> numéro de séquence : SPARK le rejette. La source non autorisée est
> rejetée et le simulateur ne change pas. Pour l'inondation, j'envoie 6
> commandes très rapides : chacune est valide seule, mais le Random Forest
> voit le rythme anormal et SPARK les bloque. »
>
> « Le point important de l'intégration : le simulateur suit toujours la
> décision finale. Une commande rejetée n'est jamais exécutée. Et quand
> SPARK passe en état sûr, le simulateur s'arrête. Les 10 vérifications
> passent. »

**Ibrahim ouvre l'onglet `integration/ml_spark_pipeline.py` si le TA veut
voir le lien entre le ML et SPARK.**

**Faire :** Entrée, puis attendre environ 30 secondes.

---

## 5/5 Comparaison des 3 configurations – Ryan, Sami, Ibrahim (3 min)

**À l'écran :** le tableau OVERALL, puis le tableau FAILURE HANDLING.

**Ryan :**
> « Pour l'évaluation, j'ai généré un flux de 700 commandes, dont 234
> attaques de 6 types : rejeu, source non autorisée, inondation, température
> hors plage, transition interdite et message malformé. On a fait passer le
> même flux dans trois configurations : ML seul, SPARK seul et hybride. »
>
> « Résultat : le ML seul laisse passer **66 attaques**, SPARK seul en laisse
> passer **138**, et l'hybride n'en laisse passer **aucune**. »

**Sami :**
> « Côté ML, le Random Forest a une exactitude d'environ 0,93, et la
> régression logistique d'environ 0,89 ; on a gardé le Random Forest. Il
> détecte très bien l'inondation et les sources non autorisées, grâce à des
> variables comme le temps depuis la commande précédente. Par contre, il ne
> voit presque pas le rejeu, et pas du tout les transitions interdites :
> ces attaques ressemblent à des commandes normales. »

**Ibrahim :**
> « C'est là que SPARK complète le ML : il bloque à 100 % le rejeu, les
> températures hors plage et les transitions interdites. À l'inverse, SPARK
> seul laisse passer l'inondation, parce qu'il n'a pas d'horloge. Le prix de
> l'hybride, ce sont les faux positifs du ML, environ 10 %, que SPARK ne peut
> pas annuler. Et SPARK est très rapide : 0,03 ms par décision, contre
> 10 ms pour le ML. »
>
> « Le dernier tableau montre les pannes du ML : s'il est indisponible, les
> règles décident seules ; s'il envoie un score invalide, comme 7.0, on
> rejette. »

**Si possible, Ibrahim ouvre `results/config_comparison.png` pour le graphique.**

---

## Conclusion – Sami (30 s)

**Sami :**
> « En résumé : le ML détecte ce que les règles ne voient pas, comme
> l'inondation. SPARK bloque ce que le ML rate, comme le rejeu et les
> transitions interdites, et son comportement est prouvé. Ensemble, aucune
> attaque ne passe. Avez-vous des questions ? »

---

## Qui répond à quelle question

| Question | Qui | Réponse courte |
|---|---|---|
| Comment fonctionne le simulateur ? | Sami | Il garde l'état, la température actuelle et la cible, et n'exécute que les commandes acceptées. |
| Pourquoi le Random Forest ? | Sami | Meilleure exactitude que la régression logistique (0,93 contre 0,89), et il donne l'importance des variables. |
| Quelles variables utilise le ML ? | Sami | Type de commande, temps depuis la précédente, séquence, température demandée, source, autorisation, état, validité du message. |
| Comment sont générées les attaques ? | Ryan | À partir du trafic normal, en modifiant la séquence, la source, le rythme, la température, la transition ou le format. |
| Comment le ML et SPARK communiquent ? | Ryan | Python envoie une ligne JSON au programme SPARK, qui répond par une ligne JSON avec la décision et la raison. |
| Qu'est-ce qui n'est pas prouvé ? | Ibrahim | Le modèle ML et le décodage JSON. Le JSON est couvert par 31 tests, et toute erreur devient un rejet. |
| Pourquoi SPARK et pas des tests ? | Ibrahim | Un test vérifie quelques cas ; la preuve couvre toutes les entrées. |
| Comment savoir que la spécification est bonne ? | Ibrahim | On a injecté 5 bugs, et GNATprove les a tous détectés (`spark/proof/mutation_check.txt`). |
| Un attaquant peut-il déclencher l'état sûr ? | Ibrahim | Oui, avec 5 commandes invalides. C'est un choix assumé : un système arrêté plutôt qu'un système qui tourne sous attaque. |
| Que se passe-t-il si le ML tombe en panne ? | Ibrahim | Indisponible : les règles décident seules. Sortie invalide : rejet. |

## Si quelque chose plante (Ibrahim)

- **L'étape 5 semble bloquée** : c'est normal, elle prend environ 30 secondes.
- **Une erreur imprévue** : dire « je vous montre le résultat de la dernière
  exécution » et ouvrir `docs/RAPPORT_TESTS.md` (⌘ Maj V).
