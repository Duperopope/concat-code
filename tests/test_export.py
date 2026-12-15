import json
import os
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
            if os.name != 'nt':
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
    @unittest.skipIf(os.name == 'nt', 'POSIX links/FIFO require separate Windows privilege setup')
    def test_restore_symlink(self):
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp)
            (root/'a.py').write_text('ok')
            info=export_project(root)
            (root/'a.py').unlink()
            (root/'a.py').symlink_to(root/'b.py')
            with self.assertRaises(ValueError):
                restore_project(root,Path(info['version_folder']).name)


class StorageTests(unittest.TestCase):
    @unittest.skipIf(os.name == 'nt', 'POSIX links/FIFO require separate Windows privilege setup')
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
    @unittest.skipIf(os.name == 'nt', 'POSIX links/FIFO require separate Windows privilege setup')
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

class ArchiveIdentityTests(unittest.TestCase):
    def test_real_source_directory_roundtrip(self):
        from concat_core import import_version
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp)
            (root/'Source').mkdir()
            (root/'Source'/'inner.py').write_text('inner')
            (root/'outer.py').write_text('outer')
            exported=export_project(root)
            imported=import_version(root,exported['zip_file'])
            copy=Path(imported['extract_folder'])/'Source'
            self.assertEqual((copy/'Source'/'inner.py').read_text(),'inner')
            self.assertEqual((copy/'outer.py').read_text(),'outer')
            self.assertFalse((copy/'inner.py').exists())
    def test_empty_version_preserves_artifacts(self):
        from concat_core import import_version, archive_version
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp)
            exported=export_project(root)
            folder=Path(exported['version_folder'])
            originals={p.name:p.read_bytes() for p in folder.iterdir() if p.is_file()}
            archive=archive_version(root,folder.name)
            self.assertFalse(folder.exists())
            imported=Path(import_version(root,archive)['extract_folder'])
            self.assertTrue((imported/'Source').is_dir())
            for name,data in originals.items(): self.assertEqual((imported/name).read_bytes(),data)
            restore_project(root,imported.name)
    def test_legacy_sources_with_source_directory(self):
        from concat_core import import_version
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp)
            with zipfile.ZipFile(root/'sources.zip','w') as archive:
                archive.writestr('Source/a.py','a')
                archive.writestr('b.py','b')
            imported=Path(import_version(root,root/'sources.zip')['extract_folder'])
            self.assertEqual((imported/'Source/Source/a.py').read_text(),'a')
            self.assertEqual((imported/'Source/b.py').read_text(),'b')
    @unittest.skipIf(os.name == 'nt', 'POSIX links/FIFO require separate Windows privilege setup')
    def test_archive_preserves_original_on_doubt(self):
        from concat_core import archive_version
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp)
            exported=export_project(root)
            folder=Path(exported['version_folder'])
            (folder/'unexpected').symlink_to(root)
            with self.assertRaises(ValueError): archive_version(root,folder.name)
            self.assertTrue(folder.is_dir())

    def test_incomplete_scan_keeps_the_saved_version(self):
        from unittest.mock import patch
        from concat_core import archive_version
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / "main.py").write_text("print(1)")
            folder = Path(export_project(root)["version_folder"])
            def unreadable(path, onerror):
                onerror(PermissionError("directory unreadable"))
            with patch("concat_core.os.walk", side_effect=unreadable):
                with self.assertRaises(PermissionError):
                    archive_version(root, folder.name)
            self.assertEqual((folder / "Source/main.py").read_text(), "print(1)")

if __name__ == "__main__":
    unittest.main()

class RecoveryTests(unittest.TestCase):
    def test_conflict_preflight(self):
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp)
            (root/'a.py').write_text('saved')
            (root/'z.py').write_text('saved')
            info=export_project(root)
            (root/'a.py').write_text('current')
            (root/'z.py').unlink()
            (root/'z.py').mkdir()
            with self.assertRaises(ValueError): restore_project(root,Path(info['version_folder']).name)
            self.assertEqual((root/'a.py').read_text(),'current')
    def test_partial_replace_rolls_back(self):
        from unittest.mock import patch
        import os
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp)
            for name in ['a.py','b.py']: (root/name).write_text('saved')
            info=export_project(root)
            for name in ['a.py','b.py']: (root/name).write_text('current')
            real_replace=os.replace
            def fail_second(source,target):
                if Path(source).name=='new_1': raise OSError('synthetic disk failure')
                return real_replace(source,target)
            with patch('concat_core.os.replace',side_effect=fail_second), self.assertRaises(OSError):
                restore_project(root,Path(info['version_folder']).name)
            for name in ['a.py','b.py']: self.assertEqual((root/name).read_text(),'current')
    def test_portable_archive_conflicts(self):
        for names in [('a.py','A.py'),('CON.txt',),('a','a/b.py'),('a./b.py',),('a\\b.py',)]:
            with self.subTest(names=names), tempfile.TemporaryDirectory() as temp:
                root=Path(temp)
                with zipfile.ZipFile(root/'bad.zip','w') as archive:
                    for name in names: archive.writestr(name,'text')
                with self.assertRaises(ValueError): extract_archive(root/'bad.zip',root/'out')
                self.assertFalse((root/'out').exists())
