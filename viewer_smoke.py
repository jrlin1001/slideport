"""Optional local Chromium test for Slideport vectors, upgrades and offline saves.

Requires Python Playwright with Chromium. No OMERO account or sample data needed.
"""
import base64
import copy
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Event, Thread

from playwright.sync_api import sync_playwright

from annotations import normalize
from app import Server
from gateway import HMS
from story import convert, plan
from test_annotations import sample_shapes
from test_groups import Groups


def legacy_copy(story):
    """Represent paths in the Slideport 1.2 arrow envelope, with no native paths."""
    old = copy.deepcopy(story)
    del old['SlideportVersion']
    for wp in old['Stories'][0]['Waypoints']:
        vectors = []
        for m in wp.pop('MosaicPaths'):
            meta = dict(m['omero'], vertices=m['points'])
            vectors.append(dict(MosaicVector=meta, Point=m['points'][-1],
                                MosaicTail=m['points'][0], MosaicLayer=m['layer'],
                                MosaicAuthor=m['author'], MosaicName=m['name'],
                                MosaicCategory=m['category'], Text=meta['label'],
                                HideArrow=not meta['end'], Angle=0))
        wp['Arrows'] = vectors + wp['Arrows']
        wp['MosaicMarkOrder'] = ['box','ellipse','polygon'] + ['arrow']*4
    return old


def run(tmp, browser, server):
    app = browser.new_page()
    errors = []
    app.on('pageerror', lambda e: errors.append(str(e)))
    app.goto(server.url)
    # Chromium supplies a valid JPEG for the 10 x 7 px OMERO fixture.
    url = app.evaluate("""()=>{const c=document.createElement('canvas');
        c.width=10;c.height=7;return c.toDataURL('image/jpeg')}""")
    jpeg = base64.b64decode(url.split(',')[1])

    class Tiles:
        def tile(self, *args):
            return jpeg

    info = Groups().info()
    shapes = sample_shapes()
    shapes[3].update(strokeColor='#00ff00', strokeWidth=1.5, strokeAlpha=.6)
    info['_rois'] = normalize([dict(id=11, shapes=shapes, name='Example',
                                    description='Test </script> metadata', category='Tumor')],
                              info, 'test')
    story, *rest = plan(info, dict(title='Test', level=0, z=0, t=0, includeROIs=True))
    for name, data in [('legacy', legacy_copy(story)), ('current', story)]:
        convert(Tiles(), info, (data, *rest), tmp/(name+'.html'), Event(), lambda **kw: None)

    old = tmp/'legacy.html'
    before = old.read_bytes()
    with app.expect_download() as dl:
        app.set_input_files('#legacy', old)
    dl.value.save_as(tmp/'upgrade.html')
    assert old.read_bytes() == before
    bad = tmp/'invalid.html'
    bad.write_text('<html>Invalid</html>')
    app.set_input_files('#legacy', bad)
    app.wait_for_function("()=>document.querySelector('#upgradeStatus').textContent.includes('failed')")
    app.close()
    p = browser.new_page(offline=True, viewport=dict(width=1440, height=900))
    p.on('pageerror', lambda e: errors.append(str(e)))
    p.on('request', lambda r: errors.append(r.url) if r.url.startswith('http') else None)
    js = p.evaluate

    def load(name):
        p.goto((tmp/name).as_uri())
        p.wait_for_function('()=>!!personal&&!dirty&&!waiting&&!missing')
        assert js("marks.map(m=>m.type)") == ['box','ellipse','polygon','polyline','line','point','arrow']
        assert js('marks.map(m=>m.omero.shape)') == list('1234567')
        assert js('marks.every(m=>m.omero.description==="Test </script> metadata")')
        assert js("marks[3].weight===1.5&&marks[3].opacity===60&&marks[3].omero.start&&marks[4].head")
        assert js("lengthText(pathDistance(marks[4].points))")== '2.5 µm'
        assert js("marks[6].omero.label")== 'Lymphocytes'
        assert not errors, errors

    def download(button, target):
        with p.expect_download() as d:
            p.click('#'+button)
        d.value.save_as(tmp/target)

    load('current.html')
    original = js('capture().MosaicPaths')
    load('upgrade.html')
    assert js('capture().MosaicPaths') == original
    p.select_option('#groups','1')
    assert js('layers.map(l=>l.on)') == [False,True,False,False]
    p.select_option('#groups','0')
    p.keyboard.press('Shift+h')
    p.keyboard.press('Shift+v')
    p.click('#roiManager')
    assert '1 point' in p.inner_text('#pointCounts summary')
    for fmt in ['roiGeo','roiQuPath','roiCSV']:
        download(fmt,fmt)
        text = (tmp/fmt).read_text()
        if fmt=='roiCSV':
            assert all(','+kind+',' in text for kind in ('Line','Point','Polyline'))
        else:
            features = json.loads(text)['features']
            assert [f['geometry']['type'] for f in features]==['Polygon']*3+['LineString']*2+['Point']
            assert features[-1]['geometry']['coordinates']==[2,4]
            assert features[-2]['properties']['length_um']==2.5
    p.click('#close')
    p.click('#export')
    p.check('#openHere')
    download('html','saved.html')
    load('saved.html')
    assert js('flipH&&flipV')
    assert js('capture().MosaicPaths') == original
    print('PASS: migration, OMERO metadata, measurement, groups, coordinate exports and offline save')
    p.close()


if __name__ == '__main__':
    with TemporaryDirectory() as tmp, Server([HMS]) as server, sync_playwright() as pw:
        Thread(target=server.serve_forever, daemon=True).start()
        browser = pw.chromium.launch(executable_path=os.getenv('CHROMIUM') or None)
        try:
            run(Path(tmp), browser, server)
        finally:
            browser.close()
            server.shutdown()
