import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
import zipfile
from concat_core import export_project, restore_project, extract_archive

class ExportTests(unittest.TestCase):
    def test_roundtrip(self):
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp)
            for name,text in {'a/main.py':'print(1)','b/main.py':'print(2)','.env':'TOKEN=private','node_modules/lib.js':'excluded','.git/config':'excluded','secrets.py':'excluded'}.items():
                file=root/name
                file.parent.mkdir(parents=True,exist_ok=True)
                file.write_text(text)
            (root/'link.py').symlink_to(root/'secrets.py')
            info=export_project(root)
            self.assertEqual(info['files'],2)
            with zipfile.ZipFile(info['zip_file']) as archive:
                self.assertEqual(set(archive.namelist()),{'a/main.py','b/main.py'})
            (root/'a/main.py').write_text('changed')
            restore_project(root,Path(info['version_folder']).name)
            self.assertEqual((root/'a/main.py').read_text(),'print(1)')
            self.assertEqual((root/'b/main.py').read_text(),'print(2)')
            self.assertEqual(export_project(root)['files'],2)
    def test_cli_without_qt(self):
        with tempfile.TemporaryDirectory() as temp:
            (Path(temp)/'sample.py').write_text('print("bonjour")')
            result=subprocess.run([sys.executable,'Concatcode.py',temp],capture_output=True,text=True,check=True)
            self.assertEqual(json.loads(result.stdout)['files'],1)
    def test_zip_traversal(self):
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp)
            with zipfile.ZipFile(root/'bad.zip','w') as archive:
                archive.writestr('../outside.txt','bad')
            with self.assertRaises(ValueError):
                extract_archive(root/'bad.zip',root/'extracted')
            self.assertFalse((root/'outside.txt').exists())
    def test_restore_symlink(self):
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp)
            (root/'a.py').write_text('ok')
            info=export_project(root)
            (root/'a.py').unlink()
            (root/'a.py').symlink_to(root/'b.py')
            with self.assertRaises(ValueError):
                restore_project(root,Path(info['version_folder']).name)

if __name__=='__main__': unittest.main()

class StorageTests(unittest.TestCase):
    def test_symbolic_storage_and_fifo(self):
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp)
            (root/'outside').mkdir()
            (root/'.concatcode').symlink_to(root/'outside',target_is_directory=True)
            with self.assertRaises(ValueError): export_project(root)
            (root/'.concatcode').unlink()
            import os
            os.mkfifo(root/'pipe.py')
            self.assertEqual(export_project(root)['files'],0)
    def test_source_link_and_extraction_parent(self):
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp)
            (root/'a.py').write_text('ok')
            info=export_project(root)
            source=Path(info['version_folder'])/'Source'
            import shutil
            shutil.rmtree(source)
            source.symlink_to(root,target_is_directory=True)
            with self.assertRaises(ValueError): restore_project(root,source.parent.name)
            (root/'link').symlink_to(root,target_is_directory=True)
            with self.assertRaises(ValueError): extract_archive(info['zip_file'],root/'link'/'output')
    def test_import_sources(self):
        from concat_core import import_version
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp)
            (root/'a.py').write_text('ok')
            info=export_project(root)
            imported=import_version(root,info['zip_file'])
            (root/'a.py').write_text('changed')
            restore_project(root,Path(imported['extract_folder']).name)
            self.assertEqual((root/'a.py').read_text(),'ok')
