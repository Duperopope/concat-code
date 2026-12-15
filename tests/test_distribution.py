"""Release installation check, explicitly enabled because building uses pip."""
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
import zipfile

ROOT=Path(__file__).resolve().parents[1]

@unittest.skipUnless(os.environ.get('CONCAT_TEST_DISTRIBUTION') == '1', 'Run release check with CONCAT_TEST_DISTRIBUTION=1')
class DistributionTests(unittest.TestCase):
    def test_clean_install_and_zipapp(self):
        with tempfile.TemporaryDirectory() as temporary:
            root=Path(temporary)
            output=root/'release'
            subprocess.run([sys.executable,str(ROOT/'tools/build_release.py'),'--output',str(output)],check=True,cwd=root)
            wheel=next(output.glob('*.whl'))
            with zipfile.ZipFile(wheel) as archive:
                self.assertIn('concat_core.py',archive.namelist())
                self.assertFalse(any(n.startswith(('dist/','build/')) for n in archive.namelist()))
            environment=root/'venv'
            subprocess.run([sys.executable,'-m','venv',str(environment)],check=True)
            bin_dir=environment/('Scripts' if os.name=='nt' else 'bin')
            python=bin_dir/('python.exe' if os.name=='nt' else 'python')
            subprocess.run([str(python),'-m','pip','install','--no-deps',str(wheel)],check=True,cwd=root)
            project=root/'sample'
            project.mkdir()
            (project/'hello.py').write_text('print("hello")',encoding='utf-8')
            command=bin_dir/('concatcode.exe' if os.name=='nt' else 'concatcode')
            for args in ([str(command),str(project)],[str(python),'-S',str(output/'ConcatCode.pyz'),str(project)]):
                result=subprocess.run(args,check=True,cwd=root,capture_output=True,text=True)
                self.assertIn('"files": 1',result.stdout)
            self.assertEqual(len(list((project/'.concatcode').glob('version_*'))),2)
