"""Chromium round trips for 1.4. Requires Playwright and requirements-slides.txt."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
from threading import Thread
from zipfile import ZipFile

import numpy as np
from PIL import Image
from playwright.sync_api import sync_playwright
import tifffile

from app import Server


def fixtures(root):
    data = np.arange(256*256, dtype=np.uint16).reshape(256,256)
    tifffile.imwrite(root/'markers.ome.tiff', np.stack([data, data.T]), photometric='minisblack',
                     metadata={'axes':'CYX','Channel':{'Name':['CD3','CD8']}})
    rgb = np.full((256,256,3), [114,49,175], dtype=np.uint8)
    tifffile.imwrite(root/'brightfield.svs', rgb, tile=(128,128), photometric='rgb', metadata=None,
                     description='Aperio Image Library v12.0.0\n256x256 [0,0 256x256] (128x128) |AppMag = 20|MPP = 0.5')
    with tifffile.TiffWriter(root/'markers.qptiff') as tf:
        for marker in ['DAPI','CD45']:
            tf.write(data, photometric='minisblack', tile=(128,128), metadata=None,
                     description=f'<PerkinElmer-QPI-ImageDescription><ImageType>FullResolution</ImageType><Name>{marker}</Name></PerkinElmer-QPI-ImageDescription>')
    # Exercise the VSI driver's TIFF-only fallback. This is not an Olympus ETS dataset.
    tifffile.imwrite(root/'fallback.vsi', data, metadata=None)
    d = dict(Title='Local example', Images=[dict(Name='i0',Path='images',Width=256,Height=256,TileSize=256)],
             Channels=[dict(Name='RGB',Path='rgb',Rendered=True,Format='png')],
             Groups=[dict(Name='Overview',Channels=['RGB'])],
             Stories=[dict(Name='Example',Waypoints=[dict(Name='Visit',Group='Overview')])])
    story=root/'nested'/'exhibit'
    tiles=story/'images'/'rgb'
    tiles.mkdir(parents=True)
    Image.fromarray(rgb).save(tiles/'0_0_0.png')
    (story/'exhibit.json').write_text(json.dumps(d))
    with ZipFile(root/'story.zip','w') as archive:
        for f in story.rglob('*'):
            if f.is_file():
                archive.write(f,f.relative_to(story))
    return story


def run(root, browser, url):
    story=fixtures(root)
    errors=[]
    p=browser.new_page()
    p.set_default_timeout(15000)
    p.on('pageerror', lambda e: errors.append(str(e)))
    p.on('dialog', lambda d: d.accept())
    p.goto(url)
    p.click('a[href="/import#folder"]')
    p.set_input_files('#spFolder', root)
    assert p.locator('#spResults button').count()==6
    p.get_by_text('exhibit.json', exact=False).last.click()
    p.click('#importNow')

    def verify(w,h,names,scale=0):
        p.wait_for_selector('#dlg',state='hidden')
        p.click('#export')
        with p.expect_download() as result:
            p.click('#html')
        html=root/'copy.html'
        result.value.save_as(html)
        assert b'/slides/stage' not in html.read_bytes()
        offline=browser.new_page(offline=True)
        offline.on('pageerror', lambda e: errors.append(str(e)))
        offline.goto(html.as_uri())
        state=offline.evaluate('[width,height,channels.map(c=>c.name),ex.PixelsPerMicron||0]')
        assert state==[w,h,names,scale],state
        offline.wait_for_function('()=>files.size>0 && !waiting && !missing')
        offline.close()
        assert not errors,errors
        p.click('#open')

    verify(256,256,['RGB'])
    p.set_input_files('#spFiles', root/'story.zip')
    p.click('#importNow')
    verify(256,256,['RGB'])
    p.set_input_files('#spFiles', root/'markers.ome.tiff')
    p.click('#buildStory')
    verify(256,256,['CD3','CD8'])
    for file, names in [('brightfield.svs',['brightfield']),('markers.qptiff',['DAPI','CD45']),
                        ('fallback.vsi',['Channel 1'])]:
        p.set_input_files('#spFiles',root/file)
        p.fill('#sp-x','32')
        p.fill('#sp-w','192')
        p.fill('#sp-factor','2')
        p.click('#spBuild')
        rgb=file.endswith('.svs')
        p.click('#create' if rgb else '#buildStory')
        verify(96,128,names,1 if rgb else 0)


    def route(request):
        name=request.request.url.split('example.test/')[1]
        assert name in ('exhibit.json','images/rgb/0_0_0.png'),name
        request.fulfill(path=story/name,headers={'Access-Control-Allow-Origin':'*'})
    p.route('https://example.test/**',route)
    p.click('#spRemote')
    p.fill('#storyURL','https://example.test/exhibit.json#s=1#w=0#g=0')
    p.click('#inspectURL')
    p.click('#offlineStory')
    p.click('#downloadTiles')
    verify(256,256,['RGB'])
    print('PASS: folder, ZIP, OME-TIFF, SVS, QPTIFF, VSI fallback, Minerva URL and offline HTML')
    p.close()


if __name__=='__main__':
    with tempfile.TemporaryDirectory() as tmp, Server([]) as server, sync_playwright() as pw:
        Thread(target=server.serve_forever, daemon=True).start()
        browser=pw.chromium.launch(executable_path=os.getenv('CHROMIUM') or None)
        try:
            if len(sys.argv)>1:
                package=Path(sys.argv[1]).resolve()
                proc=subprocess.Popen([str(package/'runtime/python.exe'),'-u','app.py','--no-browser'],
                                      cwd=package,stdout=subprocess.PIPE,text=True)
                try:
                    url=proc.stdout.readline().split()[-1]
                    assert url.startswith('http://127.0.0.1:')
                    run(Path(tmp),browser,url)
                finally:
                    proc.terminate()
                    proc.wait(timeout=5)
            else:
                run(Path(tmp),browser,server.url)
                assert not server.slides
        finally:
            browser.close()
            server.shutdown()
