"""Compare a Slideport HTML with the public PathViewer group set 120759.

Run python verify_1917571.py PATH_TO_STORY.html from the application folder.
Only the two public HMS metadata requests are made. No HTML is uploaded or run.
"""
from pathlib import Path
import argparse
import json
from gateway import Client, HMS, GROUP_NS


def require(ok, field):
    if not ok:
        raise ValueError('Mismatch in '+field)


def verify(path, response):
    with path.open('rb') as f:
        fragment = f.read(17_000_000)
    marker = b'<script id="payload" type="application/json">'
    require(marker in fragment, 'Mosaic header')
    doc = json.loads(fragment.split(marker,1)[1].split(b'</script>',1)[0])
    ex = doc['exhibit']
    require(ex.get('PathViewerGroupSet') == '120759', 'saved configuration')
    results = [a for a in response['annotations'] if a.get('ns') == GROUP_NS and str(a['id'])=='120759']
    require(len(results)==1, 'public PathViewer annotation')
    source = json.loads(results[0]['textValue'])['groups']
    source = [g for g in source if g['channels']]
    waypoints = ex['Stories'][0]['Waypoints']
    require(len(source)==len(waypoints)==len(ex['Groups'])==5, 'number of groups')
    layers = ex['Channels']
    require({c['OMEROChannelNumber'] for c in layers} == set(range(1,20)), 'image channel numbers')
    checks = 0
    for group, out, wp in zip(source, ex['Groups'],waypoints):
        name = 'Unassigned' if group['name']=='\x00' else group['name']
        require(name == out['Name'] == wp['Name'] == wp['Group'], 'group name or order')
        require(out['OMEROChannelNumbers']==[i+1 for i in group['channels']], name+' membership')
        require(len(out['Channels'])==len(group['channels']),name+' count')
        for k,i in enumerate(group['channels']):
            config = group['channelSettings'][str(i)]
            pos = next(j for j,c in enumerate(layers) if c['Name']==out['Channels'][k])
            plane,layer = layers[pos],wp['MosaicLayers'][pos]
            label = f"{name} channel {i+1}"
            require(plane['OMEROChannelNumber']==i+1,label+' source')
            window = config['window']
            require(plane['DisplayWindow']==out['DisplayWindows'][k]==[window['start'],window['end']],label+' range')
            require('#'+out['Colors'][k]==layer['color']==config['color'].upper(),label+' color')
            require(out['MosaicChannelActive'][k]==layer['on']==config['active'],label+' visibility')
            checks += 1
        require(sum(out['MosaicChannelActive'])==sum(l['on'] for l in wp['MosaicLayers']), name+' extra layers')
        print(f"{name}   {len(group['channels'])} memberships matched")
    require(checks==22, 'total membership count')
    print('PASS   19 markers, 22 memberships, 5 waypoints')


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('html',type=Path)
    client=Client(HMS)
    args=p.parse_args()
    try:
        client.request('/webclient/?show=image-1917571','page')
        verify(args.html,client.request('/pathviewer/viewer/1917571/multichannelgroups'))
    finally:
        client.close()
