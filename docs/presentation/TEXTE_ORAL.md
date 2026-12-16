# Texte oral — présentation finale CSI 4900 (13 min)

Généré à partir des notes de l'orateur de `CSI4900_presentation_finale.pptx`. Durée cible par diapo entre parenthèses.

## Diapo 1 — CSI 4900 · PROJET DE FIN D'ÉTUDES · AUTOMNE 2026

IBRAHIM (20 s). Bonjour. Nous présentons un système de contrôle de température simulé, protégé par une architecture hybride : un modèle d'IA qui détecte les comportements anormaux, et une couche Ada/SPARK prouvée mathématiquement qui prend toujours la décision finale. Sami a fait la simulation et l'IA, Ryan les attaques, l'intégration et les tests, et moi la couche SPARK.

## Diapo 2 — Problème et objectif

IBRAHIM (30 s). Le problème : une IA est utile pour repérer des comportements anormaux, mais elle peut se tromper. Dans un système embarqué, on ne peut pas la laisser décider seule. Notre réponse : l'IA conseille, SPARK décide. À droite, ce que nous avons construit et mesuré ; chaque chiffre est expliqué dans la suite et se reproduit avec le script reproduce_results.sh.

## Diapo 3 — Architecture distribuée : 7 machines simulées

RYAN (1 min). Voici l'architecture. Chaque bloc est un programme qui tourne dans son propre processus et communique par TCP avec des messages JSON, comme un système client-serveur. Les clients : le capteur, l'utilisateur et l'attaquant. Les serveurs : le contrôleur, l'actionneur, l'unité IA, l'unité SPARK et l'environnement physique. Toute commande reçue par le contrôleur suit le même chemin : 1, avis de l'IA ; 2, décision de SPARK ; 3, exécution seulement si SPARK accepte. L'attaquant n'a accès qu'au contrôleur, comme n'importe quel client du réseau. Le code est dans le dossier distributed/.

## Diapo 4 — Modélisation des équipements et protocole

SAMI (45 s). Le tableau décrit chaque machine : son fichier, sa logique et les messages qu'elle échange. Le capteur mesure toutes les secondes ; le contrôleur compare la mesure à la consigne et commande l'actionneur ; l'actionneur agit sur l'environnement, qui suit un modèle thermique simple : la pièce perd de la chaleur vers l'extérieur et le chauffage en ajoute. Le temps est accéléré pour la démonstration.

## Diapo 5 — Fonctionnement normal : diagramme de séquence

SAMI (30 s). Ce diagramme n'est pas dessiné à la main : il vient de la trace des messages pendant l'exécution. L'utilisateur envoie START. Le contrôleur demande l'avis de l'IA, puis la décision de SPARK. SPARK accepte, le système démarre, et comme il fait 17,6 °C pour une consigne de 22, le contrôleur active le chauffage.

## Diapo 6 — Exécution réelle : la température suit la consigne

SAMI (45 s). En haut, les vraies sorties des quatre processus au même moment : le capteur mesure, le contrôleur reçoit START, décide de chauffer, l'actionneur active le chauffage et la température de la pièce monte. En bas, toute la démonstration : la température monte jusqu'à la consigne, le chauffage s'allume et s'éteint autour de 24 °C ; pendant les attaques, le système passe en état sûr, le chauffage est coupé et la pièce refroidit, jusqu'à ce que l'utilisateur rétablisse le système.

## Diapo 7 — Modèle de menace et scénarios d'attaque

RYAN (45 s). Notre modèle de menace : l'attaquant est sur le réseau, il peut écouter la télémétrie publique et envoyer des messages au contrôleur, mais il ne peut pas joindre directement l'IA ni SPARK. Nous avons les trois attaques demandées par le plan, plus trois extensions. La troisième colonne dit quel composant détecte chaque attaque : c'est la clé de l'architecture hybride.

## Diapo 8 — Exécution réelle : SPARK bloque ce que l'IA ne voit pas

RYAN (45 s). Quatre fenêtres au même moment : l'attaquant, le contrôleur, l'IA et SPARK. Regardez la fenêtre de l'IA : pour le rejeu, la température de 80 degrés et le START interdit, elle répond NORMAL, parce que ces messages ressemblent à du trafic normal. La fenêtre SPARK montre que chaque commande est rejetée avec sa raison exacte. Aucune n'est exécutée, et toutes sont journalisées.

## Diapo 9 — Architecture hybride : l'inondation est vue par l'IA

IBRAHIM (40 s). L'inondation est l'inverse : chaque commande prise seule est valide, donc les règles de SPARK l'accepteraient. C'est l'IA qui voit que vingt commandes arrivent en 200 millisecondes et répond SUSPICIOUS. SPARK transforme cet avis en rejet, puis passe en état sûr. Ce qui est prouvé : l'IA peut ajouter un rejet mais ne peut jamais faire accepter une commande que les règles refusent.

## Diapo 10 — Défaillances : panne de l'IA, panne de SPARK

IBRAHIM (35 s). Nous avons arrêté chaque unité pendant l'exécution. Si l'IA est en panne, SPARK décide avec ses seules règles : la commande valide passe, la température de 80 degrés est toujours rejetée. Si SPARK est en panne, le contrôleur rejette tout et arrête le système : on ne fonctionne jamais sans la couche de sécurité. Le tableau montre les 7 cas de panne testés, tous conformes.

## Diapo 11 — Composant IA : données, entraînement et résultats

SAMI (1 min). Les données viennent de notre simulateur : mille commandes normales et trois cents attaques, avec treize caractéristiques par commande. Nous avons comparé deux modèles sur les mêmes 20 % de test. Ils sont très proches : la régression logistique a même un peu plus de rappel. Nous gardons le Random Forest pour son importance des variables et parce qu'il capte les interactions, mais l'important est la dernière ligne : l'IA détecte parfaitement l'inondation et les sources non autorisées, et ne voit aucun rejeu. C'est pour ça qu'elle ne peut pas décider seule. Remarque : le chiffre de 92,3 % de notre première version venait d'une exécution sans graine fixe ; avec la graine fixe, le résultat reproductible est 90,4 %.

## Diapo 12 — Couche Ada/SPARK : règles et contrats

IBRAHIM (1 min). À gauche, les cinq règles déterministes, et la postcondition de Validate_Command : si une règle échoue, la décision est REJECT, quoi que dise l'IA ; une commande est acceptée exactement quand toutes les règles passent et que l'IA est d'accord. La dernière clause écrit les bornes de température en dur, pour qu'une erreur dans une constante ne puisse pas affaiblir la spécification. À droite, l'invariant : en état sûr, le système est toujours arrêté ; et la postcondition de Process garantit que les numéros de séquence ne reculent jamais, donc qu'un rejeu est toujours rejeté.

## Diapo 13 — Vérification formelle avec GNATprove

IBRAHIM (50 s). Les seize preuves, ce sont seize obligations générées par GNATprove : deux contrats fonctionnels, qui contiennent les huit propriétés du plan, deux vérifications d'absence d'erreur à l'exécution, une d'initialisation et onze de terminaison. Rien n'est admis sans preuve. Mais une preuve dit seulement que le code respecte sa spécification ; pour vérifier la spécification elle-même, nous avons injecté cinq bugs : GNATprove les a tous détectés. La propriété 8 est garantie par l'architecture : seul M7 peut répondre ACCEPT.

## Diapo 14 — Protocole expérimental et tests automatisés

RYAN (40 s). Pour l'évaluation, nous générons un flux de sept cents événements avec une graine fixe, et nous le passons dans les trois configurations. Tout se reproduit avec un seul script, qui garde la sortie complète de chaque étape. À droite, ce que couvrent les 83 tests : 75 de la version précédente plus 8 qui lancent les 7 processus et vérifient attaques, pannes et chauffage.

## Diapo 15 — Comparaison : IA seule, SPARK seul, hybride

RYAN (50 s). Le graphique répond à la question du projet. L'IA seule laisse passer 66 attaques ; SPARK seul en laisse passer 138, toutes des inondations ; l'hybride n'en laisse passer aucune. Le tableau de droite explique pourquoi : les deux composants n'ont pas les mêmes angles morts. Le prix, ce sont 50 commandes normales rejetées à cause des faux positifs de l'IA, que SPARK ne peut pas annuler par conception.

## Diapo 16 — Performance et latence

RYAN (30 s). Le coût de la sécurité formelle est négligeable : une décision SPARK prend quelques centièmes de milliseconde, l'inférence de l'IA une dizaine. Dans la version distribuée, chaque aller-retour TCP ajoute un peu de temps, mais une commande complète reste autour de 14 ms. Le débit de l'hybride est limité par l'IA, pas par SPARK.

## Diapo 17 — Contributions individuelles

SAMI (25 s). Chacun a une partie identifiable, visible dans l'historique Git. Le simulateur distribué, le modèle thermique et la reproductibilité ont été faits ensemble en décembre, à la suite de vos commentaires. [À ajuster par l'équipe si la répartition réelle est différente.]

## Diapo 18 — Limites et perspectives

SAMI (30 s). Nos principales limites : l'authentification repose sur un identifiant déclaré, l'IA n'a vu que trois types d'attaques, et ses faux positifs se transmettent à l'hybride. L'état sûr est un compromis assumé : un attaquant peut le déclencher, mais le système s'arrête au lieu de fonctionner sous attaque. Les perspectives répondent directement à ces limites.

## Diapo 19 — Conclusion

IBRAHIM (20 s). En résumé : l'IA détecte ce que les règles ne voient pas, SPARK garantit ce que l'IA ne peut pas garantir, et ensemble aucune attaque n'est acceptée, pour un coût de calcul négligeable. Merci, nous répondons à vos questions.

## Temps par personne

- Ibrahim : 4 min 15 s
- Ryan : 4 min 30 s
- Sami : 3 min 55 s
- **Total : 12 min 40 s** (environ 20 s de marge pour les transitions)
