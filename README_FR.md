# IPTV CHECKER PRO — projet Android

Ce dossier contient le code Python d'origine et la configuration pour construire un APK Android avec GitHub Actions.

## Fichiers
- `main.py` : application et interface d'origine.
- `buildozer.spec` : configuration Android (Kivy + requests, permission Internet).
- `.github/workflows/android.yml` : compilation automatique de l'APK.

## Compilation avec GitHub
1. Crée un dépôt GitHub.
2. Téléverse le contenu de ce dossier à la racine du dépôt (y compris le dossier `.github/workflows`).
3. Ouvre l'onglet **Actions**.
4. Lance **Build IPTV CHECKER PRO APK** avec **Run workflow**, ou attends le lancement après le push.
5. Quand le travail est terminé, ouvre-le et télécharge l'artefact **IPTV-CHECKER-PRO-APK**.
6. Décompresse l'artefact puis installe le fichier `.apk` sur ton téléphone.

L'APK debug est destiné à l'installation et aux essais. Android peut demander d'autoriser l'installation depuis cette source.
