import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
import zipfile
from unittest.mock import patch

from concat_core import DEMO_FILES, create_demo, export_project

ROOT = Path(__file__).resolve().parents[1]

class DemoTests(unittest.TestCase):
    def test_isolated_repeatable_demo_and_exact_export(self):
        with tempfile.TemporaryDirectory() as temporary:
            parent = Path(temporary)
            personal = parent/'existing.py'
            personal.write_text('leave me unchanged',encoding='utf-8')
            original = tempfile.mkdtemp
            with patch('concat_core.tempfile.mkdtemp',side_effect=lambda **kw: original(dir=parent,**kw)):
                first, second = create_demo(), create_demo()
            self.assertNotEqual(first, second)
            result = export_project(first)
            self.assertEqual(result['files'],3)
            self.assertEqual(personal.read_text(encoding='utf-8'),'leave me unchanged')
            with zipfile.ZipFile(Path(result['version_folder'])/'sources.zip') as archive:
                self.assertEqual(sorted(archive.namelist()),sorted(DEMO_FILES))
                for name, content in DEMO_FILES.items():
                    self.assertEqual(archive.read(name).decode('utf-8'),content)
            self.assertIn('Bonjour',(Path(result['version_folder'])/'concat.txt').read_text(encoding='utf-8'))

    def test_cli_demo_and_conflicting_arguments(self):
        with tempfile.TemporaryDirectory() as temporary:
            command=[sys.executable,'-S',str(ROOT/'Concatcode.py')]
            result=subprocess.run([*command,'--demo'],cwd=temporary,check=True,capture_output=True,text=True)
            data=json.loads(result.stdout)
            self.addCleanup(shutil.rmtree,data['demo_directory'])
            self.assertEqual(data['files'],3)
            self.assertEqual(sorted(data['expected_files']),sorted(DEMO_FILES))
            self.assertEqual(list(Path(temporary).iterdir()),[])
            conflict=subprocess.run([*command,'--demo',temporary],capture_output=True,text=True)
            self.assertEqual(conflict.returncode,2)
