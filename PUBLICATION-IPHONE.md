# VOXIDE sur l'App Store — sans Mac

L'app est compilée sur un Mac de GitHub (gratuit), qui l'envoie directement sur App Store Connect.
Tu n'as jamais besoin de Mac ni de Xcode. Compte environ 1 h la première fois, ensuite c'est un clic par mise à jour.

Ce qui est déjà fait dans le projet :
- Les achats d'éclats passent par Apple (achats intégrés), avec les 5 packs ci-dessous.
- Aucune pub et aucun éclat gratuit.
- Suppression du compte Walax possible dans le jeu (Réglages > Compte Walax). Apple l'exige.
- Écran en paysage, iPhone et iPad, sans question de chiffrement à l'envoi.

---

## 1. Créer le dépôt GitHub (1 min)
1. Va sur https://github.com/new
2. Nom : `voxide-ios`, coche **Private**, ne coche rien d'autre (pas de README).
3. Clique **Create repository**, puis dis à Claude « le dépôt voxide-ios est créé » : il y envoie le projet.

## 2. Enregistrer l'identifiant de l'app (2 min)
1. https://developer.apple.com/account/resources/identifiers/list > **+**
2. **App IDs** > **App** > Continue.
3. Description : `VOXIDE`. Bundle ID : **Explicit** = `com.cedrikroy.bastionz`
4. Laisse les cases par défaut (In-App Purchase est déjà inclus) > Continue > Register.

## 3. Créer l'app dans App Store Connect (3 min)
1. https://appstoreconnect.apple.com/apps > **+** > **Nouvelle app**
2. Plateforme : iOS. Nom : `VOXIDE` (si le nom est pris : `VOXIDE: Zombies & PvP`).
3. Langue principale : Français (Canada). Identifiant de lot : `com.cedrikroy.bastionz`. SKU : `voxide`.

## 4. Contrats, banque et taxes (obligatoire pour vendre)
App Store Connect > **Entreprise** (Business) :
- Accepte le **Contrat des apps payantes** (Paid Apps Agreement).
- Ajoute ton compte bancaire et remplis les formulaires fiscaux (Canada et États-Unis : formulaire W-8BEN).
- En tant que particulier, c'est Apple qui perçoit et verse la TPS/TVQ sur tes ventes.
Tant que ce contrat n'est pas « Actif », les achats ne fonctionnent pas, même en test.

## 5. Créer les 5 packs d'éclats
App Store Connect > VOXIDE > **Monétisation > Achats intégrés** > **+** > type **Consommable**.
Crée-les avec EXACTEMENT ces identifiants de produit :

| Identifiant du produit | Nom affiché | Prix conseillé |
|---|---|---|
| `bz_gems_500` | 500 éclats | 5,99 $ CA |
| `bz_gems_1000` | 1 000 éclats | 10,99 $ CA |
| `bz_gems_2800` | 2 800 éclats | 26,99 $ CA |
| `bz_gems_5000` | 5 000 éclats | 42,99 $ CA |
| `bz_gems_13500` | 13 500 éclats | 104,99 $ CA |

Pour chacun : ajoute une description courte (ex. « 500 éclats pour la boutique de VOXIDE ») et, dans « Informations pour la vérification », une capture de la boutique (prends `iphone_4_boutique.png` dans le dossier de captures).

## 6. Clé API pour GitHub (3 min)
1. App Store Connect > **Utilisateurs et accès** > **Intégrations** > **App Store Connect API** > **Clés d'équipe** > **+**
2. Nom : `GitHub`. Accès : **Admin** > Générer.
3. **Télécharge le fichier .p8** : Apple ne le laisse télécharger qu'une seule fois. Garde-le précieusement et ne l'envoie à personne.
4. Note l'**ID de la clé** (10 caractères) et l'**Issuer ID** (affiché au-dessus de la liste).
5. Ton **Team ID** : https://developer.apple.com/account > Détails de l'abonnement (10 caractères).

## 7. Donner la clé à GitHub (c'est toi qui le fais, pas Claude)
Dans le dépôt `voxide-ios` sur GitHub : **Settings > Secrets and variables > Actions > New repository secret**.
Crée ces 4 secrets :

| Nom du secret | Valeur |
|---|---|
| `APPLE_TEAM_ID` | ton Team ID |
| `ASC_KEY_ID` | l'ID de la clé |
| `ASC_ISSUER_ID` | l'Issuer ID |
| `ASC_KEY_P8` | ouvre le fichier .p8 avec le Bloc-notes et colle TOUT son contenu (de -----BEGIN à -----END) |

GitHub chiffre les secrets : personne ne peut les relire, même pas Claude.

## 8. Compiler et envoyer
Dans le dépôt : **Actions** > « iPhone : envoyer sur TestFlight » > **Run workflow**. Tu peux aussi demander à Claude de le lancer.
Ça prend 15 à 25 minutes. Ensuite Apple traite le fichier (10 à 30 min) et il apparaît dans App Store Connect > **TestFlight**.

## 9. Tester sur ton iPhone
1. Installe l'app **TestFlight** (App Store) sur ton iPhone.
2. App Store Connect > TestFlight > **Testeurs internes** > ajoute-toi.
3. Ouvre l'invitation dans TestFlight > Installer.
4. Les achats dans une version TestFlight sont **gratuits** (faux paiement Apple) : achète un pack et vérifie que les éclats arrivent.

## 10. Envoyer en vérification
Dans App Store Connect > VOXIDE > la version 1.0 :
- **Captures** : prends celles du dossier de captures (`iphone_*.png` pour l'iPhone 6,9 po, `ipad_*.png` pour l'iPad 13 po).
- **Description, mots-clés, URL d'assistance** : `https://walaxgames.com/contact.html`
- **Politique de confidentialité** : `https://walaxgames.com/confidentialite.html`
- **Confidentialité de l'app** : le jeu enregistre un pseudo, la progression, et le compte Walax si le joueur en crée un. Il n'y a aucun suivi publicitaire.
- **Classification par âge** : réponds au questionnaire (violence de dessin animé ou fantastique fréquente).
- **Build** : choisis celui envoyé par GitHub.
- **Achats intégrés** : ajoute les 5 packs à cette version (obligatoire pour la première vérification).
- Clique **Soumettre pour vérification**. Apple répond en général en 1 à 3 jours.

## Mises à jour ensuite
Claude met le jeu à jour dans le dépôt. Lance **Run workflow** (ou demande-le à Claude), puis, dans App Store Connect, crée une nouvelle version, choisis le nouveau build et soumets.
