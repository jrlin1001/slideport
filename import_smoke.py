"""Chromium round trips for 1.5. Requires Playwright and requirements-slides.txt."""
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



def batch(root,browser,url):
    """Use real Chromium file handles in a private test directory, replacing only the OS picker."""
    import csv
    import io
    root.mkdir()
    fixtures(root)
    pic=Image.new('RGB',(40,31),(20,40,60))
    sub=root/'deep'/'slides'
    sub.mkdir(parents=True)
    for path in [root/'same.PNG',sub/'same.PNG',sub/'same.jpeg',sub/'same.webp',root/'keep.png']:
        pic.save(path)
    (root/'broken.png').write_bytes(b'broken')
    (root/'unrelated.txt').write_text('ignore')
    (root/'existing.html').write_text('ignore')
    (root/'_fallback_').mkdir()
    p=browser.new_page()
    p.set_default_timeout(30000)
    errors=[]
    p.on('pageerror', lambda e:errors.append(str(e)))
    p.on('dialog',lambda d:d.dismiss())
    p.goto(url)
    p.click('a[href="/import#batch"]')
    p.set_input_files('#spFolder',root)
    assert '10 images' in p.inner_text('#batchSource'), p.inner_text('#batchSource')
    assert p.is_disabled('#batchStart')
    p.evaluate("""async()=>{
      const fs=await navigator.storage.getDirectory();
      window.dest=await fs.getDirectoryHandle('output',{create:true});
      window.showDirectoryPicker=async()=>dest;
      const existing=await dest.getFileHandle('keep.png.html',{create:true});
      const w=await existing.createWritable();await w.write('preserve me');await w.close();
      window.fileAt=async path=>{
        const parts=path.split('/'),name=parts.pop();
        let dir=dest;
        for(const part of parts)dir=await dir.getDirectoryHandle(part);
        return (await dir.getFileHandle(name)).getFile();
      };
    }""")
    def start():
        p.click('#batchChoose')
        p.click('#batchStart')
        p.wait_for_selector('#batchReport')
        assert not errors,errors
        return p.inner_text('#batchStats')
    assert start()=='8 saved · 1 skipped · 1 failed',p.inner_text('#batchLog')
    assert p.evaluate("async()=>await (await fileAt('keep.png.html')).text()")=='preserve me'
    with p.expect_download() as result:
        p.click('#batchReport')
    rows=list(csv.DictReader(io.StringIO(result.value.path().read_text(encoding='utf-8-sig'))))
    assert len(rows)==10 and len({row['Output'] for row in rows})==10
    assert [r['Output'] for r in rows if r['Status']=='Failed']==['broken.png.html']
    expected={
        'brightfield.svs.html':(['brightfield'],2),
        'markers.qptiff.html':(['DAPI','CD45'],0),
        'markers.ome.tiff.html':(['CD3','CD8'],0),
        'fallback.vsi.html':(['Channel 1'],0),
        'same.PNG.html':(['same'],0),
        'deep/slides/same.PNG.html':(['same'],0),
        'deep/slides/same.jpeg.html':(['same'],0),
        'deep/slides/same.webp.html':(['same'],0),
    }
    assert set(expected)=={r['Output'] for r in rows if r['Status']=='Saved'}
    offline=browser.new_page(offline=True)
    offline.on('pageerror', lambda e: errors.append(str(e)))
    for name,(channels,scale) in expected.items():
        html=root/'roundtrip.html'
        with p.expect_download() as download:
            p.evaluate("async path=>saveFile(await fileAt(path),'roundtrip.html')",name)
        download.value.save_as(html)
        assert b'slideportBatch' not in html.read_bytes()
        offline.goto(html.as_uri()+'?source='+name)
        offline.wait_for_function('()=>files.size>0 && !waiting && !missing')
        assert offline.evaluate('[channels.map(c=>c.name),ex.PixelsPerMicron||0]')==[channels,scale], name
        assert offline.evaluate('typeof writableStory.id')=='string'
    offline.close()
    p.click('#batchBack')
    p.click('#spBatch')
    assert start()=='0 saved · 9 skipped · 1 failed',p.inner_text('#batchLog')
    # Check filtering, then request a stop during the first image in a fresh directory.
    p.click('#batchBack')
    p.fill('#spSearch','brightfield')
    p.click('#spBatch')
    assert '1 image in' in p.inner_text('#batchSource')
    p.evaluate("""async()=>{
      const fs=await navigator.storage.getDirectory();
      window.dest=await fs.getDirectoryHandle('stop',{create:true});
    }""")
    p.click('#batchBack')
    p.click('#spBatch')
    p.click('#batchChoose')
    p.evaluate("()=>{document.querySelector('#batchStart').click();document.querySelector('#batchStop').click()}")
    p.wait_for_selector('#batchReport')
    assert '9 left' in p.inner_text('#batchCurrent'),p.inner_text('#batchCurrent')
    assert '1 saved' in p.inner_text('#batchStats')
    assert not errors,errors
    p.close()
    print('PASS: recursive image batch, eight offline stories, existing output, invalid input, CSV, rerun and stop')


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
                    batch(Path(tmp)/"batch",browser,url)
                finally:
                    proc.terminate()
                    proc.wait(timeout=5)
            else:
                run(Path(tmp),browser,server.url)
                batch(Path(tmp)/"batch",browser,server.url)
                assert not server.slides
        finally:
            browser.close()
            server.shutdown()
