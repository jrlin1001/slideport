"""Create a source ZIP, or a Windows portable ZIP with a verified runtime."""
from pathlib import Path
import argparse
import hashlib
from zipfile import ZipFile, ZIP_DEFLATED

ROOT = Path(__file__).resolve().parent
RUNTIME = 'ad4961a479dedbeb7c7d113253f8db1b1935586b73c27488712beec4f2c894e6'
WHEELS = {
    'numpy-2.6.0-cp314-cp314-win_amd64.whl':
        '5b527e3b2b601d6c9cd38ff18bdc06c8a78f22d79f2c691044d0e21302c57774',
    'pillow-13.0.0-cp314-cp314-win_amd64.whl':
        'f7cbb7a64e7ec664775195e4f81923bc8a93d9451b963f844e59118f63147a7a',
    'slideio-2.11.0-cp314-cp314-win_amd64.whl':
        'f19e90b59d74280c36b31bb450a28ee7075483544c885de7fddf1a4e74f651a4',
    'tifffile-2026.12.12-py3-none-any.whl':
        '3330e1fcafb4ac7f00f0519195fde10943bd2f35615b6ef3985a79e6ddbb5fb2',
}
FILES = ('START HERE.txt','Start Slideport.cmd','servers.txt','README.md','NOTICE.txt','app.py',
         'story.py','annotations.py','test_annotations.py','verify_1604831.py','gateway.py','test_slideport.py','test_groups.py','verify_1917571.py','bundle.py','portable.py','viewer.tpl','viewer_smoke.py',
         'slides.py','requirements-slides.txt','test_slides.py','import_smoke.py','static/import.js','static/batch.js',
         'static/app.css','static/app.js','static/index.html','static/mark.svg')


def package(runtime, folder, wheels=None):
    if runtime and hashlib.sha256(runtime.read_bytes()).hexdigest() != RUNTIME:
        raise ValueError('Expected the official CPython 3.14.3 Windows x64 embeddable ZIP.')
    if runtime:
        wheels = wheels or runtime.parent
        for name, digest in WHEELS.items():
            if hashlib.sha256((wheels/name).read_bytes()).hexdigest() != digest:
                raise ValueError('Unexpected reader wheel: '+name)
    path = folder/('Slideport-1.5-'+('Win64' if runtime else 'Source')+'.zip')
    with ZipFile(path,'x',ZIP_DEFLATED) as dest:
        for name in FILES:
            raw = (ROOT/name).read_bytes()
            if name == 'servers.txt':
                # Do not distribute a locally customized server list.
                raw = b'# Add one trusted OMERO.web HTTPS origin per line. Restart after editing.\nhttps://omero.hms.harvard.edu\n'
            if name.endswith(('.cmd','.txt')):
                raw = raw.replace(b'\r\n',b'\n').replace(b'\n',b'\r\n')
            dest.writestr('Slideport/'+name,raw)
        if runtime:
            with ZipFile(runtime) as source:
                for name in source.namelist():
                    raw = source.read(name)
                    if name == 'python314._pth':
                        raw += b'\r\n..\r\n'
                    dest.writestr('Slideport/runtime/'+name,raw)
            for name in WHEELS:
                with ZipFile(wheels/name) as wheel:
                    for entry in wheel.namelist():
                        if not entry.endswith('/'):
                            dest.writestr('Slideport/runtime/'+entry, wheel.read(entry))
    print(path, path.stat().st_size)


if __name__=='__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--runtime',type=Path)
    p.add_argument('--wheels',type=Path,help='Directory with pinned x64 wheels (defaults to runtime ZIP directory)')
    p.add_argument('--output',type=Path,default=Path.cwd())
    args = p.parse_args()
    package(args.runtime,args.output,args.wheels)
