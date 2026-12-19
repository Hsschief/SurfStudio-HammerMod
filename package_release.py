# SPDX-License-Identifier: GPL-3.0-only
"""Build and verify a pair of beta archives from the same checkout."""
import hashlib
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import zipfile

ROOT = Path(__file__).resolve().parent
NAME = 'SurfStudio-HammerMod'
STEM = NAME + '-2.1.0-beta.2'
DOCS = ['LICENSE', 'README.md', 'THIRD_PARTY.md', 'RELEASE.md']
SOURCE = ['banks.py', 'bridge.py', 'editor.py', 'existing.py', 'installation.py',
          'ramps.py', 'package_release.py', 'test_banks.py', 'test_beta.py',
          'test_existing.py', 'BUILD.txt', 'requirements.txt', NAME + '.cmd',
          '.gitignore', '.gitattributes', '.github/workflows/windows.yml', '.github/ISSUE_TEMPLATE/bug.md',
          'cs2map/LICENSE', 'cs2map/__init__.py', 'cs2map/dmx.py', 'cs2map/mesh.py',
          'cs2map/vmap.py']


def package(binary, output):
    output.mkdir(parents=True,exist_ok=True)
    source = output / (STEM + '-Source.zip')
    windows = output / (STEM + '-Windows-x64.zip')
    common = [ROOT / f for f in DOCS] + sorted((ROOT/'licenses').glob('*.txt'))
    common.extend(sorted((ROOT/'docs/images').glob('*.jpg')))
    with zipfile.ZipFile(source, 'w', zipfile.ZIP_DEFLATED) as z:
        for f in common + [ROOT / f for f in SOURCE]:
            z.write(f, f.relative_to(ROOT))
    with zipfile.ZipFile(windows, 'w', zipfile.ZIP_DEFLATED) as z:
        for f in common:
            z.write(f, f.relative_to(ROOT))
        z.write(binary, binary.name)
        z.write(source, 'source/' + source.name)
    checksums = []
    for f in [windows, source]:
        with zipfile.ZipFile(f) as z:
            if z.testzip():
                raise RuntimeError('Archive verification failed')
        checksums.append(hashlib.sha256(f.read_bytes()).hexdigest() + '  ' + f.name)
    (output/'SHA256SUMS.txt').write_text('\n'.join(checksums)+'\n', encoding='ascii')
    print(*checksums, sep='\n')


if __name__ == '__main__':
    os.chdir(ROOT)
    subprocess.run([sys.executable, '-m', 'unittest', 'discover'], check=True)
    subprocess.run([sys.executable, '-m', 'PyInstaller', '--noconfirm', '--clean',
                    '--onefile', '--windowed', '--noupx', '--name', NAME, 'editor.py'], check=True)
    binary = ROOT/'dist'/(NAME+'.exe')
    with tempfile.TemporaryDirectory() as work:
        subprocess.run([binary, '--self-test'], cwd=work, check=True, timeout=90)
    package(binary, ROOT/'release'/STEM)
