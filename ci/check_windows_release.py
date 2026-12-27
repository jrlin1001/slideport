"""Exercise the unmodified v1.3 download on Windows. Only the driver uses Playwright."""
from contextlib import contextmanager
import json
import os
from pathlib import Path
import re
import subprocess
import sys
from tempfile import TemporaryDirectory
import time
from types import SimpleNamespace

from playwright.sync_api import sync_playwright


@contextmanager
def launcher(folder, work):
    # No Python on PATH, no --no-browser switch. Use the same launcher as a user.
    cmd = os.environ['COMSPEC']
    env = {**os.environ, 'PATH': str(Path(os.environ['SystemRoot']) / 'System32')}
    log = work / 'startup.log'
    with log.open('wb') as stream:
        proc = subprocess.Popen(f'"{cmd}" /d /c call "Start Slideport.cmd"',
                                cwd=folder, env=env, stdin=subprocess.DEVNULL,
                                stdout=stream, stderr=subprocess.STDOUT)
    try:
        for _ in range(120):
            output = log.read_text(encoding='utf-8', errors='replace')
            match = re.search(r'Slideport 1\.3\s+(http://127\.0\.0\.1:\d+)\s', output)
            if proc.poll() is not None:
                raise RuntimeError(f'Launcher exited: {output}')
            if match:
                break
            time.sleep(.25)
        else:
            raise RuntimeError(f'No startup address: {output}')
        runtime = folder / 'runtime' / 'python.exe'
        child = subprocess.check_output([
            'powershell.exe', '-NoProfile', '-Command',
            f"""(Get-CimInstance Win32_Process -Filter "ParentProcessId={proc.pid} AND Name='python.exe'").ExecutablePath"""
        ], text=True).strip()
        assert Path(child).resolve() == runtime.resolve(), f'Unexpected Python: {child}'
        print('PASS: Start Slideport.cmd launched the embedded runtime:', child)
        yield match[1]
        assert proc.poll() is None, 'Slideport exited during the test'
    finally:
        if proc.poll() is None:
            subprocess.run(['taskkill', '/PID', str(proc.pid), '/T', '/F'], check=False)
            proc.wait(timeout=15)


def public_export(browser, url, work, image):
    page = browser.new_page()
    errors = []
    page.on('pageerror', lambda exc: errors.append(str(exc)))
    page.set_default_timeout(180000)
    page.goto(url)
    page.click('#connect')
    page.click('#roiExample' if image == '1604831' else '#pvExample')
    page.click('#load')
    page.wait_for_selector('#editor:visible,#error:visible')
    if page.is_visible('#error'):
        raise RuntimeError(page.inner_text('#error'))
    print('HMS', image, page.inner_text('#roiStats'), 'set', page.input_value('#sets'))
    page.select_option('#resolution', '6')  # 1/64 preview, one tile per channel
    page.check('#flipH')
    page.click('#create')
    page.wait_for_selector('#done:visible,#error:visible')
    if page.is_visible('#error'):
        raise RuntimeError(page.inner_text('#error'))
    story = work / 'export.html'
    with page.expect_download() as dl:
        page.click('#save button')
    dl.value.save_as(story)
    page.close()
    raw = story.read_bytes().split(b'<script id="payload" type="application/json">', 1)[1]
    data = json.loads(raw.split(b'</script>', 1)[0])
    ex = data['exhibit']
    assert str(ex['OMEROImageID']) == image and ex['SlideportVersion'] == '1.3'
    assert ex['MosaicDownsample'] == 64 and ex['MosaicFlipH']
    assert len(data['tiles']) == (3 if image == '1604831' else 19)
    from gateway import Client, HMS
    client = Client(HMS)
    try:
        client.request(f'/webclient/?show=image-{image}', 'page')
        if image == '1604831':
            from verify_1604831 import verify
            verify(story, client.request('/webgateway/get_rois_json/1604831/', kind='rois'))
        else:
            from verify_1917571 import verify
            verify(story, client.request('/pathviewer/viewer/1917571/multichannelgroups'))
    finally:
        client.close()
    tab = browser.new_page(offline=True)
    tab.on('pageerror', lambda exc: errors.append(str(exc)))
    tab.goto(story.as_uri())
    tab.wait_for_function('()=>!!im&&!dirty&&!waiting&&!missing&&flipH')
    if image == '1604831':
        assert tab.evaluate("marks.filter(m=>m.omero?.kind==='rectangle').length") == 3
    for i, group in enumerate(ex['Groups']):
        tab.select_option('#groups', str(i))
        tab.wait_for_function('()=>!dirty&&!waiting&&!missing')
        actual = tab.evaluate('groups[group].ids.map(i=>layers[i].on)')
        assert actual == group['MosaicChannelActive'], group['Name']
    assert not errors, errors
    print('PASS: downloaded HTML reopened offline and group visibility matched')
    tab.close()


def main(mode):
    folder = Path(os.environ['RUNNER_TEMP']) / 'Slideport release' / 'Slideport'
    assert sys.platform == 'win32' and (folder / 'Start Slideport.cmd').is_file()
    sys.path.insert(0, str(folder))
    with TemporaryDirectory() as tmp, sync_playwright() as pw:
        work = Path(tmp)
        with launcher(folder, work) as url:
            browser = pw.chromium.launch(channel='chrome', headless=True)
            try:
                print('Testing in Chrome', browser.version)
                if mode == 'offline':
                    from viewer_smoke import run
                    run(work, browser, SimpleNamespace(url=url))
                else:
                    public_export(browser, url, work, mode)
            finally:
                browser.close()


if __name__ == '__main__':
    main(sys.argv[1])
