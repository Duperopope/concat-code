"""Build from an explicit clean source selection; never touch historical build/dist."""
from pathlib import Path
import argparse
import shutil
import subprocess
import sys
import tempfile
import zipapp

ROOT = Path(__file__).resolve().parents[1]

def build(output):
    output = Path(output).absolute()
    if output.exists():
        raise ValueError('Choose a new output directory; existing outputs are preserved')
    with tempfile.TemporaryDirectory(prefix='concatcode-build-') as temporary:
        workspace = Path(temporary)
        source = workspace/'source'
        source.mkdir()
        for name in ('concat_core.py','Concatcode.py','LICENSE','README.md','pyproject.toml'):
            shutil.copyfile(ROOT/name, source/name)
        wheel_dir = workspace/'wheels'
        subprocess.run([sys.executable,'-m','pip','wheel','--no-deps','--wheel-dir',str(wheel_dir),str(source)],check=True)
        application = workspace/'application'
        application.mkdir()
        for name in ('concat_core.py','Concatcode.py','LICENSE'):
            shutil.copyfile(source/name, application/name)
        (application/'__main__.py').write_text("import runpy\nrunpy.run_module('Concatcode', run_name='__main__')\n",encoding='utf-8')
        zipapp.create_archive(application,workspace/'ConcatCode.pyz',interpreter='/usr/bin/env python3',compressed=True)
        output.mkdir(parents=True,exist_ok=False)
        for artifact in [*wheel_dir.glob('*.whl'),workspace/'ConcatCode.pyz']:
            shutil.copyfile(artifact,output/artifact.name)
    return sorted(output.iterdir())

if __name__ == '__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',type=Path,required=True)
    for artifact in build(parser.parse_args().output):
        print(artifact)
