from playwright.sync_api import sync_playwright
from pathlib import Path
import sys,threading,http.server
from RangeHTTPServer import RangeRequestHandler
if len(sys.argv)>1:
    site='https://jrlin1001.github.io/slideport/'
else:
    server=http.server.ThreadingHTTPServer(('127.0.0.1',0),RangeRequestHandler)
    threading.Thread(target=server.serve_forever,daemon=True).start()
    site=f'http://127.0.0.1:{server.server_port}/docs/'
print('Checking',site)
with sync_playwright() as p:
    b=p.chromium.launch(channel='chrome')
    t=b.new_page(viewport={'width':1360,'height':900},accept_downloads=True)
    errors=[]
    t.on('pageerror',lambda err:errors.append(str(err)))
    t.set_default_timeout(18000)
    t.goto(site+'#tour')
    v=t.locator('#tour video')
    v.wait_for()
    assert t.locator('#tour button').count()==8
    t.wait_for_timeout(650)
    t.locator('#tour').screenshot(path='player-desktop.jpg')
    def check(sec):
        btn=t.locator(f'#tour button[data-start="{sec}"]')
        btn.click()
        t.wait_for_function("""s=>{const v=document.querySelector('video');return v.readyState>=2&&!v.paused && v.currentTime>s && v.currentTime<s+4}""",arg=sec)
        assert v.evaluate('v=>v.videoWidth===1920&&v.videoHeight===1080&&Math.abs(v.duration-160)<0.1')
        t.locator(f'#tour button[data-start="{sec}"][aria-current=true]').wait_for()
        print('PASS chapter',sec)
    for s in [64,5,13,26,44,86,101,128]:check(s)
    with t.expect_download() as dl:t.locator('#tour a[download]').click()
    assert dl.value.path().read_bytes()==Path('docs/tour/slideport.mp4').read_bytes()
    print('PASS download')
    t.locator('#tour summary').click()
    t.wait_for_timeout(350)
    assert v.evaluate('v=>v.paused')
    for width in (1024,768,360):
        t.set_viewport_size({'width':width,'height':830})
        if not v.is_visible():t.locator('#tour summary').click()
        t.wait_for_timeout(250)
        assert t.locator('#tour').evaluate('e=>e.scrollWidth<=e.clientWidth+1')
        print('PASS layout',width)
    check(101)
    t.locator('#tour').screenshot(path='player-mobile.jpg')
    t.locator('#tour a[href="#roi"]').click()
    t.locator('#roi[aria-current=true]').wait_for()
    t.locator('#channels').click()
    t.locator('#channels[aria-current=true]').wait_for()
    for target in ('minerva','batch'):
        t.locator(f'#tour a[href="#{target}"]').click()
        t.wait_for_function('s=>location.hash===s',arg='#'+target)
        assert t.locator('#'+target).is_visible()
    print('PASS example links')
    t.goto(site)
    t.reload()
    assert not v.is_visible()
    t.locator('#tour summary').click()
    v.wait_for()
    assert not errors,errors
    print('PASS default and expanded states')
    b.close()
