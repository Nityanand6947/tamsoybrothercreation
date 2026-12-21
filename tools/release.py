"""Assemble the editable edition without any local profiles or film footage."""
from hashlib import sha256
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED, ZIP_STORED
import os

ROOT = Path(__file__).resolve().parents[1]
FOLDERS = {
    'src': ('.js', '.css'),
    'tests': ('.js',),
    'server': ('.js', '.sql'),
    'art': ('.blend', '.py'),
    'tools': ('.py', '.mjs', '.ps1'),
    'brand': ('.html', '.svg'),
    'public': ('.bin', '.car', '.png', '.mp3', '.webp'),
}
SINGLE = ('README.md', 'FILMS.md', 'LICENSE', '.gitattributes', 'media/Ghat.png',
          'THREE-LICENSE.txt', 'QR-LICENSE.txt', 'package.json',
          'package-lock.json', 'index.html', 'inspection.html', '.gitignore')


def inputs():
    for name in SINGLE:
        yield ROOT / name
    for name, extensions in FOLDERS.items():
        folder = ROOT / name
        for item in sorted(folder.rglob('*')):
            if item.is_symlink() or item.is_dir() or item.suffix.lower() not in extensions:
                continue
            if any(part.startswith('.') or part == '__pycache__' for part in item.relative_to(folder).parts):
                continue
            assert folder in item.resolve().parents
            yield item


def main():
    (ROOT / 'play').mkdir(exist_ok=True)
    target = ROOT / 'play' / 'Ghat-source.zip'
    tmp = target.with_suffix('.partial')
    counts, checksums = {}, {}
    with ZipFile(tmp, 'w', compression=ZIP_DEFLATED, compresslevel=6) as archive:
        for path in inputs():
            rel = path.relative_to(ROOT).as_posix()
            name = 'Ghat/' + rel
            assert name not in checksums
            data = path.read_bytes()
            checksums[name] = sha256(data).hexdigest()
            ext = path.suffix.lower()
            counts[ext] = counts.get(ext, 0) + 1
            if ext in ('.png', '.webp', '.blend', '.mp3'):
                archive.writestr(name, data, compress_type=ZIP_STORED)
            else:
                archive.writestr(name, data)
        manifest = ''.join(v + '  ' + k[7:] + '\n' for k, v in sorted(checksums.items()))
        archive.writestr('Ghat/SHA256SUMS', manifest)
    with ZipFile(tmp, 'r') as archive:
        assert len(archive.namelist()) == len(checksums) + 1
        assert archive.read('Ghat/SHA256SUMS').decode() == manifest
        for name, digest in checksums.items():
            assert sha256(archive.read(name)).hexdigest() == digest
        assert counts['.blend'] >= 26 and counts['.car'] >= 9
        assert all('Ghat/public/plates/%s.webp' % i in checksums for i in range(1, 10))
    os.replace(tmp, target)
    print(target.name, len(checksums), 'verified files,', target.stat().st_size, 'bytes')
    print(counts)


if __name__ == '__main__':
    main()
