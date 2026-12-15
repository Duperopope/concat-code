"""Local source exports. Review contents before sharing."""
from pathlib import Path
import argparse
import hashlib
import json
import os
import shutil
import tempfile
import stat
import subprocess
import zipfile
from datetime import datetime

EXTENSIONS = {'.py','.java','.c','.cpp','.h','.hpp','.cs','.js','.jsx','.ts','.tsx','.html','.css','.php','.rb','.go','.swift','.kt','.rs','.md','.sql','.sh'}
EXCLUDED = {'.git','.hg','.svn','node_modules','venv','.venv','__pycache__','build','dist','target','Archived_Versions','extracted_version','.concatcode'}

def reject_links(path):
    path = Path(path).absolute()
    if any(part.is_symlink() for part in (path, *path.parents)):
        raise ValueError('Symbolic links are not allowed in storage paths')
    return path

def project_store(project):
    store = Path(project).resolve(strict=True)/'.concatcode'
    reject_links(store)
    store.mkdir(exist_ok=True)
    return store

def version_source(project, version):
    if Path(version).name != version or not version.startswith('version_'):
        raise ValueError('Invalid version')
    folder = project_store(project)/version
    reject_links(folder/'Source')
    if not (folder/'Source').is_dir():
        raise ValueError('Version has no Source folder')
    return folder

def fail_on_read_error(error):
    # Never present an incomplete directory scan as a successful backup.
    raise error

def source_files(root):
    root = Path(root).resolve(strict=True)
    if not root.is_dir():
        raise ValueError('Project must be a directory')
    for folder, dirs, names in os.walk(root, onerror=fail_on_read_error):
        dirs[:] = sorted(d for d in dirs if d not in EXCLUDED and not d.startswith(('.', 'version_')) and not (Path(folder)/d).is_symlink())
        for name in sorted(names):
            path = Path(folder)/name
            if not stat.S_ISREG(path.lstat().st_mode) or name.startswith('.') or path.suffix.lower() not in EXTENSIONS:
                continue
            if any(word in name.lower() for word in ('secret','credential','password','private_key')):
                continue
            yield path

def export_project(project):
    root = Path(project).resolve(strict=True)
    files = list(source_files(root))
    files = exportable_git_files(root, files)
    store = project_store(root)
    version = datetime.now().strftime('%Y%m%d_%H%M%S_%f')
    folder = Path(tempfile.mkdtemp(prefix='version_'+version+'_', dir=store))
    try:
        source = folder/'Source'
        source.mkdir()
        output = folder/'concat.txt'
        archive = folder/'sources.zip'
        count = 0
        with output.open('w', encoding='utf-8') as out, zipfile.ZipFile(archive,'w',zipfile.ZIP_DEFLATED) as zipped:
            zipped.comment = b'ConcatCode:sources:1'
            for path in files:
                try:
                    data = path.read_bytes()
                    content = data.decode('utf-8')
                except UnicodeDecodeError:
                    continue
                if '\0' in content:
                    continue
                relative = path.relative_to(root)
                dest = source/relative
                dest.parent.mkdir(parents=True,exist_ok=True)
                dest.write_bytes(data)
                shutil.copymode(path, dest)
                out.write('\n// File: '+relative.as_posix()+'\n'+content+'\n')
                zipped.writestr(relative.as_posix(),data)
                count += 1
        return {'version':version,'datetime':datetime.now().isoformat(timespec='seconds'),'version_folder':str(folder),'zip_file':str(archive),'output_file':str(output),'files':count}
    except Exception:
        shutil.rmtree(folder)
        raise

def exportable_git_files(root, files):
    """Apply Git's own ignore rules only to a new export, never a saved version.

    Ignored tracked files are excluded too: a force-add must not accidentally
    disclose material the project's current ignore rules mark as private.
    Without Git we refuse repositories or applicable .gitignore files, rather
    than approximate Git's negation, nesting and global exclusion semantics.
    Ordinary directories without ignore rules keep the usual export behavior.
    """
    parents = {root, *root.parents}
    for path in files:
        parents.update(path.parents)
    has_repository = any((p / '.git').exists() for p in parents)
    has_rules = any((p / '.gitignore').exists() for p in parents)
    git = shutil.which('git')
    if not git:
        if has_repository or has_rules:
            raise ValueError('Git is required to respect project exclusions; export cancelled')
        return files
    # Environment overrides must not redirect this read-only check to another
    # repository or replace its configuration. No hooks or project scripts run.
    env = {k: v for k, v in os.environ.items() if not k.startswith('GIT_')}
    def run(*args, data=None):
        try:
            return subprocess.run([git, '-C', str(root), *args], input=data,
                                  capture_output=True, env=env, timeout=30)
        except (OSError, subprocess.TimeoutExpired) as error:
            raise ValueError('Git exclusion check failed; export cancelled') from error
    repo = run('rev-parse', '--is-inside-work-tree')
    if repo.returncode or repo.stdout.strip() != b'true':
        if has_repository or has_rules:
            raise ValueError('Cannot evaluate project exclusions outside a usable Git worktree; export cancelled')
        return files
    if not files:
        return files
    names = [os.fsencode(p.relative_to(root).as_posix()) for p in files]
    result = run('check-ignore', '--no-index', '-z', '--stdin',
                 data=b'\0'.join(names) + b'\0')
    if result.returncode not in (0, 1):
        raise ValueError('Git exclusion check failed; export cancelled')
    ignored = set(result.stdout.split(b'\0'))
    return [p for p, name in zip(files, names) if name not in ignored]

def restore_project(project, version):
    root=Path(project).resolve(strict=True)
    folder=version_source(root,version)
    copies=[]
    for path in source_files(folder/'Source'):
        target=root/path.relative_to(folder/'Source')
        if not target.resolve().is_relative_to(root) or any(p.is_symlink() for p in [target,*target.parents] if p != root):
            raise ValueError('Restore destination contains a symbolic link')
        copies.append((path,target))
    # Preflight every destination before modifying any file.
    for path, target in copies:
        if target.exists() and not target.is_file():
            raise ValueError('Restore destination is not a regular file')
        for parent in target.parents:
            if parent == root:
                break
            if parent.exists() and not parent.is_dir():
                raise ValueError('Restore parent is not a directory')
    transaction = Path(tempfile.mkdtemp(prefix='restore_', dir=project_store(root)))
    changed = []
    created_dirs = []
    try:
        for index, (path, target) in enumerate(copies):
            staged = transaction/('new_'+str(index))
            shutil.copy2(path, staged)
            if target.exists():
                shutil.copy2(target, transaction/('old_'+str(index)))
                shutil.copymode(target, staged)
        for index, (path, target) in enumerate(copies):
            missing = []
            parent = target.parent
            while not parent.exists():
                missing.append(parent)
                parent = parent.parent
            for parent in reversed(missing):
                parent.mkdir()
                created_dirs.append(parent)
            os.replace(transaction/('new_'+str(index)), target)
            changed.append((index, target))
    except BaseException as error:
        try:
            for index, target in reversed(changed):
                backup = transaction/('old_'+str(index))
                if backup.exists():
                    os.replace(backup, target)
                else:
                    target.unlink()
            for parent in reversed(created_dirs):
                parent.rmdir()
        except BaseException as rollback_error:
            raise RuntimeError(f'Restore failed; recovery files retained at {transaction}') from rollback_error
        shutil.rmtree(transaction)
        raise error
    shutil.rmtree(transaction)

def extract_archive(archive, destination):
    destination=reject_links(destination)
    with zipfile.ZipFile(archive) as zipped:
        seen = set()
        reserved = {'con', 'prn', 'aux', 'nul', *(f'com{i}' for i in range(1,10)), *(f'lpt{i}' for i in range(1,10))}
        members = zipped.infolist()
        for info in members:
            name=info.filename
            if info.orig_filename != name:
                raise ValueError('Ambiguous archive path')
            parts=name.rstrip('/').split('/')
            mode = (info.external_attr >> 16) & 0o170000
            if (not name or name.startswith('/') or '\\' in name
                    or any(part in ('', '.', '..') or part.endswith((' ', '.'))
                           or any(c in part for c in ':<>"|?*')
                           or any(ord(c) < 32 for c in part)
                           or part.split('.')[0].casefold() in reserved for part in parts)
                    or mode not in (0, stat.S_IFREG, stat.S_IFDIR)):
                raise ValueError('Unsafe or non-portable archive path')
            key=name.rstrip('/').casefold()
            if key in seen:
                raise ValueError('Duplicate archive path')
            seen.add(key)
        file_names = {i.filename.rstrip('/').casefold() for i in members if not i.is_dir()}
        for info in members:
            parts=info.filename.rstrip('/').casefold().split('/')
            if any('/'.join(parts[:i]) in file_names for i in range(1,len(parts))):
                raise ValueError('Conflicting file and directory archive paths')
        destination.mkdir(parents=True,exist_ok=False)
        try:
            zipped.extractall(destination)
        except Exception:
            shutil.rmtree(destination)
            raise
    return {'extract_folder':str(destination)}

def archive_version(project, version):
    folder = version_source(project, version)
    archive_dir = project_store(project)/'Archived_Versions'
    reject_links(archive_dir)
    archive_dir.mkdir(exist_ok=True)
    archive = archive_dir/(version+'.zip')
    reject_links(archive)
    # Verify the full saved version, including empty directories. Stream the
    # contents so large projects need only one buffer per file.
    def digest(stream):
        result = hashlib.sha256()
        for block in iter(lambda: stream.read(1024 * 1024), b''):
            result.update(block)
        return result.digest()

    def snapshot():
        entries = {}
        for parent, directories, files in os.walk(folder, onerror=fail_on_read_error):
            for name in sorted(directories + files):
                path = Path(parent) / name
                mode = path.lstat().st_mode
                relative = path.relative_to(folder).as_posix()
                if stat.S_ISDIR(mode):
                    entries[relative + '/'] = None
                elif stat.S_ISREG(mode):
                    with path.open('rb') as stream:
                        entries[relative] = digest(stream)
                else:
                    raise ValueError('Version contains a non-ordinary file; kept unchanged')
        return entries

    original = snapshot()
    with zipfile.ZipFile(archive, 'x', zipfile.ZIP_DEFLATED) as zipped:
        zipped.comment = b'ConcatCode:version:1'
        for name in original:
            zipped.write(folder / name, name)
    with zipfile.ZipFile(archive) as zipped:
        restored = {}
        for entry in zipped.infolist():
            with zipped.open(entry) as stream:
                restored[entry.filename] = None if entry.is_dir() else digest(stream)
        if restored != original or snapshot() != original:
            raise ValueError('Archive differs from version; original kept unchanged')
    shutil.rmtree(folder)
    return archive

def import_version(project, archive):
    store=project_store(project)
    name='version_'+datetime.now().strftime('%Y%m%d_%H%M%S_%f')+'_import'
    folder=store/name
    with zipfile.ZipFile(archive) as zipped:
        if zipped.comment == b'ConcatCode:version:1':
            is_version = True
        elif zipped.comment == b'ConcatCode:sources:1':
            is_version = False
        elif zipped.comment.startswith(b'ConcatCode:'):
            raise ValueError('Unsupported archive format')
        else:
            # Old exports have known names. Unknown archives are plain sources;
            # a real project directory named Source must never change this decision.
            filename = Path(archive).name
            is_version = filename.startswith('version_') and filename.endswith('.zip')
    target=folder if is_version else folder/'Source'
    try:
        extract_archive(archive,target)
        version_source(project,name)
    except Exception:
        if folder.is_dir() and not folder.is_symlink():
            shutil.rmtree(folder)
        raise
    return {'extract_folder':str(folder)}

DEMO_FILES = {
    'README.md': '# Projet fictif ConcatCode\n\nTrois fichiers de démonstration, sans donnée personnelle.\n',
    'app.py': 'from lib.greeting import greeting\n\nprint(greeting("Camille"))\n',
    'lib/greeting.py': 'def greeting(name):\n    return f"Bonjour {name}, ceci est une démonstration."\n',
}


def create_demo():
    """Create only new synthetic files in an exclusive temporary directory.

    Kept after return so users can inspect exports; the OS may clean it later.
    No user project or current working directory is inspected.
    """
    root = Path(tempfile.mkdtemp(prefix='concatcode-demo-'))
    for relative, content in DEMO_FILES.items():
        target = root / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        with target.open('x', encoding='utf-8', newline='\n') as stream:
            stream.write(content)
    return root


def main():
    parser=argparse.ArgumentParser(description='Export UTF-8 source files locally, excluding common private and generated files. Review before sharing.')
    parser.add_argument('project_directory',type=Path,nargs='?')
    parser.add_argument('--demo',action='store_true',help='Export three bundled synthetic files in a new temporary directory; no personal project is read.')
    args=parser.parse_args()
    if args.demo == (args.project_directory is not None):
        parser.error('Choose either --demo or a project_directory.')
    try:
        project = create_demo() if args.demo else args.project_directory
        result = export_project(project)
        if args.demo:
            result['demo_directory'] = str(project)
            result['expected_files'] = sorted(DEMO_FILES)
        print(json.dumps(result,indent=2))
    except (OSError,ValueError) as error:
        parser.exit(1,str(error)+'\n')

if __name__ == '__main__':
    main()
