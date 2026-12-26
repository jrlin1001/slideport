"""Verify an unedited Slideport 1.2 story against public HMS image 1604831.

The HTML stays on this computer. Only ROI metadata is requested after opening
the public session. A changed public annotation can cause a mismatch.
"""
import argparse
import json
from pathlib import Path

from gateway import Client, HMS
from verify_1917571 import require


def verify(path, rows):
    marker = b'<script id="payload" type="application/json">'
    with path.open('rb') as stream:
        prefix = stream.read(17_000_000)
    require(marker in prefix, 'Mosaic header')
    ex = json.loads(prefix.split(marker, 1)[1].split(b'</script>', 1)[0])['exhibit']
    require(ex.get('PathViewerGroupSet') == '54604', 'saved configuration')
    require(ex['MosaicRegion'] == dict(x=0, y=0, w=34807, h=33351), 'source frame')
    group, = ex['Groups']
    wp, = ex['Stories'][0]['Waypoints']
    require(group['OMEROChannelNumbers'] == [1, 2, 3], 'RGB membership')
    require(group['DisplayWindows'] == [[0, 255]]*3, 'display windows')
    require(group['Colors'] == ['FF0000', '00FF00', '0000FF'], 'RGB order')
    require(group['MosaicChannelActive'] == [True]*3, 'visibility')
    report = ex['SlideportROIReport']
    require(report['imported'] == report['total'] == 3 and report['skipped'] == 0, 'import report')
    shapes = {(str(r['id']), str(s['id'])): s for r in rows for s in r['shapes']}
    boxes, metadata = wp['Overlays'], wp['MosaicRegionInfo']['box']
    require(len(shapes) == len(boxes) == len(metadata) == 3, 'rectangle count')
    factor = ex['Images'][0]['Height'] * ex['MosaicDownsample']
    errors = []
    for box, item in zip(boxes, metadata):
        attr = item['omero']
        key = (attr['roi'], attr['shape'])
        require(key in shapes, 'ROI and shape IDs')
        source = shapes.pop(key)
        require(source['type'].lower() == attr['kind'] == 'rectangle', 'shape type')
        for k in ('x', 'y', 'width', 'height'):
            errors.append(abs(box[k]*factor - source[k]))
        for name, k in [('stroke', 'strokeColor'), ('fill', 'fillColor'), ('alpha', 'strokeAlpha'),
                        ('opacity', 'fillAlpha'), ('width', 'strokeWidth')]:
            require(source[k] == attr[name], k)
    require(max(errors) < 1e-5, 'geometry')
    print(f'PASS   3 RGB channels, 3 rectangles, IDs and styles. Max error {max(errors):.3g} source pixels.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('html', type=Path)
    args = parser.parse_args()
    client = Client(HMS)
    try:
        client.request('/webclient/?show=image-1604831', 'page')
        verify(args.html, client.request('/webgateway/get_rois_json/1604831/', kind='rois'))
    finally:
        client.close()
