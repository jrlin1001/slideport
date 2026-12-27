"""Create a source ZIP, or a Windows portable ZIP with a verified runtime."""
from pathlib import Path
import argparse
import hashlib
from zipfile import ZipFile, ZIP_DEFLATED

ROOT = Path(__file__).resolve().parent
RUNTIME = 'ad4961a479dedbeb7c7d113253f8db1b1935586b73c27488712beec4f2c894e6'
FILES = ('START HERE.txt','Start Slideport.cmd','servers.txt','README.md','NOTICE.txt','app.py',
         'story.py','annotations.py','test_annotations.py','verify_1604831.py','gateway.py','test_slideport.py','test_groups.py','verify_1917571.py','bundle.py','portable.py','viewer.tpl','viewer_smoke.py',
         'static/app.css','static/app.js','static/index.html','static/mark.svg')


def package(runtime, folder):
    if runtime and hashlib.sha256(runtime.read_bytes()).hexdigest() != RUNTIME:
        raise ValueError('Expected the official CPython 3.14.3 Windows x64 embeddable ZIP.')
    path = folder/('Slideport-1.3-'+('Win64' if runtime else 'Source')+'.zip')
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
    print(path, path.stat().st_size)


if __name__=='__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--runtime',type=Path)
    p.add_argument('--output',type=Path,default=Path.cwd())
    args = p.parse_args()
    package(args.runtime,args.output)
