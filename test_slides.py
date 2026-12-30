"""Offline checks for temporary local-slide storage."""
from io import BytesIO
import json
import unittest

from gateway import Problem
import slides


def payload(kind, entries):
    header = json.dumps(dict(kind=kind, files=[[name,len(b)] for name,b in entries])).encode()
    return len(header).to_bytes(4,'big') + header + b''.join(b for name,b in entries)


class Staging(unittest.TestCase):
    def setUp(self):
        self.local = slides.LocalSlide()
        self.addCleanup(self.local.close)

    def stage(self, body):
        return slides.stage(BytesIO(body), len(body), self.local.root)

    def test_vsi_layout_and_cleanup(self):
        root = self.local.root
        self.assertEqual(self.stage(payload('vsi', [('',b'main'), ('stack1/frame_t.ets',b'pixels')])), 'vsi')
        self.assertEqual((root/'source.vsi').read_bytes(), b'main')
        self.assertEqual((root/'_source_/stack1/frame_t.ets').read_bytes(), b'pixels')
        self.local.close()
        self.assertFalse(root.exists())

    def test_reject_paths(self):
        for path in ['../bad.ets', '/stack1/other.ets', 'stack1/../../other.ets', 'stack1/CON.ets',
                     'stack1/file.exe', 'stack1/a:ads.ets', 'stack1/..\\other.ets']:
            with self.subTest(path=path), self.assertRaises(Problem):
                self.stage(payload('vsi', [('',b'a'),(path,b'b')]))
        self.assertEqual(list(self.local.root.iterdir()), [])

    def test_reject_short_or_unknown(self):
        for body in [payload('svs',[('',b'abc')])[:-1], payload('other',[('',b'x')]),
                     payload('qptiff',[('',b'a'),('stack0/a.ets',b'x')])]:
            with self.assertRaises(Problem):
                self.stage(body)
