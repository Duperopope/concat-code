import os
os.environ['QT_QPA_PLATFORM']='offscreen'
import tempfile
import time
from pathlib import Path
import unittest
from unittest.mock import patch
try:
    import PyQt5
except ModuleNotFoundError as error:
    if error.name != "PyQt5":
        raise
    QApplication = None
else:
    from PyQt5.QtCore import Qt, QLocale
    from PyQt5.QtTest import QTest
    from PyQt5.QtWidgets import QApplication, QMessageBox
    from Concatcode import VersionManagerApp

@unittest.skipIf(QApplication is None,'Optional PyQt5 unavailable')
class GuiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app=QApplication.instance() or QApplication([])
    def wait_until_idle(self, window):
        deadline = time.monotonic() + 10
        while window.task and time.monotonic() < deadline:
            QTest.qWait(15)
        self.assertIsNone(window.task, "Background operation did not finish")
        self.assertTrue(window.save_btn.isEnabled())

    def test_graphical_cycle(self):
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp)
            (root/'app.py').write_text('original')
            window=VersionManagerApp()
            with patch('Concatcode.QFileDialog.getExistingDirectory',return_value=temp), patch.object(window,'show_success_dialog') as success:
                window.save_btn.click()
                self.wait_until_idle(window)
                success.assert_called_once()
            version=window.get_versions_list()[0]
            archive=window.perform_archive(version)
            self.assertEqual(window.get_versions_list(),[])
            window.perform_extract(str(archive))
            (root/'app.py').write_text('changed')
            window.perform_restore(window.get_versions_list()[0])
            self.assertEqual((root/'app.py').read_text(),'original')
            window.show()
            self.app.processEvents()
            if os.environ.get('CONCAT_SCREENSHOT'):
                window.grab().save(os.environ['CONCAT_SCREENSHOT'])
            window.close()
    def test_cancel(self):
        window=VersionManagerApp()
        with patch('Concatcode.QFileDialog.getExistingDirectory',return_value=''), patch.object(window,'show_error_dialog') as error, patch.object(window,'show_success_dialog') as success:
            window.save_btn.click()
            error.assert_not_called()
            success.assert_not_called()
        window.close()

    def test_change_project_by_keyboard_and_cancel(self):
        with tempfile.TemporaryDirectory() as first, tempfile.TemporaryDirectory() as second:
            window = VersionManagerApp()
            self.addCleanup(window.close)
            window.show()
            self.app.processEvents()
            with patch('Concatcode.QFileDialog.getExistingDirectory', side_effect=[first, '', second]):
                for expected in [first, first, second]:
                    window.project_btn.setFocus()
                    QTest.keyClick(window.project_btn, Qt.Key_Space)
                    self.assertEqual(window.project_path.text(), expected)
                    self.assertEqual(window.choose_project(), Path(expected))
            (Path(second) / "app.py").write_text("original")
            with patch.object(window, 'show_success_dialog') as success:
                window.save_btn.click()
                self.wait_until_idle(window)
                success.assert_called_once()
            self.assertFalse((Path(first) / ".concatcode").exists())
            version = window.get_versions_list()[0]
            (Path(second) / "app.py").write_text("changed")
            with patch("Concatcode.VersionSelectionDialog.get_selected_version", return_value=version), \
                    patch.object(QMessageBox, "question", return_value=QMessageBox.No) as confirm:
                window.restore_btn.click()
            self.assertIn(second, confirm.call_args.args[2])
            self.assertEqual((Path(second) / "app.py").read_text(), "changed")

    def test_accessible_export_and_restore(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "projet démo"
            path.mkdir()
            (path / "app.py").write_text("first")
            window = VersionManagerApp()
            self.addCleanup(window.close)
            window.show()
            self.app.processEvents()
            with patch('Concatcode.QFileDialog.getExistingDirectory', return_value=str(path)):
                QTest.keyClick(window, Qt.Key_O, Qt.ControlModifier)
                self.app.processEvents()
                self.assertEqual(window.project_dir, str(path))
            self.assertTrue(window.save_btn.hasFocus())
            QTest.keyClick(window.save_btn, Qt.Key_Space)
            self.assertFalse(window.archive_btn.isEnabled())
            self.assertFalse(window.close())
            self.wait_until_idle(window)
            self.assertTrue(window.open_btn.hasFocus())
            self.assertTrue((window.output_dir/"concat.txt").is_file())
            with patch("Concatcode.QDesktopServices.openUrl", return_value=True) as opened:
                window.open_btn.click()
                self.assertEqual(Path(opened.call_args.args[0].toLocalFile()), window.output_dir)
            version = window.get_versions_list()[0]
            (path / "app.py").write_text("second")
            with patch('Concatcode.VersionSelectionDialog.get_selected_version', return_value=version), \
                    patch.object(QMessageBox, 'question', return_value=QMessageBox.Yes):
                window.restore_btn.click()
                self.wait_until_idle(window)
                self.assertEqual((path / "app.py").read_text(), "first")
                window.archive_btn.click()
                self.wait_until_idle(window)
            self.assertFalse(window.get_versions_list())
            archive = next(window.output_dir.glob("*.zip"))
            with patch("Concatcode.QFileDialog.getOpenFileName", return_value=(str(archive), "")):
                window.extract_btn.click()
                self.wait_until_idle(window)
            self.assertEqual(len(window.get_versions_list()), 1)
            self.assertTrue((window.output_dir/"Source"/"app.py").exists())

    def test_failed_export_recovers_and_hides_previous_result(self):
        with tempfile.TemporaryDirectory() as temp:
            window = VersionManagerApp()
            self.addCleanup(window.close)
            window.project_dir = temp
            with patch("Concatcode.export_project", side_effect=OSError("test failure")), \
                    patch.object(window, "show_error_dialog") as error:
                window.save_btn.click()
                self.wait_until_idle(window)
                error.assert_called_once()
                self.assertIsNone(window.output_dir)
                self.assertTrue(window.project_btn.isEnabled())

    def test_language_and_small_layout(self):
        locale = QLocale()
        self.addCleanup(QLocale.setDefault, locale)
        for language, caption in (("fr_FR", "Exporter les sources"), ("en_US", "Export sources")):
            QLocale.setDefault(QLocale(language))
            window = VersionManagerApp()
            window.resize(520, 530)
            window.show()
            self.app.processEvents()
            self.assertEqual(window.save_btn.text(), caption)
            for button in window.buttons[:-1]:
                self.assertTrue(button.text())
                self.assertGreaterEqual(button.width(), button.fontMetrics().horizontalAdvance(button.text()))
                self.assertGreaterEqual(button.height(), 32)
            window.close()

    def test_sample_button_ignores_selected_project(self):
        with tempfile.TemporaryDirectory() as personal, tempfile.TemporaryDirectory() as temp:
            from concat_core import DEMO_FILES
            root=Path(temp)/'sample'
            root.mkdir()
            for name, content in DEMO_FILES.items():
                target=root/name
                target.parent.mkdir(parents=True,exist_ok=True)
                target.write_text(content,encoding='utf-8')
            untouched=Path(personal)/'private.py'
            untouched.write_text('must stay private')
            window=VersionManagerApp()
            self.addCleanup(window.close)
            window.project_dir=personal
            window.show()
            self.app.processEvents()
            with patch('Concatcode.create_demo',return_value=root):
                window.demo_btn.setFocus()
                QTest.keyClick(window.demo_btn,Qt.Key_Space)
                self.wait_until_idle(window)
            self.assertEqual(window.project_dir,str(root))
            self.assertEqual(untouched.read_text(),'must stay private')
            self.assertFalse((Path(personal)/'.concatcode').exists())
            self.assertTrue((window.output_dir/'concat.txt').is_file())
            self.assertNotIn('must stay private',(window.output_dir/'concat.txt').read_text())
