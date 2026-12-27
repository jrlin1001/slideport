"""Offline ROI fixtures. No private data, network or external dependencies."""
import json
import unittest
from unittest.mock import Mock

from annotations import fetch_rois, normalize, read_pages, summary
from gateway import metadata, Problem
from portable import encode_json
from story import plan
from test_slideport import stub_data


def sample_shapes():
    return [
        dict(id=1, type='Rectangle', x=1, y=2, width=3, height=2, textValue='Area A',
             strokeColor='#112233', strokeAlpha=.5, fillColor='#4400aa', fillAlpha=.2),
        dict(id=2, type='Ellipse', x=6, y=3, radiusX=1, radiusY=2),
        dict(id=3, type='Polygon', points='1,1 2,1 2,3 1,1'),
        dict(id=4, type='Polyline', points='M1,2 L3,2 L4,4', markerStart='Arrow'),
        dict(id=5, type='Line', x1=2, y1=3, x2=6, y2=6, markerEnd='Arrow'),
        dict(id=6, type='Point', x=2, y=4),
        dict(id=7, type='Label', x=2, y=4, textValue='Lymphocytes')]


class AnnotationTests(unittest.TestCase):
    def setUp(self):
        self.info = metadata(stub_data(), 10)
        self.opts = dict(title='Demo', level=0, z=0, t=0, channels=self.info['channels'], includeROIs=True)

    def story(self, shapes, **options):
        row = dict(id=11, shapes=shapes, name='Field A', description='Review </script> region',
                   owner={'firstName':'Sample', 'lastName':'Reviewer'}, category='Tumor')
        self.info['_rois'] = normalize([row], self.info, 'test')
        return plan(self.info, {**self.opts, **options})[0]

    def test_shapes_and_privacy(self):
        story = self.story(sample_shapes())
        self.assertEqual(story['SlideportROIReport']['imported'], 7)
        self.assertEqual(story['SlideportROIReport']['copies'], 14)
        self.assertNotIn('Sample Reviewer', json.dumps(story))
        self.assertNotIn(b'</script>', encode_json(story))
        for w in story['Stories'][0]['Waypoints']:
            self.assertAlmostEqual(w['Overlays'][0]['width']*7, 3)
            self.assertEqual(len(w['MosaicEllipses']), 1)
            self.assertEqual(len(w['MosaicPolygons'][0]), 3)
            m = w['MosaicRegionInfo']['box'][0]
            self.assertEqual((m['layer'], m['category'], m['name']), ('Tumor', 'Tumor', 'Field A'))
            self.assertEqual(m['omero']['description'], 'Review </script> region')
            self.assertEqual(m['omero']['label'], 'Area A')
            self.assertEqual(m['omero']['opacity'], .2)
            self.assertEqual(m['omero']['alpha'], .5)
            paths = w['MosaicPaths']
            self.assertEqual([p['type'] for p in paths], ['polyline','line','point'])
            self.assertEqual([p['omero']['shape'] for p in paths], ['4','5','6'])
            self.assertEqual(paths[0]['points'], [[1/7,2/7],[3/7,2/7],[4/7,4/7]])
            self.assertTrue(paths[0]['omero']['start'])
            self.assertTrue(paths[1]['omero']['end'] and paths[1]['head'])
            self.assertEqual(paths[2]['points'], [[2/7,4/7]])
            self.assertEqual(w['MosaicMarkOrder'], ['box','ellipse','polygon','polyline','line','point','arrow'])
            self.assertEqual(len(w['Arrows']), 1)
            self.assertEqual(w['Arrows'][0]['Text'], 'Lymphocytes')

    def test_orientation(self):
        ex = self.story(sample_shapes(), flipH=True, flipV=True)
        self.assertTrue(ex['MosaicFlipH'] and ex['MosaicFlipV'])
        self.assertEqual(ex['Stories'], self.story(sample_shapes())['Stories'])
        self.assertEqual(ex['PixelsPerMicron'], 2)
        with self.assertRaises(Problem):
            self.story([], flipH='false')

    def test_layers(self):
        opts = dict(layer='author', authors=True)
        ex = self.story(sample_shapes(), roiOptions=opts)
        w = ex['Stories'][0]['Waypoints'][0]
        self.assertEqual(w['MosaicRegionInfo']['box'][0]['layer'], 'Sample Reviewer')
        self.assertEqual(w['Arrows'][0]['MosaicAuthor'], 'Sample Reviewer')
        with self.assertRaises(Problem):
            self.story(sample_shapes(), roiOptions=dict(layer='author'))
        ex = self.story(sample_shapes(), roiOptions=dict(layer='single'))
        self.assertEqual(ex['Stories'][0]['Waypoints'][0]['Arrows'][0]['MosaicLayer'], 'OMERO')

    def test_opt_out(self):
        ex = self.story(sample_shapes(), includeROIs=False)
        self.assertNotIn('SlideportROIReport', ex)
        self.assertNotIn('Field A', json.dumps(ex))
        for w in ex['Stories'][0]['Waypoints']:
            self.assertFalse(w['Arrows'] or w['Overlays'] or w.get('MosaicPaths'))
            self.assertNotIn('MosaicRegionInfo', w)

    def test_json_pagination_and_native_style(self):
        fake = Mock()
        shape = {'@type':'http://www.openmicroscopy.org/Schemas/OME/2016-06#Rectangle',
                 '@id':18, 'X':1, 'Y':2, 'Width':4, 'Height':1, 'StrokeColor':-16777088,
                 'StrokeWidth':{'Value':3}, 'Text':'Test', 'TheZ':0,
                 'Transform':dict(A00=1,A01=0,A02=1,A10=0,A11=1,A12=1)}
        fake.request.side_effect = [
            dict(data=[{'@id':i,'shapes':[shape],'omero:details':{'owner':{'FirstName':'Test'}}}],
                 meta=dict(totalCount=2,offset=i,limit=1,next='https://other.example/')) for i in range(2)]
        d = fetch_rois(fake, self.info)
        self.assertEqual(d['source'], 'OMERO JSON API')
        self.assertEqual(d['rois'], 2)
        self.assertEqual(fake.request.call_args.args[0], '/api/v0/m/rois/?image=10&limit=100&offset=1')
        m = d['marks'][0]
        self.assertEqual(m['points'], [[2,3],[6,4]])
        self.assertEqual((m['stroke'],m['width'],m['name'],m['author']), ('#ff0000',3,'Test','Test'))
        self.assertAlmostEqual(m['alpha'], 128/255)

    def test_webgateway_fallback_and_failure(self):
        fake = Mock()
        fake.request.side_effect = [Problem('403'), [dict(id=1,shapes=[sample_shapes()[5]])]]
        data = fetch_rois(fake, self.info)
        self.assertEqual(summary(data)['unnamed'], 1)
        self.assertEqual(data['marks'][0]['name'], 'ROI 1')
        self.assertEqual(data['source'], 'OMERO WebGateway')
        fake.request.side_effect = [Problem('403'), Problem('403')]
        self.info['_rois'] = fetch_rois(fake,self.info)
        self.assertEqual(self.info['_rois']['source'], 'Unavailable')
        with self.assertRaises(Problem):
            plan(self.info, self.opts)
        self.assertTrue(plan(self.info, {**self.opts, 'includeROIs':False}))

    def test_bad_page(self):
        fake = Mock()
        fake.request.return_value = dict(data=[{'@id':1}], meta=dict(totalCount=2))
        with self.assertRaises(Problem):
            read_pages(fake, 10)
        fake.request.return_value = dict(data=[], meta=dict(totalCount=10001))
        with self.assertRaises(Problem):
            read_pages(fake, 10)

    def test_plane_and_channel_filtering(self):
        self.info['nt'] = 2
        box = sample_shapes()[0]
        ex = self.story([dict(box, theZ=1),dict(box,id=2,theT=1),dict(box,id=3,theC=0),
                         dict(box,id=4,theC=2),dict(box,id=5,theC=-1)],channels=self.info['channels'][:2])
        r = ex['SlideportROIReport']
        self.assertEqual((r['imported'],r['skipped'],r['copies']), (2,3,2))
        self.assertIn('excluded channel', r['details'][-1])

    def test_transformed_shapes(self):
        shapes = [dict(s,transform='matrix(0,1,-1,0,7,0)') for s in sample_shapes()[:2]]
        ex = self.story(shapes)
        a,b = ex['Stories'][0]['Waypoints'][0]['MosaicPolygons']
        self.assertEqual(a[0], [5/7,1/7])
        self.assertEqual(len(b), 128)
        self.assertTrue(any('128-vertex' in v for v in ex['SlideportROIReport']['details']))

    def test_legacy_and_svg_polygons(self):
        shapes = [dict(type='Polygon', id=10, points='points[1,1, 2,1, 2,3] points1[1,1, 2,1, 2,3]'),
                  dict(type='Polygon', id=11, points='M 1 1 L 2 1 L 2 3 z')]
        a,b = self.story(shapes)['Stories'][0]['Waypoints'][0]['MosaicPolygons']
        self.assertEqual(a,b)
        self.assertEqual(len(a),3)

    def test_invalid_inputs(self):
        box = sample_shapes()[0]
        bad = [dict(type='Mask'),dict(type='Novel'),dict(box,width=0),dict(box,x=12),
               dict(box,x=float('nan')),dict(box,theZ=2),dict(type='Polygon',points='1,1 2,2'),
               dict(box,transform='bad'),box,box]
        report = self.story(bad)['SlideportROIReport']
        self.assertEqual((report['imported'],report['skipped']), (1,len(bad)-1))
        self.assertIn('mask',report['details'][0])
        self.assertIn('duplicate', report['details'][-1])


if __name__ == '__main__':
    unittest.main()
