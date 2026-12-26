"""Offline tests. No real credentials or OMERO connection needed."""
import io
import json
import threading
import unittest
from email.message import Message
from urllib.parse import parse_qs, urlencode
from urllib.request import HTTPSHandler, Request, urlopen
from urllib.response import addinfourl
from urllib.error import HTTPError
from unittest.mock import patch

from app import Client, Server, HMS, Problem, TTL
from gateway import origin, image_id, metadata
from story import plan, dimensions


def stub_data():
    channels = [dict(label=name, active=i>1,color='FFAA00',window=dict(start=2,end=200))
                for i,name in enumerate(['Hoechst1','CD4','Hoechst2','CD4'])]
    return dict(id=10,meta=dict(imageName='Example',imageAuthor='SECRET-OWNER'),
                channels=channels, size=dict(width=10,height=7,c=4,z=2,t=1),
                pixel_size=dict(x=.5,y=.5), tiles=True, tile_size=dict(width=10,height=7),
                resolutions={'0':dict(sizeX=10,sizeY=7)})


# Just a SOF segment and end marker for the dimensions and packaging tests.
JPEG = bytes.fromhex('ffd8ffc0000b080007000a01011100ffd9')


class Transport(HTTPSHandler):
    def __init__(self):
        self.calls=[]
        self.redirect=False

    def https_open(self, req):
        self.calls.append(req)
        h=Message()
        code=200
        path=req.selector
        if path.endswith('/token/'):
            value={'data':'csrf-1'}
            h['Set-Cookie']='csrftoken=csrf-1; Path=/; Secure'
        elif path.endswith('/login/'):
            if self.redirect:
                h['Location']='https://example.org/'
                code=307
            good=parse_qs(req.data.decode())['password'][0]=='test & password'
            value={'success':good,'eventContext':dict(userId=2,userName='tester',sessionUuid='SECRET-SESSION')}
            if good:
                h['Set-Cookie']='sessionid=SECRET-COOKIE; Path=/; Secure'
        elif path.startswith('/webgateway/imgData/'):
            value=stub_data()
        elif path.startswith('/webgateway/render_image_region/'):
            value=None
        else:
            value={}
        h['Content-Type']='application/json' if value is not None else 'image/jpeg'
        r=addinfourl(io.BytesIO(json.dumps(value).encode() if value is not None else JPEG),h,req.full_url,code)
        r.msg='demo'
        return r


def mock_client(host):
    c=Client(host)
    c.mock=Transport()
    c.mock.handler_order=100
    c.http.add_handler(c.mock)
    return c


class Tests(unittest.TestCase):
    def test_links(self):
        for s in ['10',HMS+'/webclient/?show=image-10%7Cdataset-4',HMS+'/pathviewer/viewer/#?slide=10&tabs=SD',
                  HMS+'/pathviewer/vanilla-viewer/10', HMS+'/webclient/img_detail/10/', HMS+'/iviewer/?images=10']:
            self.assertEqual(image_id(HMS,s),10)
        for s in [HMS+'/webclient/?show=dataset-10','https://other.example/iviewer/?images=10',
                  HMS+'/iviewer/?images=10,11',HMS+'/iviewer/?images=10#?slide=11','0']:
            with self.assertRaises(Problem):
                image_id(HMS,s)
        for host in ['http://test.org', 'https://foo@bar.org', HMS+'/webclient/']:
            with self.assertRaises(Problem):
                origin(host)

    def test_login_and_logout(self):
        c=mock_client(HMS)
        self.assertEqual(c.login('test','test & password',1),'tester')
        post=c.mock.calls[1]
        self.assertEqual(post.get_header('X-csrftoken'),'csrf-1')
        self.assertEqual(post.get_header('Referer'),HMS+'/')
        self.assertEqual(post.get_header('Cookie'),'csrftoken=csrf-1')
        self.assertEqual(parse_qs(post.data.decode())['server'],['1'])
        c.inspect('10')
        self.assertIn('SECRET-COOKIE',c.mock.calls[-1].get_header('Cookie'))
        self.assertEqual(len(c.mock.calls),4)
        self.assertEqual(c.mock.calls[-1].selector,'/pathviewer/viewer/10/multichannelgroups')
        c.close()
        self.assertEqual(c.mock.calls[-1].selector,'/webclient/logout/')
        self.assertEqual(len(c.jar),0)

    def test_rejection_and_redirect(self):
        for redirect in [True,False]:
            c=mock_client(HMS)
            c.mock.redirect=redirect
            with self.assertRaises(Problem) as caught:
                c.login('demo','bad-secret',1)
            self.assertNotIn('bad-secret',str(caught.exception))
            self.assertFalse(c.private)
            self.assertEqual(len(c.mock.calls),2)
            c.close()

    def test_planning(self):
        d=metadata(stub_data(),10)
        opts=dict(channels=d['channels'],title='Title',z=1,t=0,level=0)
        story,*_=plan(d,opts)
        self.assertEqual(story['MosaicStart'],1)
        self.assertEqual(len({c['Name'] for c in story['Channels']}),4)
        self.assertEqual(story['PixelsPerMicron'],2)
        self.assertEqual(len(story['Groups']),2)
        for change in [dict(channels=[]),dict(level=7),dict(z=2),dict(channels=[d['channels'][0]]*2)]:
            with self.assertRaises(Problem):
                plan(d,opts|change)
        self.assertEqual(dimensions(JPEG),(10,7))
        with self.assertRaises(Problem):
            dimensions(JPEG[:-2])

    def test_loopback_export(self):
        with Server([HMS],factory=mock_client) as srv:
            threading.Thread(target=srv.serve_forever,daemon=True).start()
            self.addCleanup(srv.shutdown)
            def post(action,data,key='',site=srv.url):
                headers={'Origin':site,'X-Session':key,'Content-Type':'application/json'}
                r=Request(srv.url+'/api/'+action, json.dumps(data).encode(), headers)
                with urlopen(r,timeout=3) as response:
                    return json.load(response)
            with self.assertRaises(HTTPError) as err:
                post('config',{},site='https://untrusted.test')
            self.assertEqual(err.exception.code,403)
            with self.assertRaises(HTTPError):
                post('connect',dict(base='https://untrusted.test',private=False))
            key=post('connect',dict(base=HMS,private=True,username='test',password='test & password',server=1))['ticket']
            with self.assertRaises(HTTPError):
                post('inspect',dict(source='10'),'invalid')
            d=post('inspect',dict(source='10'),key)
            s=srv.session(key)
            opts=dict(id=10,channels=d['channels'],title='Demo',z=0,t=0,level=0)
            post('export',opts,key)
            s.worker.join(3)
            self.assertEqual(post('status',{},key)['state'],'done')
            req=Request(srv.url+'/download',urlencode(dict(ticket=key)).encode(),{'Origin':srv.url})
            with urlopen(req,timeout=3) as response:
                doc=response.read()
            self.assertNotIn(b'SECRET-',doc)
            self.assertNotIn(b'test & password',doc)
            self.assertNotIn(key.encode(),doc)
            self.assertEqual(doc.count(b'class="mosaic-block">data:image/jpeg;base64,'),4)
            with patch('story.LIMIT',1):
                post('export',opts,key)
                s.worker.join(3)
                self.assertEqual(post('status',{},key)['state'],'error')
                self.assertFalse(s.output.exists())
            def slow(*args):
                s.stop.wait(2)
                return JPEG
            with patch.object(s.client,'tile',slow):
                post('export',opts,key)
                post('cancel',{},key)
                s.worker.join(3)
                self.assertEqual(post('status',{},key)['message'],'Canceled.')
                self.assertFalse(s.output.exists())
            s.last-=TTL+1
            srv.expire_at=0
            srv.service_actions()
            self.assertNotIn(key,srv.sessions)
            srv.shutdown()


if __name__=='__main__':
    unittest.main()
