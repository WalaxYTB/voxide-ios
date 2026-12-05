# VOXIDE sur l'App Store — comme pour ORBYT

Tout passe par **Codemagic**, comme pour ORBYT. Le compte Codemagic, la clé Apple (intégration `orbyt`) et le groupe `orbyt_signing` servent aussi pour VOXIDE : il n'y a rien à recréer.

Déjà prêt dans le projet :
- Achats d'éclats par Apple : 5 packs consommables, créés tout seuls par l'étape 2.
- Aucune pub et aucun éclat gratuit.
- Suppression du compte Walax dans le jeu (Réglages > Compte Walax). Apple l'exige.
- App iPhone en paysage. Les iPad peuvent quand même l'installer, donc pas besoin de captures iPad.
- Fiche en français et en anglais, 5 captures, classification par âge et notes pour Apple.

## 1. Dépôt GitHub (1 min)
https://github.com/new > nom `voxide-ios` > **Private** > ne coche rien > **Create repository**.
Dis ensuite à Claude « c'est créé » : il y envoie le projet.

## 2. L'app dans App Store Connect (2 min)
https://appstoreconnect.apple.com/apps > **+** > **Nouvelle app** :
- Plateforme : iOS. Nom : `VOXIDE` (s'il est pris : `VOXIDE: Zombies & PvP`).
- Langue principale : Français (Canada). SKU : `voxide`.
- Identifiant de lot : `com.cedrikroy.bastionz`.

Si cet identifiant n'apparaît pas dans la liste, enregistre-le avant :
https://developer.apple.com/account/resources/identifiers/list > **+** > App IDs > App > Explicit `com.cedrikroy.bastionz`.

## 3. Ajouter VOXIDE dans Codemagic (1 min)
https://codemagic.io/apps > **Add application** > GitHub > `voxide-ios` > Finish.
Codemagic lit tout seul le fichier `codemagic.yaml`.

## 4. Lancer, dans l'ordre (bouton « Start new build » de Codemagic)
1. **1 · Compiler l'app** : 15 à 25 min. Attends ensuite le courriel d'Apple qui confirme que le build est traité (10 à 30 min).
2. **2 · Remplir la fiche App Store** : textes, captures, catégories (Action), prix gratuit, les 5 packs d'éclats, âge. Lis le RÉSUMÉ à la fin du journal.
3. Dans App Store Connect, fais à la main :
   - **Confidentialité de l'app** : pseudo et progression (liés au compte s'il en crée un), aucun suivi publicitaire.
   - Vérifie la **classification par âge** : violence de dessin animé fréquente, armes, discussion entre amis.
4. **3 · Envoyer à Apple** : rattache le build et soumet la version et les achats. Apple répond en général en 1 à 3 jours.

Tu veux tester avant d'envoyer ? Après l'étape 1, TestFlight > Testeurs internes > ajoute-toi, puis installe l'app avec TestFlight. Les achats y sont gratuits (paiement fictif d'Apple).

## Mises à jour ensuite
Claude envoie la nouvelle version du jeu dans le dépôt. Relance **1 · Compiler l'app** : la version de l'app suit celle du jeu (ex. 3.75.63). Ensuite, dans App Store Connect, crée la nouvelle version et lance **3 · Envoyer à Apple**.
