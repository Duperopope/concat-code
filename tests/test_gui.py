import os
os.environ['QT_QPA_PLATFORM']='offscreen'
import tempfile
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
    from PyQt5.QtCore import Qt
    from PyQt5.QtTest import QTest
    from PyQt5.QtWidgets import QApplication, QMessageBox
    from Concatcode import VersionManagerApp

@unittest.skipIf(QApplication is None,'Optional PyQt5 unavailable')
class GuiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app=QApplication.instance() or QApplication([])
    def test_graphical_cycle(self):
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp)
            (root/'app.py').write_text('original')
            window=VersionManagerApp()
            with patch('Concatcode.QFileDialog.getExistingDirectory',return_value=temp), patch.object(window,'show_success_dialog') as success:
                window.save_btn.click()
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
                success.assert_called_once()
            self.assertFalse((Path(first) / ".concatcode").exists())
            version = window.get_versions_list()[0]
            (Path(second) / "app.py").write_text("changed")
            with patch("Concatcode.VersionSelectionDialog.get_selected_version", return_value=version), \
                    patch.object(QMessageBox, "question", return_value=QMessageBox.No) as confirm:
                window.restore_btn.click()
            self.assertIn(second, confirm.call_args.args[2])
            self.assertEqual((Path(second) / "app.py").read_text(), "changed")
