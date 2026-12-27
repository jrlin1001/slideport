"""Single-plane, single-resolution offline Mosaic 2.6 story writer."""
from base64 import b64encode
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import math
import re
import struct
import tempfile

from gateway import Problem, check, number, safe_name
from portable import portable_payload, encode_json, MIB
from annotations import project

LIMIT = 500_000_000
MAX_TILES = 4000
BLOCK = 3*1024*1024


def dimensions(data):
    # Read the SOF dimensions without decoding pixel data or requiring Pillow.
    if data.startswith(b'\xff\xd8') and data.endswith(b'\xff\xd9'):
        pos = 2
        while pos+9 < len(data) and data[pos] == 255:
            if data[pos+1] == 255:
                pos += 1
                continue
            marker = data[pos+1]
            length = int.from_bytes(data[pos+2:pos+4], 'big')
            if length < 2 or pos+2+length > len(data) or marker == 218:
                break
            if marker in (192,193,194) and length >= 8:
                h,w = struct.unpack_from('>HH', data, pos+5)
                return w,h
            pos += length+2
    raise Problem('Incomplete or unsupported JPEG returned by OMERO.')


def plan(info, opts):
    title = safe_name(opts['title'])
    check(title, 'Choose a story title.')
    z, t = int(opts['z']), int(opts['t'])
    check(0 <= z < info['nz'] and 0 <= t < info['nt'], 'Select a valid Z plane and time point.')
    lev = next((l for l in info['levels'] if l['index'] == opts['level']), None)
    check(lev, 'Choose a resolution from this image.')
    selected_set = opts.get('groupSet', info.get('selectedSet'))
    saved = next((s for s in info.get('groupSets', []) if s['id'] == selected_set), None)
    if info.get('groupSets') or selected_set is not None:
        check(saved, 'Choose an available PathViewer group set.')
    selection = opts.get('channels')
    if saved and selection is None:
        selection = [dict(m, group=g['name'], sourceGroup=i)
                     for i, g in enumerate(saved['groups']) for m in g['members']]
    check(selection and len(selection) <= 1024, 'Select at least one channel and up to 1,024 memberships.')
    groups, planes, used, layers, active = {}, [], set(), {}, {}
    seen, variants, refs = set(), {}, {}
    for item in selection:
        n = item['n']
        check(type(n) is int and 1 <= n <= len(info['channels']), 'Invalid channel.')
        original = info['channels'][n-1]
        color = item['color'].removeprefix('#').upper()
        group = safe_name(item['group'])
        check(group and re.fullmatch('[0-9A-F]{6}', color), 'Choose a group and a color for each channel.')
        check((group,n) not in seen, f'Channel {n} occurs twice in the same group.')
        seen.add((group,n))
        member = None
        if saved:
            idx = item['sourceGroup']
            check(type(idx) is int and 0 <= idx < len(saved['groups']), 'Invalid source group.')
            src = saved['groups'][idx]
            member = next((m for m in src['members'] if m['n']==n),None)
            check(member and (idx,n) not in refs, 'Unexpected or duplicate PathViewer membership.')
            refs[idx,n] = group
        on = item.get('active', member['active'] if member else True)
        check(type(on) is bool, 'Invalid channel visibility.')
        lo, hi = item['lo'], item['hi']
        number(lo)
        number(hi)
        check(lo < hi, f"Channel {n} needs a minimum below the maximum.")
        # Server rendering bakes the window into a grayscale tile. Color and
        # visibility live on the group, so different colors can share a plane.
        key = (n,lo,hi)
        if key not in layers:
            variants[n] = variants.get(n,0)+1
            variant = variants[n]
            path = f'c{n}' + (f'_v{variant}' if variant > 1 else '')
            name = original['name'] + (f' [{lo}–{hi}]' if variant > 1 else '')
            while name in used:
                name += f' (Ch {n})'
            used.add(name)
            layers[key] = dict(n=n, color=color, lo=lo, hi=hi, path=path, name=name)
            planes.append(dict(Name=name, Path=path, Rendered=False, OMEROChannelNumber=n,
                               OriginalLabel=original['name'], DisplayWindow=[lo,hi],
                               DisplayMethod='OMERO.web grayscale JPEG'))
        g = groups.setdefault(group, dict(Name=group, Channels=[], Colors=[], MosaicChannelActive=[],
                                          OMEROChannelNumbers=[], DisplayWindows=[]))
        g['Channels'].append(layers[key]['name'])
        g['Colors'].append(color)
        g['MosaicChannelActive'].append(on)
        g['OMEROChannelNumbers'].append(n)
        g['DisplayWindows'].append([lo,hi])
        if saved and src['unnamed']:
            g['PathViewerUnnamed'] = True
        active[group] = active.get(group, 0)+int(on if saved else original['active'])
    check(len(layers)*lev['count'] <= MAX_TILES,
          'More than 4,000 tiles. Choose a smaller resolution or fewer channels.')
    check(len(layers) * len(groups) <= 65000, 'Too many channel combinations. Export fewer groups.')
    w,h = lev['width'], lev['height']
    views = [dict(Name=g['Name'], Group=g['Name'], Description=', '.join(g['Channels']),
                  MosaicFit=True, Pan=[w/(2*h), .5], Zoom=h/w, Arrows=[], Overlays=[]) for g in groups.values()]
    if saved:
        # Standard Mosaic waypoint layers keep visibility even in other
        # viewers that have no support for the per-group active flags.
        for wp,g in zip(views,groups.values()):
            mix = {name:(on, color) for name,on,color in zip(g['Channels'], g['MosaicChannelActive'], g['Colors'])}
            wp['MosaicLayers'] = []
            for layer in layers.values():
                on,color = mix.get(layer['name'],(False,layer['color']))
                wp['MosaicLayers'].append(dict(on=on,color='#'+color,gain=100))
    story = dict(Title=title, Header=f"OMERO image {info['id']} · Z {z+1} · T {t+1} · Rendered display channels",
                 MosaicDownsample=lev['scale'], MosaicRegion=dict(x=0,y=0,w=info['width'],h=info['height']),
                 Images=[dict(Name=title,Path='images',Width=w,Height=h,MaxLevel=0,TileSize=[info['tw'],info['th']])],
                 Channels=planes, Groups=list(groups.values()), Stories=[dict(Name=title,Waypoints=views)],
                 MosaicStart=list(groups).index(max(active,key=active.get)), MosaicExtensions={})
    story.update(SlideportVersion='1.3', OMEROImageID=info['id'])
    for option, key in [('flipH','MosaicFlipH'), ('flipV','MosaicFlipV')]:
        flip = opts.get(option, False)
        check(type(flip) is bool, 'Invalid flip option.')
        story[key] = flip
    if saved:
        story['PathViewerGroupSet'] = selected_set
    if info['mpp']:
        story['PixelsPerMicron'] = 1/(info['mpp']*lev['scale'])
    if opts.get('includeROIs') is True:
        data = info.get('_rois')
        check(data and data['source']!='Unavailable', 'Annotations unavailable. Reload or exclude annotations.')
        project(story,data,z,t,opts.get('roiOptions',{}))
        check(len(encode_json(story)) < 8*MIB-512,
              'Annotations exceed the HTML settings limit. Select fewer groups or exclude annotations.')
    return story, layers, lev, z, t


def pack(story, files, output, stop):
    before, after = Path(__file__).with_name('viewer.tpl').read_bytes().split(b'__PAYLOAD__')
    header = portable_payload(story, [(name, path.stat().st_size) for name,path in files], BLOCK)
    with output.open('xb') as out:
        out.write(before)
        out.write(header)
        for _,path in files:
            check(not stop.is_set(), 'Canceled.')
            with path.open('rb') as fp:
                while chunk := fp.read(BLOCK):
                    out.write(b'</script><script type="application/octet-stream" class="mosaic-block">data:image/jpeg;base64,')
                    out.write(b64encode(chunk))
        out.write(after)


def convert(client, info, prepared, output, stop, update):
    story, layers, level, z, t = prepared
    w,h,tw,th = level['width'],level['height'],info['tw'],info['th']
    tasks = [(c,x,y) for c in layers.values() for y in range(math.ceil(h/th)) for x in range(math.ceil(w/tw))]
    total = len(tasks)
    update(phase='Fetching channels', total=total, count=0, size=0)
    with tempfile.TemporaryDirectory(dir=output.parent) as folder:
        root = Path(folder)
        def fetch(task):
            check(not stop.is_set(), 'Canceled.')
            c,x,y = task
            try:
                raw = client.tile(info,level['index'],z,t,c,x,y)
                check(dimensions(raw) == (min(tw,w-x*tw),min(th,h-y*th)),
                      'Tile dimensions differ from the selected resolution.')
            except Problem as e:
                raise Problem(f"Channel {c['n']}, tile ({x}, {y}). {e}") from None
            return f"images/{c['path']}/0_{x}_{y}.jpg",raw

        files = []
        size = 0
        with ThreadPoolExecutor(max_workers=3) as pool:
            # Keep at most six responses in flight, even when the first tile is slow.
            for i in range(0,total,6):
                for name,raw in pool.map(fetch, tasks[i:i+6]):
                    check(not stop.is_set(), 'Canceled.')
                    size += len(raw)
                    check(size <= LIMIT, 'Reached 500 MB of tiles. Try fewer channels or a lower resolution.')
                    path = root/str(len(files))
                    path.write_bytes(raw)
                    files.append((name,path))
                    update(count=len(files),size=size)
        update(phase='Writing standalone HTML')
        pack(story, files, output, stop)
