# ConcatCode

Exportez les sources d’un projet dans un fichier texte et une archive ZIP, avec les chemins relatifs préservés. Tout le traitement reste sur votre machine.

## Installation et utilisation

Python 3.10 ou plus récent suffit pour la ligne de commande. [Télécharger les sources au format ZIP](https://github.com/Duperopope/concat-code/archive/refs/heads/main.zip). Décompressez l’archive, ouvrez le dossier obtenu dans un terminal et lancez la commande suivante. Remplacez le chemin par celui du projet à exporter.

```sh
python Concatcode.py /chemin/vers/le/projet
```

La commande affiche les chemins du fichier `concat.txt`, de l’archive `sources.zip` et de la copie `Source`. Ils sont créés dans `.concatcode/version_...` à l’intérieur du projet choisi. Deux fichiers portant le même nom dans des dossiers différents restent distincts. Un nouvel export crée une nouvelle version.

L’export accepte les sources textuelles UTF-8 usuelles. Il exclut les dossiers cachés, Git, les dépendances, les compilations, les exports précédents, les liens symboliques et les fichiers dont le nom contient `secret`, `credential`, `password` ou `private_key`. Les fichiers `.env` sont exclus. Cette sélection ne détecte pas les secrets écrits dans un fichier source ordinaire. Relisez le texte avant de le partager. L’archive contient exactement les sources sélectionnées et ne constitue pas une sauvegarde complète du projet. Les règles `.gitignore` personnalisées ne sont pas interprétées.

## Interface graphique facultative

```sh
python -m venv .venv
# Activez cet environnement selon votre système.
python -m pip install PyQt5==5.15.11
python Concatcode.py
```

Choisissez le dossier du projet avec « Choose project ». Le chemin reste affiché. Vous pouvez changer de dossier à tout moment. Annuler la sélection conserve le dossier précédent. Elle permet de sauvegarder, restaurer, archiver et extraire des versions. Une restauration demande confirmation avant de remplacer les fichiers correspondants, conserve les autres fichiers et respecte les sous-dossiers. Les archives avec des chemins sortant du dossier de destination sont refusées. Une archive de version ou un fichier `sources.zip` extrait depuis l’interface réapparaît dans la liste des versions restaurables. Un export qui contient son propre sous-dossier `Source/` conserve ce sous-dossier et ses fichiers voisins après réimportation. L’archivage vérifie les empreintes des fichiers et la présence des dossiers vides avant de retirer la version d’origine. Un dossier illisible interrompt l’opération. Les anciennes archives non marquées de versions doivent conserver leur nom `version_*.zip`. Les dossiers de stockage symboliques sont refusés et les fichiers non ordinaires sont ignorés.

## Vérification

```sh
python -m unittest discover -s tests -v
```

Avec PyQt5 installé, les tests graphiques utilisent Qt hors écran et ne montrent aucune fenêtre sur le bureau. Ils vérifient la sauvegarde, l’archivage, la réimportation, la restauration et l’annulation du sélecteur.

Les tests utilisent des projets temporaires et couvrent la commande réelle, les exclusions, les noms identiques, la restauration et les chemins d’archive malveillants. Les archives ZIP de la branche principale excluent les anciens exécutables, les dossiers de compilation et le journal d’erreurs. La compilation Windows historique du dépôt dans `dist/` et les anciennes releases précèdent ces corrections et ne doivent pas être utilisées pour ces garanties. Cette version est distribuée sous forme de sources Python. Aucune nouvelle compilation Windows n’a été validée.

[Profil de Samir Medjaher](https://duperopope.github.io/SamirMedjaher/) · [Contact](https://duperopope.github.io/SamirMedjaher/contact.html)
