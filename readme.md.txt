# Studio Cadre

Un outil léger et rapide pour automatiser le cadrage et l'exportation de vos photographies.

---

## 📷 Présentation

**Studio Cadre** permet de traiter rapidement vos fichiers image (RAW, JPEG, PNG, etc.) en leur appliquant un cadre personnalisé ou en ajustant leurs dimensions pour le web ou l'impression. 

* **Interface simple** : Glissez-déposez vos photos directement sur le programme.
* **Traitement autonome** : Fonctionne via un exécutable autonome sans nécessiter l'installation de Python.
* **Intégration Windows** : Compatible avec le menu contextuel *« Ouvrir avec... »*.

---

## 🛠️ Prérequis : Installer ImageMagick sur Windows 11

Studio Cadre utilise **ImageMagick** pour le traitement et la conversion des images. Suivez ces étapes pour l'installer rapidement :

### 1. Télécharger l'installateur
1. Rendez-vous sur la page officielle : [imagemagick.org/script/download.php#windows](https://imagemagick.org/script/download.php#windows)
2. Téléchargez la version recommandée :  
   **`ImageMagick-7.x.x-x-Q16-HDRI-x64-dll.exe`**

### 2. Procéder à l'installation
1. Lancez le fichier `.exe` téléchargé.
2. Acceptez la licence et conservez le dossier d'installation par défaut.
3. ⚠️ **Étape importante** : Sur l'écran *« Select Additional Tasks »*, assurez-vous que les options suivantes sont **bien cochées** :
   * `Add application path to your system path` *(indispensable pour que le logiciel trouve ImageMagick)*
   * `Install legacy utilities (e.g. convert)` *(recommandé)*

4. Cliquez sur **Next** puis sur **Install**, et enfin sur **Finish**.

### 3. Vérifier l'installation
Ouvrez une invite de commandes (`cmd`) ou PowerShell et tapez :

```cmd
magick --version