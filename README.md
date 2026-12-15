# ConcatCode

Rassemblez les fichiers source d’un projet dans un texte lisible et une archive ZIP. ConcatCode conserve les chemins relatifs. Le traitement reste sur votre machine.

**Version 1.2.0** · [Téléchargements](https://github.com/Duperopope/concat-code/releases/latest) · [Contrôles automatisés](https://github.com/Duperopope/concat-code/actions/workflows/test.yml)

<a id="demo"></a>
## Premier essai : trois fichiers fictifs

Téléchargez [ConcatCode.pyz](https://github.com/Duperopope/concat-code/releases/download/v1.2.0/ConcatCode.pyz). Avec Python 3.10 ou plus récent, ouvrez un terminal à côté du téléchargement et lancez :

```sh
python ConcatCode.pyz --demo
```

Sous Windows : `py ConcatCode.pyz --demo`. Sous Linux : `python3 ConcatCode.pyz --demo`.

**Résultat attendu : `"files": 3`**, avec les chemins de `concat.txt`, `sources.zip` et du dossier du projet fictif (`demo_directory`). Ouvrez `concat.txt` au chemin indiqué : il contient `README.md`, `app.py` et `lib/greeting.py`, dont le texte « Bonjour ». Le ZIP contient ces mêmes trois fichiers avec leurs chemins. Rien à configurer ni à télécharger en plus de Python et de l’application.

L’essai crée un dossier temporaire neuf à chaque lancement. Il ne lit aucun projet personnel et ne modifie aucun fichier existant. Les résultats restent consultables après la commande, jusqu’au nettoyage des fichiers temporaires par votre système ; copiez-les ailleurs si vous souhaitez les garder. Vous pouvez supprimer uniquement le dossier `concatcode-demo-…` indiqué une fois l’essai terminé.

**Dans l’interface**, après [installation](#utiliser-linterface), cliquez sur **Essayer avec un projet fictif**, puis **Ouvrir le dossier du résultat**. Le même essai démarre sans sélectionner votre projet. Il devient le dossier sélectionné ; cliquez ensuite sur **Choisir…** pour travailler sur un autre projet.

La commande installée `concatcode --demo` et les sources `python Concatcode.py --demo` proposent le même essai. Les trois fichiers fictifs sont inclus dans le `.pyz` et le paquet Python.

## Exporter un dossier

Utilisez Python 3.10 ou plus récent. Téléchargez [ConcatCode.pyz](https://github.com/Duperopope/concat-code/releases/download/v1.2.0/ConcatCode.pyz), ouvrez un terminal à côté du fichier et remplacez le chemin de l’exemple par celui de votre projet.

```sh
python ConcatCode.pyz "chemin/vers/mon projet"
```

Sous Windows, vous pouvez remplacer `python` par `py`. Sous Linux, utilisez `python3` si nécessaire. Un projet avec des règles Git nécessite [Git](https://git-scm.com/downloads) et une copie de travail utilisable. La commande fonctionne sans bibliothèque Python supplémentaire.

Un dossier daté est créé dans `.concatcode/` à la racine du projet. Les chemins complets sont indiqués en sortie au format JSON.

| Résultat | Utilisation |
| --- | --- |
| `concat.txt` | Lire les fichiers à la suite, avec leur chemin d’origine |
| `sources.zip` | Transférer les sources sélectionnées en conservant les sous-dossiers |
| `Source/` | Consulter ou restaurer la copie locale de cette version |

## Utiliser l’interface

![Fenêtre ConcatCode avec le sélecteur de dossier, l’export et les commandes de gestion des versions](docs/concatcode.png)

Téléchargez le [paquet Python](https://github.com/Duperopope/concat-code/releases/download/v1.2.0/concatcode-1.2.0-py3-none-any.whl). Ouvrez un terminal dans le dossier du téléchargement. La première installation graphique télécharge PyQt5 dans un environnement isolé.

### Windows PowerShell

```powershell
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install ".\concatcode-1.2.0-py3-none-any.whl[gui]"
.\.venv\Scripts\concatcode-gui.exe
```

### Linux

```sh
python3 -m venv .venv
.venv/bin/python -m pip install "./concatcode-1.2.0-py3-none-any.whl[gui]"
.venv/bin/concatcode-gui
```

Pour les ouvertures suivantes, seule la dernière commande est nécessaire. Le paquet installe également la commande `concatcode`. Sans l’option `[gui]`, seule la ligne de commande est utilisable.

L’interface suit la langue du système, en français ou en anglais. Choisissez un dossier avec **Ctrl+O** ou **Choisir**, puis **Exporter les sources**. Le bouton **Ouvrir le dossier du résultat** donne directement accès à l’export. Utilisez Tab et Maj+Tab pour vous déplacer, Espace pour activer un bouton et Échap pour fermer un sélecteur.

- **Archiver** remplace une version locale par un ZIP dans `.concatcode/Archived_Versions/` après confirmation et vérification de son contenu.
- **Importer un ZIP** ajoute une version disponible sans remplacer les fichiers du projet. Les archives de versions antérieures non marquées doivent conserver leur nom `version_*.zip`.
- **Restaurer** remplace uniquement les fichiers correspondants après confirmation. Toute destination incompatible bloque la restauration. En cas d’erreur d’écriture, l’outil tente de remettre les fichiers d’origine et indique le dossier de secours si cette récupération échoue. Évitez les écritures concurrentes.

## Avant de partager un export

L’outil retient une sélection de fichiers source UTF-8. Il ignore notamment les dossiers cachés, les dépendances courantes, les compilations, les liens symboliques, les fichiers cachés et certains noms évoquant des secrets. Dans un dépôt Git, les règles d’exclusion s’appliquent aussi aux fichiers déjà suivis. Si des règles sont présentes et que Git ne peut pas les vérifier, l’export s’arrête. Pour un projet extrait d’un ZIP avec un fichier `.gitignore`, utilisez de préférence un clone Git.

**Relisez toujours les fichiers avant envoi.** Un secret ou une donnée personnelle peut se trouver dans un fichier autorisé. Conservez une sauvegarde indépendante du projet. L’export exclut certains fichiers et une panne de courant peut interrompre une restauration. N’importez que des archives de confiance, après vérification de l’espace disponible.

## Vérifier et reconstruire

Depuis les sources, utilisez `python Concatcode.py` pour ouvrir l’interface avec PyQt5 installé, ou `python Concatcode.py mon-dossier` pour exporter directement.

```sh
python -m pip install PyQt5==5.15.11
python -m unittest discover -s tests -v
python tools/build_release.py --output release-artifacts
```

Le dossier de sortie doit être neuf. Avec `CONCAT_TEST_DISTRIBUTION=1`, la suite construit les deux paquets et teste l’installation dans un environnement temporaire. Les tests graphiques utilisent Qt hors écran. Certains contrôles de permissions et de fichiers spéciaux sont spécifiques aux systèmes POSIX. Le fichier `SHA256SUMS` joint à la version permet de vérifier les téléchargements.

La version 1.2.0 est distribuée en Python. L’exécutable Windows historique et la publication de 2024 précèdent ces corrections. Les archives de sources récentes excluent les anciens exécutables et journaux.

[Licence MIT](LICENSE) · [Profil de Samir Medjaher](https://duperopope.github.io/SamirMedjaher/) · [Contact](https://duperopope.github.io/SamirMedjaher/contact.html)
