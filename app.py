"""Slideport • launch a single-user browser interface on loopback only."""
import argparse
import base64
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import secrets
import shutil
import tempfile
import threading
import time
from urllib.parse import parse_qs
import webbrowser

from gateway import Client, HMS, Problem, check, origin
from annotations import fetch_rois, summary
from story import convert, plan, MAX_TILES, dimensions

STATIC = Path(__file__).resolve().parent/'static'
TTL = 20*60


class Session:
    def __init__(self, client, account):
        self.client = client
        self.account = account
        self.lock = threading.RLock()
        self.last = time.monotonic()
        self.temp = tempfile.TemporaryDirectory(prefix='slideport-')
        self.output = Path(self.temp.name)/'story.html'
        self.stop = threading.Event()
        self.state = dict(state='idle')
        self.info = None
        self.closed = False
        self.worker = None

    def update(self, **values):
        with self.lock:
            self.state.update(values)

    def work(self, prepared):
        error = None
        try:
            convert(self.client, self.info, prepared, self.output, self.stop, self.update)
        except Problem as e:
            error = str(e)
        except OSError:
            error = 'Unable to write temporary files. Check available disk space and permissions.'
        except Exception:
            error = 'Conversion failed. Verify the image metadata and display settings.'
        with self.lock:
            self.last = time.monotonic()
            if error or self.stop.is_set():
                self.output.unlink(missing_ok=True)
                self.update(state='error', message='Canceled.' if self.stop.is_set() else error)
            else:
                self.update(state='done', phase='Ready', bytes=self.output.stat().st_size,
                            roiReport=prepared[0].get('SlideportROIReport'))

    def command(self, action, data):
        with self.lock:
            check(not self.closed, 'Session ended. Connect again.')
            self.last = time.monotonic()
            if action == 'status':
                return self.state.copy()
            if action == 'cancel':
                self.stop.set()
                return {}
            check(self.state['state'] != 'running', 'Wait for this export or cancel it first.')
            if action == 'inspect':
                info = self.client.inspect(data['source'])
                info['_rois'] = fetch_rois(self.client, info)
                self.info = info
                self.output.unlink(missing_ok=True)
                self.state = dict(state='idle')
                public = {k:v for k,v in info.items() if k!='_rois'}
                public['roiSummary'] = summary(info['_rois'])
                return public
            check(self.info and data.get('id') == self.info['id'], 'Load the image again.')
            if action == 'preview':
                raw = self.client.request(f"/webgateway/render_thumbnail/{self.info['id']}/640/", 'jpeg', timeout=12)
                w,h = dimensions(raw)
                check(0 < w*h <= 4000000, 'Preview unavailable.')
                return dict(jpeg=base64.b64encode(raw).decode())
            if action == 'export':
                prepared = plan(self.info, data)
                self.output.unlink(missing_ok=True)
                self.stop.clear()
                self.state = dict(state='running',phase='Preparing',count=0,total=0,size=0)
                self.worker = threading.Thread(target=self.work,args=(prepared,),daemon=True)
                self.worker.start()
                return self.state.copy()
            raise Problem('Unknown operation.')

    def close(self):
        self.stop.set()
        with self.lock:
            self.closed = True
        if self.worker:
            self.worker.join()
        try:
            self.temp.cleanup()
        finally:
            self.client.close()


class Server(ThreadingHTTPServer):
    def __init__(self, hosts, port=0, factory=Client):
        self.factory = factory
        self.hosts = hosts
        self.sessions = {}
        self.guard = threading.Lock()
        self.expire_at = 0
        super().__init__(('127.0.0.1',port), Handler)
        self.host = '127.0.0.1:'+str(self.server_port)
        self.url = 'http://'+self.host

    def service_actions(self):
        now = time.monotonic()
        if now > self.expire_at:
            self.expire_at = now+15
            with self.guard:
                for key,s in list(self.sessions.items()):
                    if now-s.last > TTL and s.state['state'] != 'running':
                        del self.sessions[key]
                        threading.Thread(target=s.close, daemon=True).start()

    def server_close(self):
        super().server_close()
        with self.guard:
            expired = list(self.sessions.values())
            self.sessions.clear()
        for session in expired:
            session.close()

    def session(self,key):
        with self.guard:
            check(key in self.sessions, 'Session ended. Reconnect to OMERO.')
            return self.sessions[key]

    def api(self, action, data, key):
        if action == 'config':
            return dict(hosts=self.hosts,maxTiles=MAX_TILES)
        if action in ('connect','servers'):
            base = data['base']
            check(base in self.hosts, 'Select a configured HTTPS server.')
            client = self.factory(base)
            try:
                if action == 'servers':
                    return dict(choices=client.servers())
                account = 'Public'
                if data['private']:
                    account = client.login(data['username'],data.pop('password'),data['server'])
                ticket = secrets.token_urlsafe(32)
                with self.guard:
                    check(len(self.sessions)<12, 'Too many sessions. Disconnect unused tabs.')
                    self.sessions[ticket] = Session(client, account)
                client = None
                return dict(ticket=ticket,account=account)
            finally:
                if client:
                    client.close()
        s = self.session(key)
        if action == 'disconnect':
            with self.guard:
                if self.sessions.pop(key,None):
                    threading.Thread(target=s.close,daemon=True).start()
            return {}
        return s.command(action, data)


class Handler(BaseHTTPRequestHandler):
    def log_message(self,*args):
        pass

    def headers_for(self, mime, length, status=200, filename=None):
        self.send_response(status)
        self.send_header('Content-Type',mime)
        self.send_header('Content-Length',str(length))
        self.send_header('Cache-Control','no-store')
        self.send_header('X-Content-Type-Options','nosniff')
        self.send_header('Referrer-Policy','same-origin')
        self.send_header('Content-Security-Policy',"default-src 'self'; img-src 'self' data:; object-src 'none'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'")
        if filename:
            self.send_header('Content-Disposition',f'attachment; filename="{filename}"')
        self.end_headers()

    def reply(self,obj,status=200):
        body = json.dumps(obj, allow_nan=False).encode()
        self.headers_for('application/json',len(body),status)
        self.wfile.write(body)

    def do_GET(self):
        if self.headers.get('Host') != self.server.host:
            return self.reply({},403)
        if self.path in ('/viewer.tpl', '/upgrade.js'):
            # Share the exact same bounded, local HTML reader with the offline viewer.
            data = (STATIC.parent / 'viewer.tpl').read_bytes()
            mime = 'text/plain; charset=utf-8'
            if self.path == '/upgrade.js':
                data = data.split(b'// BEGIN SLIDEPORT UPGRADE', 1)[1].split(b'// END SLIDEPORT UPGRADE', 1)[0]
                mime = 'application/javascript; charset=utf-8'
            self.headers_for(mime, len(data))
            self.wfile.write(data)
            return
        files = {'/':('index.html','text/html; charset=utf-8'),'/app.js':('app.js','application/javascript'),
                 '/app.css':('app.css','text/css'),'/mark.svg':('mark.svg','image/svg+xml')}
        if self.path not in files:
            return self.reply({},404)
        name,mime = files[self.path]
        data = (STATIC/name).read_bytes()
        self.headers_for(mime,len(data))
        self.wfile.write(data)

    def do_POST(self):
        try:
            if self.headers.get('Host') != self.server.host or self.headers.get('Origin') != self.server.url:
                return self.reply({},403)
            n = int(self.headers.get('Content-Length',0))
            check(0 < n <= 262144, 'Invalid request size.')
            raw = self.rfile.read(n)
            if self.path == '/download':
                key = parse_qs(raw.decode())['ticket'][0]
                s = self.server.session(key)
                with s.lock:
                    check(not s.closed and s.state['state']=='done','The story is no longer available.')
                    s.last = time.monotonic()
                    with s.output.open('rb') as f:
                        self.headers_for('application/octet-stream',s.output.stat().st_size,
                                         filename=f"Mosaic-OMERO-{s.info['id']}.html")
                        shutil.copyfileobj(f,self.wfile)
                return
            check(self.path.startswith('/api/') and self.headers.get_content_type() == 'application/json',
                  'Use the Slideport browser interface.')
            data = json.loads(raw)
            del raw
            self.reply(self.server.api(self.path[5:], data, self.headers.get('X-Session')))
        except Problem as e:
            self.reply(dict(error=str(e)),400)
        except (KeyError,TypeError,ValueError,IndexError,AttributeError):
            self.reply(dict(error='Unexpected OMERO response or invalid settings. Verify the image and server.'),400)
        except (BrokenPipeError,ConnectionResetError):
            pass
        except Exception:
            self.reply(dict(error='Local service error. Check temporary storage and restart the app.'),500)


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--server', action='append', help='Trusted OMERO.web HTTPS origin. Repeat to add multiple hosts.')
    p.add_argument('--no-browser', action='store_true')
    args = p.parse_args()
    try:
        config = Path(__file__).with_name('servers.txt')
        values = args.server or [s.strip() for s in config.read_text(encoding='utf-8-sig').splitlines()
                                 if s.strip() and not s.strip().startswith('#')]
        hosts = list(dict.fromkeys(origin(x) for x in (values or [HMS])))
    except (OSError,Problem,ValueError) as e:
        p.error(str(e))
    with Server(hosts) as server:
        print('Slideport 1.3    '+server.url+'\nKeep this window open. Press Ctrl+C to quit.',flush=True)
        if not args.no_browser:
            webbrowser.open(server.url)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
