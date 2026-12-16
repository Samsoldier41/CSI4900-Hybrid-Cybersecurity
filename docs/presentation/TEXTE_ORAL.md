# Texte oral — présentation finale CSI 4900 (13 min)

Ce fichier est le texte à dire, diapo par diapo. Les textes entre `>` sont recopiés tels quels dans
les notes de l'orateur de `CSI4900_presentation_finale.pptx` à chaque génération de la présentation.

- **Rythme visé :** environ 2,3 mots par seconde, soit un débit calme. Chaque texte est calibré sur sa
  durée ; le total est donné en bas.
- **Montrer :** ce qu'il faut pointer à l'écran pendant qu'on parle.
- **Ne pas lire mot à mot :** retenez les idées et les chiffres en gras, et dites-les avec vos mots.

---

## Diapo 1 — Titre

**Qui :** Ibrahim · **Durée :** 20 s · **Montrer :** les trois noms

> Bonjour. Notre projet protège un thermostat embarqué simulé avec une architecture hybride : une IA qui
> détecte les comportements anormaux, et une couche Ada/SPARK prouvée qui prend toujours la décision finale. Sami a fait la simulation et l'IA, Ryan les
> attaques et l'intégration, et moi la couche SPARK.

## Diapo 2 — Problème et objectif

**Qui :** Ibrahim · **Durée :** 30 s · **Montrer :** les bullets à gauche, puis les cinq chiffres

> Le problème : une IA repère bien les comportements inhabituels, mais elle se trompe parfois, et on ne
> peut pas prouver ce qu'elle fera. Notre principe : **l'IA conseille, SPARK décide**. À droite, ce que nous avons
> mesuré : 7 processus, 1 300 commandes, 16 preuves, 83 tests et **zéro attaque acceptée sur 234**.
> Chaque chiffre est expliqué dans la suite. Ryan présente l'architecture.

## Diapo 3 — Architecture distribuée : 7 machines simulées

**Qui :** Ryan · **Durée :** 1 min · **Montrer :** les clients à gauche, M2 au centre, les flèches 1, 2, 3

> Suite à vos commentaires, chaque équipement est maintenant **un programme séparé**, qui tourne dans son
> propre processus et communique par TCP avec des messages JSON, comme un vrai réseau client-serveur.
> À gauche, les clients : le capteur M1 qui envoie une mesure chaque seconde, l'utilisateur M4 et
> l'attaquant M5. Au centre, le contrôleur M2, qui reçoit tout. Le cadre pointillé, c'est la partie
> protégée. Pour chaque commande, le contrôleur suit toujours le même chemin : **un**, il demande l'avis
> de l'IA, M6 ; **deux**, il demande la décision à SPARK, M7 ; **trois**, il commande l'actionneur
> seulement si SPARK a accepté. L'attaquant est un client comme les autres : il ne peut parler qu'au
> contrôleur, jamais directement à l'IA ni à SPARK. Sami explique comment chaque machine fonctionne.

## Diapo 4 — Modélisation des équipements et protocole

**Qui :** Sami · **Durée :** 45 s · **Montrer :** le tableau, puis l'équation à droite

> Ce tableau donne, pour chaque machine, son fichier Python, ce qu'elle fait et les messages qu'elle
> échange. La pièce elle-même est simulée par un modèle thermique : elle perd de la chaleur vers
> l'extérieur, à 12 degrés, et le chauffage lui en ajoute. Le contrôleur fait une régulation simple
> avec une marge d'un demi-degré : sous la consigne il chauffe, à la consigne il coupe. Et si le système
> est arrêté ou en état sûr, l'actionneur est toujours coupé. Le temps est accéléré : une seconde
> réelle correspond à une minute, pour voir la température bouger pendant la démonstration.

## Diapo 5 — Fonctionnement normal : diagramme de séquence

**Qui :** Sami · **Durée :** 30 s · **Montrer :** suivre les flèches de haut en bas

> Ce diagramme n'est pas dessiné à la main : il est **tracé à partir des messages réellement échangés**,
> enregistrés dans un fichier de trace. Il fait 17,6 degrés. L'utilisateur envoie START. Le contrôleur
> demande l'avis de l'IA, qui répond normal ; puis la décision de SPARK, qui accepte. Le contrôleur
> commande alors le chauffage, l'actionneur agit sur la pièce, et l'utilisateur reçoit la confirmation.

## Diapo 6 — Exécution réelle : la température suit la consigne

**Qui :** Sami · **Durée :** 45 s · **Montrer :** les quatre terminaux, puis la courbe et les lettres A à E

> En haut, les vraies sorties de quatre processus au même moment : le capteur mesure, le contrôleur
> décide de chauffer, l'actionneur active le chauffage, et la pièce se réchauffe. En bas, toute la
> démonstration sur une courbe. Les zones orange, c'est le chauffage allumé. En A, la température monte
> jusqu'à la consigne de 24 degrés, puis le chauffage s'allume et s'éteint autour d'elle. En B et C,
> pendant les attaques, le système passe en état sûr : le chauffage est coupé et la pièce refroidit.
> En R, l'utilisateur rétablit le système. En D et E, nous coupons l'IA puis SPARK. Ryan présente les attaques.

## Diapo 7 — Modèle de menace et scénarios d'attaque

**Qui :** Ryan · **Durée :** 45 s · **Montrer :** la colonne « Qui la voit ? »

> Notre attaquant est sur le réseau : il peut lire la télémétrie publique et envoyer des commandes au
> contrôleur. Nous avons les trois attaques demandées par le plan, le rejeu, la source non autorisée et
> l'inondation, plus trois extensions : une température dangereuse, une transition interdite et un message
> malformé. La colonne importante est **« Qui la voit ? »**. Le rejeu, les 80 degrés et la transition
> ressemblent à du trafic normal : seul SPARK les voit. L'inondation est faite de commandes valides : seule
> l'IA la voit. C'est pour ça qu'il faut les deux.

## Diapo 8 — Exécution réelle : SPARK bloque ce que l'IA ne voit pas

**Qui :** Ryan · **Durée :** 45 s · **Montrer :** la fenêtre M6 ML (NORMAL), puis la fenêtre M7 SPARK (REJECT)

> Voici les attaques pendant une vraie exécution, avec quatre fenêtres : l'attaquant, le contrôleur,
> l'IA et SPARK. Regardez la fenêtre de l'IA : pour le rejeu, pour les 80 degrés et pour le START
> interdit, elle répond **NORMAL**. Pourtant la fenêtre SPARK montre que chacune est **rejetée**, avec sa
> raison exacte : commande rejouée, température invalide, transition invalide. Aucune n'est exécutée, et
> chacune est écrite dans le journal de sécurité. Au cinquième rejet, SPARK met le système en état sûr.
> Ibrahim montre le cas inverse.

## Diapo 9 — Architecture hybride : l'inondation est vue par l'IA

**Qui :** Ibrahim · **Durée :** 40 s · **Montrer :** « suspicious 1.00 » dans le diagramme

> L'inondation, c'est le cas inverse. Chaque commande STATUS est valide toute seule, donc les règles de
> SPARK l'accepteraient. Mais l'IA voit que vingt commandes arrivent à dix millisecondes d'écart, et elle
> répond SUSPICIOUS. SPARK transforme cet avis en rejet. Résultat : **19 commandes sur 20 bloquées** ; la
> première passe parce qu'elle arrive après un intervalle normal, et STATUS ne fait que lire l'état.
> Et ce qui est prouvé : l'IA peut ajouter un rejet, mais elle **ne peut jamais faire accepter** une
> commande que les règles refusent.

## Diapo 10 — Défaillances : panne de l'IA, panne de SPARK

**Qui :** Ibrahim · **Durée :** 35 s · **Montrer :** les croix rouges dans le diagramme, puis le tableau

> Nous avons aussi arrêté chaque unité pendant l'exécution. Si l'IA tombe, SPARK décide avec ses règles
> seules : la commande de l'utilisateur passe, et les 80 degrés de l'attaquant sont toujours rejetés.
> Si SPARK tombe, le contrôleur **rejette tout** : on ne fonctionne jamais sans la couche de sécurité.
> Le tableau montre les sept cas de panne testés, comme une IA qui renvoie un score impossible : tous
> donnent la bonne décision. Sami présente maintenant l'IA.

## Diapo 11 — Composant IA : données, entraînement et résultats

**Qui :** Sami · **Durée :** 1 min · **Montrer :** les bullets, le tableau des modèles, puis la ligne « Par type »

> Le chiffre de **1 300 commandes**, c'est 1 000 commandes normales de notre simulateur et 300 attaques
> de notre générateur. Pour chaque commande, nous calculons 13 caractéristiques, comme le temps depuis la
> commande précédente, qui est la plus utile. Nous entraînons sur 80 % et testons sur les 20 % restants,
> soit 260 commandes. Le Random Forest obtient **90 % d'exactitude**, la régression logistique 91 % :
> les deux sont très proches. La dernière ligne est la plus importante : l'IA reconnaît toutes les
> inondations et toutes les sources non autorisées, mais **aucun rejeu**. Elle ne peut donc pas décider
> seule. Enfin, notre premier document indiquait 92,3 % : ce résultat venait d'une exécution sans graine
> aléatoire fixe. Avec la graine fixe, le résultat est reproductible : 90,4 %. Ibrahim présente SPARK.

## Diapo 12 — Couche Ada/SPARK : règles et contrats

**Qui :** Ibrahim · **Durée :** 1 min · **Montrer :** le code de gauche ligne par ligne, puis l'invariant à droite

> Voici le vrai code SPARK. En haut à gauche, les cinq règles : message valide, source autorisée,
> numéro de séquence plus grand que le précédent, température entre 16 et 30 degrés, et transition
> permise. En dessous, la **postcondition**, c'est-à-dire ce que la fonction doit garantir pour toutes
> les entrées possibles. Elle dit trois choses : si une règle échoue, la décision est REJECT, quoi que
> dise l'IA ; une commande est acceptée seulement si toutes les règles passent et que l'IA est d'accord ;
> et une température acceptée est toujours dans les bornes. À droite, l'**invariant** : en état sûr, le
> système est toujours arrêté. Et la postcondition de Process garantit que le numéro de séquence ne
> recule jamais : un rejeu est donc toujours rejeté.

## Diapo 13 — Vérification formelle avec GNATprove

**Qui :** Ibrahim · **Durée :** 50 s · **Montrer :** le tableau des 8 propriétés, puis le total 16/16, puis la carte « mutation »

> À gauche, les huit propriétés de sécurité de notre plan, et l'endroit où chacune est prouvée. Le
> chiffre de **16 preuves**, ce sont les 16 obligations que GNATprove génère et démontre automatiquement :
> deux contrats fonctionnels, qui contiennent ces propriétés, deux vérifications d'absence d'erreur à
> l'exécution, une d'initialisation et onze de terminaison. Aucune n'est admise à la main. Mais une
> preuve dit seulement que le code respecte sa spécification. Pour vérifier la spécification elle-même,
> nous avons volontairement **introduit cinq bugs** : GNATprove les a tous détectés. Ryan présente les tests.

## Diapo 14 — Protocole expérimental et tests automatisés

**Qui :** Ryan · **Durée :** 40 s · **Montrer :** « 700 événements », puis la ligne Total = 83

> Pour comparer les configurations, nous générons un flux de **700 événements : 466 normaux et 234
> attaques** des six types. C'est de là que vient le chiffre de 234. Le même flux passe dans l'IA seule,
> SPARK seul et l'hybride, donc la comparaison est équitable. Un seul script, reproduce_results.sh,
> régénère tout : données, modèles, preuves, tests et résultats. Les **83 tests** sont listés à droite :
> 75 tests de la version précédente, et 8 nouveaux qui lancent les sept processus.

## Diapo 15 — Comparaison : IA seule, SPARK seul, hybride

**Qui :** Ryan · **Durée :** 50 s · **Montrer :** les barres rouges (66, 138, 0), puis le tableau coloré

> Ce graphique répond à la question du projet. Les barres rouges sont les attaques acceptées. L'IA seule
> en laisse passer **66** : les rejeux, les températures et les transitions. SPARK seul en laisse passer
> **138** : toutes les inondations. L'hybride n'en laisse passer **aucune**, d'où les 100 % bloqués. Le
> tableau de droite montre pourquoi : les deux composants n'ont pas les mêmes angles morts, et chaque
> case rouge d'un côté est verte de l'autre. Le coût, ce sont les barres orange : **50 commandes normales
> rejetées**, soit 10,7 %, toutes dues aux faux positifs de l'IA, que SPARK ne peut pas annuler, par conception.

## Diapo 16 — Performance et latence

**Qui :** Ryan · **Durée :** 30 s · **Montrer :** les trois cartes à droite

> La sécurité formelle coûte presque rien. Une décision SPARK prend **0,03 milliseconde** ; l'inférence
> de l'IA en prend environ 11. SPARK représente donc **0,3 %** du temps total. Dans la version distribuée,
> avec le réseau, une commande complète prend environ 14 millisecondes. Le débit est limité par l'IA, pas
> par SPARK. Sami conclut.

## Diapo 17 — Contributions individuelles

**Qui :** Sami · **Durée :** 25 s · **Montrer :** les trois colonnes, puis le bandeau du bas

> Chacun a une partie bien identifiée, visible dans l'historique Git : moi la simulation et l'IA, Ibrahim
> la couche SPARK et les preuves, Ryan les attaques, l'intégration et les tests. En décembre, suite à vos
> commentaires, nous avons construit ensemble le simulateur distribué et rendu tous les résultats reproductibles.

## Diapo 18 — Limites et perspectives

**Qui :** Sami · **Durée :** 30 s · **Montrer :** une limite, puis la perspective qui y répond

> Nous voyons aussi nos limites. L'autorisation repose sur un identifiant déclaré, sans signature. L'IA
> n'a appris que trois types d'attaques, et ses faux positifs se retrouvent dans l'hybride. Un attaquant
> peut déclencher l'état sûr : c'est un choix, le système s'arrête plutôt que de fonctionner sous attaque.
> Chaque perspective répond à une limite : signer les messages, mieux entraîner l'IA, et exécuter SPARK
> sur un vrai microcontrôleur.

## Diapo 19 — Conclusion

**Qui :** Ibrahim · **Durée :** 20 s · **Montrer :** les trois cartes

> Pour conclure : l'IA voit ce que les règles ne voient pas ; SPARK garantit ce que l'IA ne peut pas
> garantir ; et ensemble, aucune attaque sur 234 n'est acceptée, pour un coût de calcul négligeable.
> Merci. Nous répondons à vos questions.

---

## Questions probables (préparer, ne pas lire)

| Question | Qui répond | Réponse courte |
|---|---|---|
| Pourquoi 90,4 % et pas 92,31 % ? | Sami | L'ancien chiffre venait d'un tirage aléatoire non fixé ; avec `random.seed(42)` le résultat est identique à chaque exécution. |
| Pourquoi l'IA ne voit pas le rejeu ? | Sami | Un rejeu a le même rythme et le même contenu qu'une commande normale ; seule la mémoire du dernier numéro (dans SPARK) le détecte. |
| Que prouve exactement GNATprove ? | Ibrahim | Que pour **toutes** les entrées, le code respecte ses postconditions et ne plante pas. Il ne prouve pas que la spécification est la bonne : d'où le contrôle par mutation. |
| Les 50 faux positifs, c'est grave ? | Ryan | C'est le prix de la sécurité : une commande légitime refusée peut être renvoyée ; une attaque acceptée ne peut pas être annulée. |
| Et si l'attaquant usurpe `authorized_user` ? | Ryan | C'est notre limite principale ; la perspective est de signer les messages (HMAC) et de vérifier la signature dans SPARK. |
| Pourquoi des processus et pas de vraies machines ? | Ryan | Le protocole est du vrai TCP : il suffit de changer l'adresse 127.0.0.1 pour séparer les machines. |

## Temps par personne

| Personne | Diapos | Temps |
|---|---|---|
| Ibrahim | 1, 2, 9, 10, 12, 13, 19 | 4 min 15 s |
| Ryan | 3, 7, 8, 14, 15, 16 | 4 min 30 s |
| Sami | 4, 5, 6, 11, 17, 18 | 3 min 55 s |
| **Total** | 19 diapos | **12 min 40 s** (20 s de marge) |
