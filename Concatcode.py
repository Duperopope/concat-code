"""Local desktop interface. Passing a directory runs the dependency-free CLI."""
import sys
from pathlib import Path
from datetime import datetime
from functools import partial

from concat_core import (
    archive_version, export_project, import_version, project_store, restore_project,
    version_source, create_demo,
)

if __name__ == "__main__" and len(sys.argv) > 1:
    from concat_core import main
    sys.exit(main())

try:
    from PyQt5.QtCore import QLocale, QThread, QTimer, Qt, QUrl
    from PyQt5.QtGui import QDesktopServices, QKeySequence
    from PyQt5.QtWidgets import (
        QApplication, QComboBox, QDialog, QDialogButtonBox, QFileDialog, QFrame,
        QHBoxLayout, QLabel, QLineEdit, QMainWindow, QMessageBox, QPushButton,
        QScrollArea, QShortcut, QVBoxLayout, QWidget,
    )
except ModuleNotFoundError as exc:
    if exc.name != "PyQt5":
        raise
    raise SystemExit(
        "Interface graphique / Desktop interface: python -m pip install PyQt5==5.15.11\n"
        "CLI: python Concatcode.py <project-directory>"
    ) from None


def tr(fr, en):
    return fr if QLocale().language() == QLocale.French else en


STYLE = """
QMainWindow, QDialog, QMessageBox, QWidget#content {background: #f8f8f4; color: #0b2729;}
QWidget#banner {background: #0b282b;}
QLabel {color:#153638; background:transparent;}
QLabel#brand {color:#ffffff; font-weight:700;}
QLabel#tag {color:#a7ead2; font-weight:600;}
QLabel#intro {color:#e0edea;}
QLabel#title {font-weight:700;}
QLabel#status {background:#e2f1e9; color:#104f41; padding:10px; border-radius:5px;}
QFrame#rule {background:#c9d6d1;}
QPushButton, QLineEdit, QComboBox {
    background:#ffffff; color:#0d3d3b; border:1px solid #6c8882;
    border-radius:6px; padding:9px 13px;
}
QLineEdit {selection-background-color:#17594e; selection-color:white;}
QPushButton {font-weight:600;}
QPushButton:hover {background:#e0f6ec;}
QPushButton#primary {background:#11574c; border-color:#11574c; color:white;}
QPushButton#primary:hover {background:#0b3e39;}
QPushButton:focus, QPushButton#primary:focus, QLineEdit:focus, QComboBox:focus {
    border:3px solid #b0471d; padding:7px 11px;
}
QPushButton#primary:focus {background:#b4f1d8; color:#0b282b;}
QPushButton:disabled, QPushButton#primary:disabled {
    color:#455e5c; background:#e4e9e7; border-color:#a1b5b1;
}
"""


def label(text, name="", scale=1):
    item = QLabel(text)
    item.setTextFormat(Qt.PlainText)
    item.setWordWrap(True)
    item.setObjectName(name)
    if scale != 1:
        font = item.font()
        if font.pointSizeF() > 0:
            font.setPointSizeF(font.pointSizeF() * scale)
        else:
            font.setPixelSize(round(font.pixelSize() * scale))
        item.setFont(font)
    return item


class Task(QThread):
    """Run file I/O off the GUI thread. Read the result only after finished."""
    def __init__(self, func, owner):
        super().__init__(owner)
        self.func = func
        self.result = None
        self.error = None

    def run(self):
        try:
            self.result = self.func()
        except Exception as error:
            self.error = error


class VersionSelectionDialog(QDialog):
    def __init__(self, versions, action_name, parent=None):
        super().__init__(parent)
        self.setWindowTitle(action_name)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(22, 20, 22, 20)
        layout.setSpacing(14)
        prompt = label(tr("Version du projet", "Project version"), "title")
        layout.addWidget(prompt)
        self.combo = QComboBox()
        self.combo.setAccessibleName(prompt.text())
        prompt.setBuddy(self.combo)
        for version in versions:
            try:
                when = datetime.strptime(version[8:23], "%Y%m%d_%H%M%S")
                stamp = when.strftime(tr("%d/%m/%Y à %H:%M:%S", "%Y-%m-%d at %H:%M:%S"))
                if version.endswith("_import"):
                    stamp += tr(" · Import", " · Imported")
                self.combo.addItem(stamp, version)
            except ValueError:
                self.combo.addItem(version, version)
        layout.addWidget(self.combo)
        ref = QLineEdit()
        ref.setReadOnly(True)
        ref.setAccessibleName(tr("Dossier de la version", "Version folder"))
        ref.setText(self.combo.currentData())
        self.combo.currentIndexChanged.connect(lambda: ref.setText(self.combo.currentData()))
        layout.addWidget(ref)
        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        buttons.button(QDialogButtonBox.Ok).setText(action_name)
        buttons.button(QDialogButtonBox.Cancel).setText(tr("Annuler", "Cancel"))
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)
        self.resize(450, self.sizeHint().height())

    def get_selected_version(self):
        if self.exec_() == QDialog.Accepted:
            return self.combo.currentData()
        return None


class VersionManagerApp(QMainWindow):
    def __init__(self):
        super().__init__()
        self.project_dir = None
        self.output_dir = None
        self.task = None
        self.setWindowTitle("ConcatCode")
        self.setStyleSheet(STYLE)
        main = QWidget()
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        scroll.setWidget(main)
        self.setCentralWidget(scroll)
        main.setObjectName("content")
        main.setAttribute(Qt.WA_StyledBackground, True)
        outer = QVBoxLayout(main)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)
        banner = QFrame()
        banner.setObjectName("banner")
        head = QVBoxLayout(banner)
        head.setContentsMargins(26, 22, 26, 24)
        head.setSpacing(10)
        line = QHBoxLayout()
        line.addWidget(label("ConcatCode", "brand", 1.8), 1)
        line.addWidget(label(tr("TRAITEMENT LOCAL", "LOCAL ONLY"), "tag"))
        head.addLayout(line)
        head.addWidget(label(tr(
            "Regroupez le code du projet dans un fichier texte et une archive ZIP.",
            "Collect your project’s source files into one text file and a ZIP archive."
        ), "intro"))
        outer.addWidget(banner)
        body = QVBoxLayout()
        outer.addLayout(body)
        body.setContentsMargins(26, 22, 26, 24)
        body.setSpacing(14)
        folder = label(tr("Dossier du projet", "Project folder"), "title", 1.1)
        body.addWidget(folder)
        choice = QHBoxLayout()
        self.project_path = QLineEdit()
        self.project_path.setReadOnly(True)
        self.project_path.setAccessibleName(folder.text())
        self.project_path.setText(tr("Aucun dossier choisi", "No folder selected"))
        folder.setBuddy(self.project_path)
        choice.addWidget(self.project_path, 1)
        self.project_btn = QPushButton(tr("Choisir…", "Choose…"))
        self.project_btn.setAccessibleName(tr("Choisir le dossier du projet", "Choose project folder"))
        self.project_btn.clicked.connect(self.select_project)
        choice.addWidget(self.project_btn)
        body.addLayout(choice)
        self.save_btn = QPushButton(tr("Exporter les sources", "Export sources"))
        self.save_btn.setObjectName("primary")
        self.save_btn.clicked.connect(self.save_version)
        body.addWidget(self.save_btn)
        self.demo_btn = QPushButton(tr("Essayer avec un projet fictif", "Try a sample project"))
        self.demo_btn.clicked.connect(self.try_demo)
        body.addWidget(self.demo_btn)
        body.addWidget(label(tr(
            "L’essai exporte 3 fichiers fournis dans un nouveau dossier temporaire, sans lire votre projet.",
            "The demo exports 3 bundled files in a new temporary folder without reading your project."
        )))
        body.addWidget(label(tr(
            "Seuls les fichiers pris en charge sont copiés. Vérifiez le contenu avant de le partager.",
            "Only supported files are copied. Review your export before sharing it."
        )))
        rule = QFrame()
        rule.setObjectName("rule")
        rule.setFixedHeight(1)
        body.addWidget(rule)
        body.addWidget(label(tr("Versions locales", "Local versions"), "title", 1.1))
        actions = QHBoxLayout()
        self.restore_btn = QPushButton(tr("Restaurer…", "Restore…"))
        self.archive_btn = QPushButton(tr("Archiver…", "Archive…"))
        self.extract_btn = QPushButton(tr("Importer un ZIP…", "Import ZIP…"))
        for btn, action in ((self.restore_btn, "restore"), (self.archive_btn, "archive"),
                            (self.extract_btn, "import")):
            btn.clicked.connect(partial(self.start, action))
            actions.addWidget(btn)
        body.addLayout(actions)
        self.status = label(tr("Choisissez un dossier pour commencer.", "Choose a project folder to start."), "status")
        self.status.setAccessibleName(tr("État de l’opération", "Operation status"))
        body.addWidget(self.status)
        self.open_btn = QPushButton(tr("Ouvrir le dossier du résultat", "Open result folder"))
        self.open_btn.clicked.connect(self.open_output)
        self.open_btn.hide()
        body.addWidget(self.open_btn)
        body.addStretch(1)
        self.buttons = (self.project_btn, self.save_btn, self.demo_btn, self.restore_btn, self.archive_btn,
                        self.extract_btn, self.open_btn)
        self.open_shortcut = QShortcut(QKeySequence.Open, self, self.select_project)
        screen = self.screen().availableGeometry()
        self.resize(min(640, screen.width() - 40), min(main.sizeHint().height() + 58, screen.height() - 52))
        self.project_btn.setFocus()

    def select_project(self):
        if self.task:
            return
        chosen = QFileDialog.getExistingDirectory(self, self.project_btn.accessibleName(), self.project_dir or "")
        if chosen:
            self.project_dir = chosen
            self.project_path.setText(chosen)
            self.project_path.setToolTip(chosen)
            self.output_dir = None
            self.open_btn.hide()
            self.status.setText(tr("Projet sélectionné. Les exportations restent sur cet appareil.",
                                   "Project selected. Exports stay on this device."))
            self.save_btn.setFocus()

    def try_demo(self):
        if self.task:
            return
        try:
            root = create_demo()
        except (OSError, ValueError) as error:
            self.show_error_dialog(tr("Essai impossible", "Cannot create demo"), str(error))
            return
        self.project_dir = str(root)
        self.project_path.setText(str(root))
        self.project_path.setToolTip(str(root))
        self.save_version()

    def choose_project(self):
        if not self.project_dir:
            self.select_project()
        return Path(self.project_dir) if self.project_dir else None

    def show_error_dialog(self, title, message):
        self.status.setText(title)
        box = QMessageBox(QMessageBox.Critical, title, "", QMessageBox.Ok, self)
        box.setTextFormat(Qt.PlainText)
        box.setText(message)
        box.exec_()

    def open_output(self):
        folder = self.output_dir
        if not folder or not folder.is_dir() or not QDesktopServices.openUrl(QUrl.fromLocalFile(str(folder))):
            self.show_error_dialog(tr("Ouverture impossible", "Could not open folder"), str(folder))

    def show_success_dialog(self, title, message, details=None):
        # Keep the result available, including for keyboard users, without a modal.
        self.status.setText(message)
        self.output_dir = Path(details)
        self.open_btn.setToolTip(str(self.output_dir))
        self.open_btn.setAccessibleDescription(message)
        self.open_btn.show()
        self.open_btn.setFocus()
        QTimer.singleShot(0, self.reveal_output)

    def reveal_output(self):
        self.centralWidget().ensureWidgetVisible(self.open_btn)

    def get_versions_list(self):
        store = project_store(self.project_dir)
        versions = []
        for folder in store.iterdir():
            try:
                version_source(self.project_dir, folder.name)
                versions.append(folder.name)
            except ValueError:
                continue
        return sorted(versions, reverse=True)

    def save_version(self):
        self.start("save")

    def start(self, action, checked=False):
        if self.task:
            return
        root = self.choose_project()
        if root is None:
            return
        try:
            job = self.prepare(action, root)
        except (OSError, ValueError) as error:
            self.show_error_dialog(tr("Dossier inaccessible", "Cannot read project folder"), str(error))
            return
        if not job:
            return
        self.output_dir = None
        self.open_btn.hide()
        for button in self.buttons:
            button.setEnabled(False)
        self.status.setText(tr("Traitement en cours…", "Working…"))
        self.task = Task(job, self)
        self.task.finished.connect(partial(self.complete, action, root))
        self.task.start()

    def prepare(self, action, root):
        if action == "save":
            return partial(export_project, root)
        if action == "import":
            file, _ = QFileDialog.getOpenFileName(self, tr("Importer une version", "Import version"),
                                                  str(root), "ZIP (*.zip *.ZIP)")
            return partial(import_version, root, file) if file else None
        versions = self.get_versions_list()
        if not versions:
            self.status.setText(tr("Aucune version disponible. Exportez les sources ou importez un ZIP.",
                                   "No versions yet. Export the sources or import a ZIP file."))
            return None
        restoring = action == "restore"
        title = tr("Restaurer", "Restore") if restoring else tr("Archiver", "Archive")
        version = VersionSelectionDialog(versions, title, self).get_selected_version()
        if not version:
            return None
        if restoring:
            prompt = tr("Remplacer les fichiers correspondants dans ce dossier ?",
                        "Overwrite matching source files in this folder?")
        else:
            prompt = tr("Remplacer cette version locale par une archive ZIP vérifiée ?",
                        "Replace this local version with a verified ZIP archive?")
        answer = QMessageBox.question(self, title, f"{prompt}\n{root}\n\n{version}",
                                      QMessageBox.Yes | QMessageBox.No, QMessageBox.No)
        if answer == QMessageBox.Yes:
            return partial(restore_project if restoring else archive_version, root, version)
        return None

    def complete(self, action, root):
        task, self.task = self.task, None
        task.deleteLater()
        for button in self.buttons:
            button.setEnabled(True)
        if task.error:
            self.show_error_dialog(tr("Opération interrompue", "Operation stopped"), str(task.error))
            return
        result = task.result
        if action == "save":
            count = result["files"]
            if count == 0:
                message = tr("Aucun fichier compatible. L’export est vide.", "No supported files. The export is empty.")
            else:
                plural = "s" if count != 1 else ""
                message = tr(f"Export terminé · {count} fichier{plural} dans concat.txt et sources.zip.",
                             f"Export complete · {count} file{plural} in concat.txt and sources.zip.")
            directory = result["version_folder"]
        elif action == "restore":
            message, directory = tr("Version restaurée.", "Version restored."), root
        elif action == "archive":
            message, directory = tr("Archive ZIP vérifiée.", "ZIP archive verified."), result.parent
        else:
            message = tr("Version importée. Utilisez Restaurer pour l’appliquer.",
                         "Version imported. Choose Restore to apply it.")
            directory = result["extract_folder"]
        self.show_success_dialog("ConcatCode", message, directory)

    def closeEvent(self, event):
        if self.task:
            self.status.setText(tr("Attendez la fin de l’opération avant de fermer.",
                                   "Wait for the operation to finish before closing."))
            event.ignore()
        else:
            super().closeEvent(event)

    # Synchronous entry points used by local integrations.
    def perform_restore(self, version):
        return restore_project(self.project_dir, version)

    def perform_archive(self, version):
        return archive_version(self.project_dir, version)

    def perform_extract(self, zip_file):
        return import_version(self.project_dir, zip_file)


def launch():
    app = QApplication(sys.argv)
    app.setApplicationName("ConcatCode")
    window = VersionManagerApp()
    window.show()
    return app.exec_()


if __name__ == "__main__":
    sys.exit(launch())
