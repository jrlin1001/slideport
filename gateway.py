"""Read-only client for the OMERO.web JSON API and WebGateway."""
import json
import math
import re
import ssl
import time
from http.client import HTTPException
from http.cookiejar import CookieJar
from urllib.parse import parse_qs, urlencode, urlsplit
from urllib.request import build_opener, Request, HTTPCookieProcessor, HTTPRedirectHandler
from urllib.error import HTTPError, URLError

HMS = 'https://omero.hms.harvard.edu'


class Problem(Exception):
    """An actionable, non-secret error suitable for the UI."""


def check(ok, detail):
    if not ok:
        raise Problem(detail)


def origin(value):
    u = urlsplit(value)
    check(u.scheme == 'https' and re.fullmatch(r'[a-zA-Z0-9.-]+(?::[0-9]{1,5})?', u.netloc)
          and u.path in ('', '/') and not u.query and not u.fragment and u.port != 0,
          'Configure an HTTPS OMERO.web origin, e.g. https://omero.example.org.')
    return 'https://' + u.netloc.lower()


def image_id(base, source):
    source = source.strip()
    if re.fullmatch(r'[1-9]\d{0,17}', source):
        return int(source)
    u = urlsplit(source)
    check(u.scheme == 'https' and 'https://' + u.netloc.lower() == base,
          'Use an image link on the selected HTTPS server or enter its numeric image ID.')
    ids = set()
    for part in [u.query, u.fragment.split('?', 1)[-1]]:
        q = parse_qs(part)
        for field in ('show', 'slide', 'image', 'images', 'imageId', 'image_id'):
            for value in q.get(field, []):
                if field == 'show':
                    ids.update(re.findall(r'(?:^|[|,])image-(\d+)(?=$|[|,])', value))
                else:
                    ids.update(x for x in re.split('[,|]', value) if x.isdigit())
    m = re.search(r'/(?:img_detail|images?|viewer|vanilla-viewer|pathviewer)/(\d+)(?:/|$)', u.path)
    if m:
        ids.add(m[1])
    check(len(ids) == 1 and re.fullmatch('[1-9][0-9]{0,17}', next(iter(ids))),
          'Expected one image. Paste an OMERO.web or PathViewer link, or enter a single image ID.')
    return int(ids.pop())


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def safe_name(s):
    return re.sub(r'[\x00-\x1f<>]', ' ', str(s or '')).strip()[:160]


def number(v):
    check(type(v) in (int, float) and math.isfinite(v), 'Invalid display range.')
    return str(int(v)) if int(v) == v else str(v)


def metadata(d, ident):
    check(d.get('id') == ident, 'The server returned a different image. Check the image ID.')
    size = d['size']
    w, h = int(size['width']), int(size['height'])
    tiled = bool(d.get('tiles'))
    ts = d.get('tile_size') or {}
    tw, th = (int(ts.get('width', 1024)), int(ts.get('height', 1024))) if tiled else (w, h)
    check(0 < w and 0 < h and 0 < tw <= 8192 and 0 < th <= 8192 and tw*th <= 16777216,
          'Unsupported tile dimensions. A large image needs a tiled OMERO pyramid.')
    res = (d.get('resolutions') if tiled else None) or {'0': dict(sizeX=w, sizeY=h)}
    levels = []
    for k, r in sorted(res.items(), key=lambda p: int(p[0])):
        x, y = int(r['sizeX']), int(r['sizeY'])
        check(0 < x <= w and 0 < y <= h and 0 <= int(k) <= 50, 'Invalid pyramid dimensions.')
        scale = w / x
        if abs(scale - round(scale)) <= .002 * scale:
            scale = round(scale)
        levels.append(dict(index=int(k), width=x, height=y, scale=scale,
                           count=math.ceil(x/tw)*math.ceil(y/th)))
    check(0 < len(d['channels']) == size['c'] <= 512, 'Expected 1–512 image channels.')
    channels = []
    cycle = 0
    for n, c in enumerate(d['channels'], 1):
        name = safe_name(c.get('label')) or f'Channel {n}'
        if re.fullmatch(r'(?:Hoechst|DAPI|DNA)[\s_-]*\d*', name, re.I):
            cycle += 1
        rgb = str(c.get('color', '')).lstrip('#')
        color = rgb if re.fullmatch('[0-9a-fA-F]{6}', rgb) else 'FFFFFF'
        lo, hi = c['window']['start'], c['window']['end']
        number(lo); number(hi)
        channels.append(dict(n=n, name=name, color=color, lo=lo, hi=hi,
                             active=bool(c.get('active')), cycle=max(cycle, 1),
                             approx=color != rgb or bool(c.get('reverseIntensity') or c.get('inverted'))
                             or c.get('family', 'linear') != 'linear' or c.get('coefficient', 1) != 1))
    for c in channels:
        c['group'] = 'Cycle'+str(c.pop('cycle')) if cycle > 1 else 'Group '+str((c['n']-1)//5+1)
    px = d.get('pixel_size') or {}
    a, b = px.get('x'), px.get('y')
    calibrated = a and b and a > 0 and math.isclose(a, b, rel_tol=0.001)
    r = d.get('rdefs') or {}
    return dict(id=ident, name=safe_name(d.get('meta', {}).get('imageName')) or f'Image {ident}',
                channels=channels, levels=levels, inferred=cycle > 1,
                tiled=tiled, tw=tw, th=th, width=w, height=h, mpp=a if calibrated else None,
                nz=size['z'], nt=size['t'], z=int(r.get('defaultZ') or 0), t=int(r.get('defaultT') or 0))


GROUP_NS = 'glencoesoftware.com/pathviewer/channel/settings'


def setting_id(source):
    u = urlsplit(source.strip())
    values = {v for part in (u.query, u.fragment.split('?', 1)[-1])
              for v in parse_qs(part, keep_blank_values=True).get('cgs', [])}
    if not values:
        return None
    check(len(values) == 1 and re.fullmatch('[1-9][0-9]{0,17}', next(iter(values))),
          'Use a single positive PathViewer group set ID (cgs).')
    return values.pop()


def decode_groups(annotation, channels):
    """Resolve zero-based membership in saved order, independently of settings keys."""
    raw = json.loads(annotation['textValue'])
    check(isinstance(raw['groups'], list) and 0 < len(raw['groups']) <= 512,
          'Invalid PathViewer group count.')
    groups, used, names = [], set(), set()
    for entry in raw['groups']:
        check(isinstance(entry['name'], str) and isinstance(entry['channels'], list),
              'Invalid PathViewer group.')
        if not entry['channels']:
            continue
        unnamed = entry['name'] == '\x00'
        base = 'Unassigned' if unnamed else safe_name(entry['name'])
        check(base, 'A PathViewer group has an invalid name.')
        label = base
        suffix = 1
        while label in names:
            suffix += 1
            label = base[:150] + f' ({suffix})'
        names.add(label)
        members = []
        settings = entry.get('channelSettings') or {}
        seen = set()
        for idx in entry['channels']:
            check(type(idx) is int and 0 <= idx < len(channels) and idx not in seen,
                  'Invalid PathViewer channel membership.')
            seen.add(idx)
            used.add(idx)
            base_ch = channels[idx]
            custom = settings.get(str(idx), {})
            win = custom.get('window') or {}
            lo, hi = win.get('start', base_ch['lo']), win.get('end', base_ch['hi'])
            number(lo)
            number(hi)
            rgb = str(custom.get('color', base_ch['color'])).removeprefix('#')
            active = custom.get('active', base_ch['active'])
            check(type(active) is bool and lo < hi and re.fullmatch('[a-fA-F0-9]{6}', rgb),
                  'A saved color, visibility or window is invalid.')
            approx = bool(base_ch['approx'] or custom.get('lut') or custom.get('coefficient', 1) != 1
                          or custom.get('inverted') or custom.get('reverseIntensity')
                          or custom.get('family', 'linear') != 'linear')
            members.append(dict(n=idx+1, color=rgb.upper(), lo=lo, hi=hi, active=active, approx=approx))
        groups.append(dict(name=label, unnamed=unnamed, members=members))
    check(len(used) == len(channels), 'The PathViewer group set omits image channels.')
    check(sum(len(g['members']) for g in groups) <= 1024, 'Too many channel memberships.')
    return dict(id=str(annotation['id']), groups=groups)


def group_sets(result, channels, requested):
    candidates = [a for a in result.get('annotations', [])
                  if a.get('ns') == GROUP_NS and (requested is None or str(a.get('id')) == requested)]
    if requested and not candidates:
        raise Problem(f'PathViewer group set {requested} was not returned for this image. Check the link and access.')
    sets = []
    for a in candidates:
        check(re.fullmatch('[1-9][0-9]{0,17}', str(a['id'])), 'Invalid group set identifier.')
        try:
            sets.append(decode_groups(a, channels))
        except (ValueError, KeyError, AttributeError, TypeError, RecursionError, Problem) as exc:
            raise Problem(f"Could not read group set {a['id']}. Check its saved settings in PathViewer.") from exc
    check(len({s['id'] for s in sets}) == len(sets), 'Ambiguous PathViewer group set ID.')
    return sets


class Client:
    def __init__(self, base):
        self.base = origin(base)
        self.jar = CookieJar()
        self.http = build_opener(NoRedirect(), HTTPCookieProcessor(self.jar))
        self.private = False

    def request(self, path, kind='json', form=None, csrf=None, timeout=40):
        headers = {'Accept': '*/*', 'User-Agent': 'Slideport/1.3'}
        body = None
        if form is not None:
            headers.update({'Referer': self.base+'/', 'X-CSRFToken': csrf})
            body = urlencode(dict(form, csrfmiddlewaretoken=csrf)).encode()
        req = Request(self.base+path, data=body, headers=headers)
        # A credential submission must never be replayed automatically.
        for attempt in range(2):
            try:
                with self.http.open(req, timeout=timeout) as r:
                    mime = r.headers.get_content_type()
                    raw = r.read(16_000_001)
                break
            except HTTPError as e:
                e.close()
                if e.code in (502, 503, 504) and body is None and attempt == 0:
                    time.sleep(.6)
                    continue
                if e.code in (401,403,404) or (form is not None and e.code == 400):
                    if form is not None:
                        raise Problem('Sign-in rejected. Check credentials and whether API login is enabled.')
                    raise Problem(f'OMERO returned {e.code}. Check access, image ID and session. Private images require sign-in.')
                if 300 <= e.code < 400:
                    raise Problem('Server redirected this request. Check the OMERO.web address and sign-in method. SSO redirects are unsupported.')
                raise Problem(f'OMERO returned HTTP {e.code}. Check the service or retry later.')
            except (OSError, URLError, HTTPException) as e:
                if isinstance(getattr(e, 'reason', e), ssl.SSLError):
                    raise Problem('TLS verification failed. Check the server certificate.')
                if body is not None or attempt:
                    raise Problem('Could not reach OMERO. Check the server, network and VPN, then retry.')
                time.sleep(.6)
        check(len(raw) <= 16_000_000, 'Server response too large. Try a smaller level.')
        if kind == 'page':
            return
        if kind == 'jpeg':
            check(mime == 'image/jpeg', 'Expected a JPEG. Check the image permissions and session.')
            return raw
        check(mime in ('application/json','text/json','text/plain'),
              'Expected OMERO JSON. Check API access or sign in with an OMERO account.')
        try:
            result = json.loads(raw)
        except ValueError:
            raise Problem('Invalid OMERO JSON response. Check your OMERO.web address.')
        check(isinstance(result, list if kind == 'rois' else dict), 'Unexpected OMERO API response.')
        return result

    def servers(self):
        values = self.request('/api/v0/servers/')['data']
        choices = [dict(id=int(s['id']), name=safe_name(s.get('server')) or 'OMERO') for s in values]
        check(choices, 'No OMERO servers are available at this address.')
        return choices

    def login(self, username, password, server):
        check(username.strip() and password, 'Enter your OMERO username and password.')
        csrf = self.request('/api/v0/token/')['data']
        response = self.request('/api/v0/login/', form=dict(username=username.strip(), password=password,
                                server=int(server)), csrf=csrf)
        check(response.get('success') is True and response.get('eventContext', {}).get('userId') is not None,
              'OMERO sign-in failed. Check the server, account and password. SSO-only logins require a supported temporary password.')
        self.private = True
        return safe_name(response['eventContext'].get('userName') or username)

    def close(self):
        try:
            if self.private:
                self.private = False
                csrf = next((c.value for c in self.jar if c.name == 'csrftoken'), None)
                if not csrf:
                    csrf = self.request('/api/v0/token/', timeout=5)['data']
                self.request('/webclient/logout/', kind='page', form={}, csrf=csrf, timeout=5)
        except Exception:
            pass  # Redirect responses are deliberately not followed, even on logout.
        finally:
            self.jar.clear()

    def inspect(self, source):
        ident = image_id(self.base, source)
        requested = setting_id(source)
        if not self.private:
            self.request(f'/webclient/?show=image-{ident}', 'page')
        d = self.request(f'/webgateway/imgData/{ident}/')
        check('channels' in d, 'Image unavailable. Check the ID and your group permissions.')
        info = metadata(d, ident)
        try:
            result = self.request(f'/pathviewer/viewer/{ident}/multichannelgroups', timeout=20)
        except Problem as exc:
            if requested:
                raise Problem(f'Cannot load requested PathViewer set {requested}. {exc}') from None
            info['groupWarning'] = 'PathViewer groups could not be retrieved. Verify the suggested groups.'
            result = {}
        info['groupSets'] = group_sets(result, info['channels'], requested)
        info['selectedSet'] = requested or (info['groupSets'][0]['id'] if len(info['groupSets']) == 1 else None)
        return info

    def tile(self, info, level, z, t, channel, x, y):
        c = str(channel['n'])+'|'+number(channel['lo'])+':'+number(channel['hi'])+'$'+channel['color']
        query = dict(c=c, m='g', p='normal', ia=0, q=0.9)
        method = 'render_image'
        if info['tiled']:
            method = 'render_image_region'
            query['tile'] = ','.join(map(str, [level, x, y, info['tw'], info['th']]))
        return self.request(f"/webgateway/{method}/{info['id']}/{z}/{t}/?"+urlencode(query,safe='|$:,'), 'jpeg')
