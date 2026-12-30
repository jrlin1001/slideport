"""Local slide staging and isolated SlideIO worker. No OMERO session required."""
import importlib.util
import json
import math
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time

from gateway import check, Problem

DRIVERS = {'svs': 'SVS', 'vsi': 'VSI', 'qptiff': 'QPTIFF'}
MAX_UPLOAD = 64 * 1024**3
MAX_HEADER = 1 << 20


def available():
    return all(importlib.util.find_spec(m) for m in ('slideio', 'numpy', 'PIL', 'tifffile'))


def stage(stream, size, root):
    # A single Blob contains a length-prefixed JSON manifest followed by file bytes.
    # Never accept a host path. Only reconstruct the Olympus stack directories.
    check(4 < size <= MAX_UPLOAD, 'Choose a slide and companions under 64 GiB.')
    length = int.from_bytes(stream.read(4), 'big')
    check(0 < length <= MAX_HEADER and length+4 < size, 'Invalid slide manifest.')
    meta = json.loads(stream.read(length))
    kind, files = meta['kind'], meta['files']
    check(kind in DRIVERS and isinstance(files, list) and 1 <= len(files) <= 4096,
          'Choose one SVS, VSI or QPTIFF image.')
    paths = []
    for i, (relative, count) in enumerate(files):
        check(type(count) is int and count > 0, 'Empty or invalid slide file.')
        if i == 0:
            check(relative == '', 'Invalid slide name.')
            path = root / ('source.'+kind)
        else:
            check(kind == 'vsi' and re.fullmatch(r'stack[0-9]+/[a-zA-Z0-9_.-]{1,120}\.ets', relative, re.I)
                  and not re.match(r'(?i)stack\d+/(con|prn|aux|nul|com\d|lpt\d)\.', relative),
                  'Expected Olympus companion files in _name_/stackN/*.ets.')
            path = root / '_source_' / relative
        paths.append((path, count))
    check(sum(n for _, n in paths) == size-4-length, 'Slide size changed. Select the folder again.')
    check(shutil.disk_usage(root).free > size + 512*1024**2, 'Insufficient temporary disk space for this slide.')
    for path, remaining in paths:
        path.parent.mkdir(exist_ok=True, parents=True)
        with path.open('xb') as out:
            while remaining:
                block = stream.read(min(remaining, 1024**2))
                check(block, 'Incomplete slide transfer.')
                out.write(block)
                remaining -= len(block)
    return kind


class LocalSlide:
    def __init__(self):
        self.temp = tempfile.TemporaryDirectory(prefix='slideport-image-')
        self.root = Path(self.temp.name)
        self.lock = threading.RLock()
        self.state = {'state': 'running'}
        self.last = time.monotonic()

    def close(self):
        with self.lock:
            self.temp.cleanup()

    def run(self, options=None):
        # A malformed vendor image should not crash the application or its OMERO sessions.
        result = self.root / 'result.json'
        result.unlink(missing_ok=True)
        try:
            subprocess.run([sys.executable, '-B', str(Path(__file__).resolve()), self.kind],
                           cwd=self.root, input=json.dumps(options).encode(), timeout=600,
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)
            answer = json.loads(result.read_text(encoding='utf8'))
        except (OSError, subprocess.SubprocessError, ValueError):
            raise Problem('Cannot decode this slide. Check the format and any VSI companion files. '
                          'Try a smaller region or convert to OME-TIFF first.')
        if 'error' in answer:
            raise Problem(answer['error'])
        return answer


def describe(scene):
    w, h = scene.size
    c = scene.num_channels
    check(w > 0 and h > 0 and 0 < c <= 512, 'Invalid dimensions or more than 512 channels.')
    sx, sy = scene.resolution
    spacing = sx*1e6 if math.isfinite(sx) and 0 < sx < 1 and math.isclose(sx, sy, rel_tol=.001) else 0
    return dict(name=(scene.name or "")[:160], byte=str(scene.get_channel_data_type(0))=="uint8", w=w, h=h, c=c, z=scene.num_z_slices,
                t=scene.num_t_frames, spacing=spacing,
                labels=[(scene.get_channel_name(i) or '')[:160] for i in range(c)])


def convert(scene, spec, cfg):
    import numpy as np
    import tifffile
    from PIL import Image

    x, y, w, h, z, t, factor = (cfg[k] for k in ('x','y','w','h','z','t','factor'))
    check(all(type(v) is int for v in (x,y,w,h,z,t,factor)) and
          0 <= x < x+w <= spec['w'] and 0 <= y < y+h <= spec['h'] and
          0 <= z < spec['z'] and 0 <= t < spec['t'] and 1 <= factor <= 65536,
          'Invalid region, Z slice, time point or reduction.')
    dw, dh = max(1, w//factor), max(1, h//factor)
    c = spec['c']
    check(dw*dh <= 32_000_000 and dw*dh*c <= 128_000_000,
          'Reduce the region or increase the downsampling factor.')
    rgb = cfg['rgb'] is True
    check(not rgb or (c == 3 and max(dw,dh) <= 16000), 'RGB needs three channels and at most 16,000 px per side.')
    types = {str(scene.get_channel_data_type(i)) for i in range(c)}
    check(types == {'uint8'} or (not rgb and types == {'uint16'}),
          'Choose unsigned 8- or 16-bit channels. RGB requires 8-bit samples.')
    # Read in output tiles, even for slides without a reduced pyramid.
    data = np.empty((dh, dw, c), dtype=next(iter(types)))
    for j in range(0, dh, 512):
        for i in range(0, dw, 512):
            a, b = min(dw-i,512), min(dh-j,512)
            x0, y0 = i*w//dw, j*h//dh
            rect = (x+x0, y+y0, (i+a)*w//dw-x0, (j+b)*h//dh-y0)
            block = scene.read_block(rect=rect, size=(a,b), slices=(z,z+1), frames=(t,t+1))
            check(block.dtype == data.dtype and (block.shape == (b,a,c) or (c==1 and block.shape == (b,a))),
                  'Unexpected slide layout. Convert to OME-TIFF first.')
            data[j:j+b, i:i+a] = block.reshape(b,a,c)
    if rgb:
        Image.fromarray(data).save('preview.png')
    else:
        metadata = dict(axes='CYX', Channel=dict(Name=[v or f'Channel {i+1}' for i,v in enumerate(spec['labels'])]))
        if spec['spacing']:
            metadata.update(PhysicalSizeX=spec['spacing']*w/dw, PhysicalSizeY=spec['spacing']*h/dh,
                            PhysicalSizeXUnit='µm', PhysicalSizeYUnit='µm')
        tifffile.imwrite('preview.ome.tif', np.moveaxis(data,2,0), photometric='minisblack',
                         ome=True, metadata=metadata, rowsperstrip=256)
    return {'rgb': rgb}


def worker(kind, cfg):
    import slideio
    slide = slideio.open_slide('source.'+kind, DRIVERS[kind])
    check(0 < slide.num_scenes <= 1024, 'No readable scenes or more than 1,024 scenes.')
    if cfg is None:
        return {'scenes': [describe(slide.get_scene(i)) for i in range(slide.num_scenes)]}
    check(type(cfg['scene']) is int and 0 <= cfg['scene'] < slide.num_scenes, 'Invalid scene.')
    scene = slide.get_scene(cfg['scene'])
    return convert(scene, describe(scene), cfg)


if __name__ == '__main__':
    try:
        response = worker(sys.argv[1], json.load(sys.stdin))
    except Problem as exc:
        response = {'error': str(exc)}
    except ImportError:
        response = {'error': 'Slide reader unavailable. Install requirements-slides.txt and restart Slideport.'}
    Path('result.json').write_text(json.dumps(response, allow_nan=False), encoding='utf8')
