import sys
import os
from pathlib import Path
from concat_core import export_project, restore_project, archive_version, import_version, project_store, version_source

# The documented command-line export works without Qt.
if __name__ == "__main__" and len(sys.argv) > 1:
    from concat_core import main
    main()
    sys.exit(0)

from PyQt5.QtWidgets import (
    QApplication, QMainWindow, QPushButton, QLabel, QComboBox,
    QMessageBox, QFileDialog, QWidget, QVBoxLayout, QDialog,
    QDialogButtonBox, QLineEdit
)
from PyQt5.QtCore import Qt


class SelectionCancelled(Exception):
    pass

class VersionSelectionDialog(QDialog):
    """
    A custom dialog for selecting a version from a list.
    """

    def __init__(self, versions, action_name, parent=None):
        super().__init__(parent)
        self.setWindowTitle(f"{action_name} a Version")
        self.setModal(True)
        self.selected_version = None
        self.init_ui(versions, action_name)

    def init_ui(self, versions, action_name):
        layout = QVBoxLayout()

        label = QLabel(f"Please select a version to {action_name.lower()}:")
        layout.addWidget(label)

        self.combo = QComboBox()
        self.combo.addItems(versions)
        layout.addWidget(self.combo)

        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

        self.setLayout(layout)

    def get_selected_version(self):
        if self.exec_() == QDialog.Accepted:
            return self.combo.currentText()
        return None

class VersionManagerApp(QMainWindow):
    """
    A GUI application for managing project versions.
    Allows users to save, restore, archive, and extract versions of their project.
    """

    def __init__(self):
        super().__init__()
        self.project_dir = None
        self.init_ui()

    def select_project(self):
        chosen = QFileDialog.getExistingDirectory(self, "Choose project directory", self.project_dir or "")
        if chosen:
            self.project_dir = chosen
            self.project_path.setText(chosen)
            self.project_path.setToolTip(chosen)

    def choose_project(self):
        if not self.project_dir:
            self.select_project()
        if not self.project_dir:
            raise SelectionCancelled()
        return Path(self.project_dir)

    def init_ui(self):
        """
        Initialize the user interface components.
        """
        # Set the window title and size
        self.setWindowTitle('ConcatCode')
        self.resize(510, 435)

        # General style using QSS (similar to CSS)
        self.setStyleSheet("""
            QMainWindow {
                background-color: #0b2427;
            }
            QPushButton {
                background-color: #26595b;
                border: 2px solid transparent;
                color: white;
                padding: 10px;
                border-radius: 5px;
                font-size: 14px;
            }
            QPushButton:focus {
                border-color: #a4ead1;
            }
            QPushButton:hover {
                background-color: #243949;
            }
            QLabel {
                color: white;
                font-size: 18px;
                padding: 5px;
            }
            QComboBox {
                background-color: #ffffff;
                color: #000000;
                padding: 5px;
                font-size: 14px;
            }
        """)

        # Create a vertical layout for the interface elements
        self.main_widget = QWidget()
        self.setCentralWidget(self.main_widget)
        self.layout = QVBoxLayout()
        self.main_widget.setLayout(self.layout)

        # Add a title label
        self.title_label = QLabel('ConcatCode', self)
        self.title_label.setAlignment(Qt.AlignCenter)
        self.layout.addWidget(self.title_label)

        self.project_btn = QPushButton("Choose &project…", self)
        self.project_btn.clicked.connect(self.select_project)
        self.layout.addWidget(self.project_btn)
        self.project_path = QLineEdit(self)
        self.project_path.setReadOnly(True)
        self.project_path.setAccessibleName("Current project folder")
        self.project_path.setPlaceholderText("Select a folder to manage its source files")
        self.project_path.setStyleSheet("background: #f9f8f3; color: #0b2427; padding: 6px;")
        self.layout.addWidget(self.project_path)

        self.save_btn = QPushButton('Save Version', self)
        self.save_btn.clicked.connect(self.save_version)
        self.layout.addWidget(self.save_btn)

        self.restore_btn = QPushButton('Restore Version', self)
        self.restore_btn.clicked.connect(self.restore_version)
        self.layout.addWidget(self.restore_btn)

        self.archive_btn = QPushButton('Archive Version', self)
        self.archive_btn.clicked.connect(self.archive_version)
        self.layout.addWidget(self.archive_btn)

        self.extract_btn = QPushButton('Extract Version from ZIP', self)
        self.extract_btn.clicked.connect(self.extract_version)
        self.layout.addWidget(self.extract_btn)

    def show_error_dialog(self, title, message):
        # Do not persist project paths or errors in an unrelated working directory.
        box = QMessageBox(QMessageBox.Critical, title, "", QMessageBox.Ok, self)
        box.setTextFormat(Qt.PlainText)
        box.setText(message)
        box.exec_()

    def show_success_dialog(self, title, message, details=None):
        """
        Utility method to show a success dialog with optional details.

        Parameters:
            title (str): The title of the success dialog.
            message (str): The main success message.
            details (str, optional): Additional details to display.
        """
        # Create an information message box
        msg_box = QMessageBox(self)
        msg_box.setIcon(QMessageBox.Information)
        msg_box.setWindowTitle(title)
        msg_box.setTextFormat(Qt.PlainText)
        msg_box.setText(message)

        if details:
            msg_box.setDetailedText(details)

        msg_box.addButton('OK', QMessageBox.AcceptRole)
        msg_box.exec_()

    def save_version(self):
        """
        Function to save a new version of the project.
        """
        try:
            version_info = self.concat_files_to_txt()
            success_message = f"Exported {version_info['files']} source files. Review the export before sharing."
            details = (
                f"Version: {version_info['version']}\n"
                f"Date: {version_info['datetime']}\n"
                f"Version Folder: {version_info['version_folder']}\n"
                f"Backup ZIP: {version_info['zip_file']}"
            )
            self.show_success_dialog('Success', success_message, details)
        except SelectionCancelled:
            return
        except Exception as e:
            self.show_error_dialog(
                title='Save Error',
                message=f'An error occurred while saving the version:\n{str(e)}'
            )

    def restore_version(self):
        """
        Function to restore a previously saved version.
        """
        try:
            versions = self.get_versions_list()
            if not versions:
                QMessageBox.warning(self, 'No Versions', 'No versions available for restoration.')
                return

            dialog = VersionSelectionDialog(versions, "Restore", self)
            selected_version = dialog.get_selected_version()
            if selected_version:
                answer = QMessageBox.question(
                    self, 'Confirm restore',
                    f'Overwrite matching source files in this folder?\n{self.project_dir}\n\nVersion: {selected_version}',
                    QMessageBox.Yes | QMessageBox.No, QMessageBox.No
                )
                if answer != QMessageBox.Yes:
                    return
                self.perform_restore(selected_version)
                success_message = f'Version {selected_version} restored successfully.'
                details = f"Version: {selected_version}\nRestored to project directory."
                self.show_success_dialog('Success', success_message, details)
        except SelectionCancelled:
            return
        except Exception as e:
            self.show_error_dialog(
                title='Restore Error',
                message=f'An error occurred while restoring the version:\n{str(e)}'
            )

    def archive_version(self):
        """
        Function to archive a saved version.
        """
        try:
            versions = self.get_versions_list()
            if not versions:
                QMessageBox.warning(self, 'No Versions', 'No versions available for archiving.')
                return

            dialog = VersionSelectionDialog(versions, "Archive", self)
            selected_version = dialog.get_selected_version()
            if selected_version:
                self.perform_archive(selected_version)
                success_message = f'Version {selected_version} archived successfully.'
                details = f"Version: {selected_version}\nArchived to 'Archived_Versions' folder."
                self.show_success_dialog('Success', success_message, details)
        except SelectionCancelled:
            return
        except Exception as e:
            self.show_error_dialog(
                title='Archive Error',
                message=f'An error occurred while archiving the version:\n{str(e)}'
            )

    def extract_version(self):
        """
        Function to extract a version from a ZIP file.
        """
        try:
            zip_file, _ = QFileDialog.getOpenFileName(self, 'Choose a ZIP file', '', 'ZIP Files (*.zip)')
            if zip_file:
                extract_info = self.perform_extract(zip_file)
                success_message = 'Files extracted successfully.'
                details = (
                    f"ZIP File: {zip_file}\n"
                    f"Extracted to: {extract_info['extract_folder']}"
                )
                self.show_success_dialog('Success', success_message, details)
        except SelectionCancelled:
            return
        except Exception as e:
            self.show_error_dialog(
                title='Extract Error',
                message=f'An error occurred while extracting the version from ZIP:\n{str(e)}'
            )

    def get_versions_list(self):
        """
        Function to get a list of available versions.

        Returns:
            list: A list of version folder names.
        """
        script_dir = project_store(self.choose_project())
        if not script_dir.is_dir():
            return []
        versions = []
        for folder in os.listdir(script_dir):
            try:
                version_source(self.project_dir,folder)
                versions.append(folder)
            except ValueError:
                continue
        return sorted(versions, reverse=True)

    def concat_files_to_txt(self):
        """
        Function to concatenate code files into a single text file.
        Saves the concatenated file and a backup ZIP of the project.

        Returns:
            dict: Information about the saved version.
        """
        return export_project(self.choose_project())

    def perform_restore(self, version):
        """
        Function to restore a version.

        Parameters:
            version (str): The name of the version folder to restore.
        """
        restore_project(self.choose_project(), version)

    def perform_archive(self, version):
        """
        Function to archive a version.

        Parameters:
            version (str): The name of the version folder to archive.
        """
        return archive_version(self.choose_project(), version)

    def perform_extract(self, zip_file):
        """
        Function to extract a version from a ZIP file.

        Parameters:
            zip_file (str): The path to the ZIP file to extract.

        Returns:
            dict: Information about the extraction.
        """
        return import_version(self.choose_project(), zip_file)

if __name__ == '__main__':
    app = QApplication(sys.argv)
    window = VersionManagerApp()
    window.show()
    sys.exit(app.exec_())
