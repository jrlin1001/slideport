"""Read-only OMERO vector annotations, normalized for a selected Mosaic plane."""
from collections import Counter
import json
import math
import re

from gateway import check, Problem

MAX_SHAPES = 10000
MAX_VERTICES = 200000
TYPES = ('rectangle', 'ellipse', 'polygon', 'polyline', 'point', 'line', 'label')
FLOAT = r'[+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[Ee][+-]?\d+)?'


def read_pages(client, image):
    """Keep pagination on the selected host, regardless of links in the response."""
    rows, ids = [], set()
    size = 0
    expected = None
    while True:
        page = client.request(f'/api/v0/m/rois/?image={image}&limit=100&offset={len(rows)}', timeout=20)
        batch = page.get('data')
        check(isinstance(batch, list), 'Invalid OMERO ROI list.')
        meta = page.get('meta', {})
        total = meta.get('totalCount')
        if total is not None:
            check(type(total) is int and total >= 0 and expected in (None, total), 'ROI count changed.')
            expected = total
        check(meta.get('offset', len(rows)) == len(rows), 'Invalid ROI page offset.')
        size += len(json.dumps(batch))
        check(size <= 32_000_000 and (expected or 0) <= MAX_SHAPES, 'ROI list too large.')
        for row in batch:
            key = row.get('@id',row.get('id'))
            check(key is not None and key not in ids, 'Invalid or repeated ROI page.')
            ids.add(key)
        rows.extend(batch)
        check(len(rows) <= MAX_SHAPES, 'ROI list too large.')
        if expected is not None:
            check(len(rows) <= expected, 'Inconsistent ROI count.')
            if len(rows) == expected:
                break
        elif not batch or (not meta.get('next') and len(batch)<int(meta.get('limit',100))):
            break
        check(batch, 'Incomplete ROI list.')
    return rows


def fields(obj):
    return {k.lower():v for k,v in obj.items()}


def text(value, length=512):
    if not isinstance(value, (str,int)):
        return ''
    return re.sub(r'[\x00-\x1f]', ' ', str(value)).strip()[:length]


def author(record):
    owner = (record.get('omero:details') or {}).get('owner') or record.get('owner') or {}
    if isinstance(owner,dict):
        d = fields(owner)
        name = ' '.join(text(d.get(k)) for k in ('firstname','lastname')).strip()
        return text(name or d.get('omename') or d.get('name') or d.get('@id') or d.get('id'),100)
    return text(owner,100)


def num(v):
    if isinstance(v,dict):
        v = v.get('Value', v.get('value'))
    if isinstance(v,bool):
        raise ValueError
    value = float(v)
    if not math.isfinite(value) or abs(value)>1e10:
        raise ValueError
    return value


def color(s, key):
    value = s.get(key+'color')
    if type(value) is int:
        rgba = value & 0xffffffff
        return f'#{rgba >> 8:06x}', (rgba & 255)/255
    if isinstance(value,str) and re.fullmatch('#?[0-9a-fA-F]{6}',value):
        return '#'+value[-6:].lower(), min(1,max(0,num(s.get(key+'alpha',1))))
    return None,0


def matrix(value):
    if value is None:
        return 1,0,0,1,0,0
    if isinstance(value,dict):
        d = fields(value)
        out = [num(d['a'+k]) for k in ('00','10','01','11','02','12')]
    else:
        m = re.fullmatch(r'matrix\(([^()]*)\)',str(value).strip())
        if not m:
            raise ValueError
        out = [num(v) for v in re.split(r'[\s,]+',m[1].strip())]
    if len(out)!=6 or abs(out[0]*out[3]-out[1]*out[2]) < 1e-15:
        raise ValueError
    return out


def vertices(value):
    if not isinstance(value,str):
        raise ValueError
    s = value.strip()
    # Older Insight files repeat the same outline in numbered point lists.
    if s.startswith('points['):
        legacy = re.fullmatch(r'points\[([^\]]+)\](?:\s+points\d+\[[^\]]*\])*', s)
        if not legacy:
            raise ValueError
        s = legacy[1]
    if s.startswith('M'):
        s = s[1:].rstrip('Zz').replace('L',' ')
    parts = re.split(r'[,\s]+',s.strip())
    if len(parts)%2 or len(parts)>MAX_VERTICES*2 or any(not re.fullmatch(FLOAT,x) for x in parts):
        raise ValueError
    return [(num(parts[i]),num(parts[i+1])) for i in range(0,len(parts),2)]


def geometry(kind,s):
    a,b,c,d,e,f = matrix(s.get('transform'))
    def point(x,y):
        return [num(a*x+c*y+e),num(b*x+d*y+f)]
    approximation = False
    if kind in ('rectangle','ellipse','point','label'):
        x,y = num(s['x']),num(s['y'])
        if kind in ('point','label'):
            return kind,[point(x,y)],False
        if kind=='rectangle':
            w,h = num(s['width']),num(s['height'])
            if min(w,h)<=0:
                raise ValueError
            pts = [point(x,y),point(x+w,y),point(x+w,y+h),point(x,y+h)]
            if b or c:
                return 'polygon',pts,False
            return 'box',[pts[0],pts[2]],False
        rx,ry = num(s['radiusx']),num(s['radiusy'])
        if min(rx,ry)<=0:
            raise ValueError
        if not (b or c):
            return 'ellipse',[point(x-rx,y-ry),point(x+rx,y+ry)],False
        return 'polygon',[point(x+rx*math.cos(i*math.pi/64),y+ry*math.sin(i*math.pi/64))
                          for i in range(128)],True
    if kind=='line':
        pts = [point(num(s['x'+i]), num(s['y'+i])) for i in ('1','2')]
    else:
        pts = [point(x,y) for x,y in vertices(s['points'])]
    if kind=='polygon' and pts and pts[0]==pts[-1]:
        pts.pop()
    if len(set(map(tuple,pts))) < (3 if kind=='polygon' else 2):
        raise ValueError
    return kind,pts,approximation


def plane(s,key,limit):
    value=s.get(key)
    if value is None or value == -1:
        return None
    number=num(value)
    if not number.is_integer() or not 0<=number<limit:
        raise ValueError
    return int(number)


def normalize(rows, info, source):
    marks, issues, warnings = [], [], []
    count=0
    coords=0
    seen=set()
    check(isinstance(rows,list) and len(rows)<=MAX_SHAPES, 'Invalid or oversized ROI list.')
    for row in rows:
        check(isinstance(row, dict), 'Invalid ROI record.')
        r=fields(row)
        rid=text(r.get('@id',r.get('id')),32)
        shapes=r.get('shapes')
        if not isinstance(shapes,list) or not shapes:
            warnings.append(f'ROI {rid} has no readable shapes.')
            continue
        for shape in shapes:
            count+=1
            check(count<=MAX_SHAPES, 'More than 10,000 shapes.')
            ref=f'ROI {rid}'
            try:
                s=fields(shape)
                sid=text(s.get('@id',s.get('id')),32)
                ref+=f' / shape {sid or count}'
                kind=str(s.get('@type',s.get('type',''))).split('#')[-1].lower()
                if kind not in TYPES:
                    issues.append(ref+(' is a raster mask.' if kind=='mask' else ' has an unsupported shape type.'))
                    continue
                if sid and (rid,sid) in seen:
                    issues.append(ref+' is a duplicate.')
                    continue
                form,pts,approx=geometry(kind,s)
                xs,ys=zip(*pts)
                if max(xs)<0 or max(ys)<0 or min(xs)>info['width'] or min(ys)>info['height']:
                    issues.append(ref+' is outside the source image.')
                    continue
                if min(xs)<0 or min(ys)<0 or max(xs)>info['width'] or max(ys)>info['height']:
                    warnings.append(ref+' crosses an image edge.')
                if approx:
                    warnings.append(ref+' uses a 128-vertex approximation for a transformed ellipse.')
                stroke,alpha=color(s,'stroke')
                fill,opacity=color(s,'fill')
                width=num(s.get('strokewidth',2))
                label=text(s.get('text',s.get('textvalue')))
                name=text(r.get('name'))
                description=text(r.get('description') or s.get('description'),4096)
                category=text(s.get('category') or r.get('category') or r.get('classification'),160)
                mark=dict(roi=rid,shape=sid,form=form,points=pts,kind=kind,
                          name=name or label or f'ROI {rid or count}', label=label,
                          unnamed=not (name or label),category=category or 'Unclassified', author=author(s) or author(r),
                          description=description,ref=ref,
                          stroke=stroke or fill or '#ffe261',alpha=alpha if stroke else (0 if fill else 1),
                          fill=fill,opacity=opacity,width=max(.1,min(width,100)),
                          start=str(s.get('markerstart','')).lower()=='arrow',
                          end=str(s.get('markerend','')).lower()=='arrow',
                          z=plane(s,'thez',info['nz']),t=plane(s,'thet',info['nt']),
                          c=plane(s,'thec',len(info['channels'])))
                coords+=len(pts)
                check(coords<=MAX_VERTICES, 'ROI geometry exceeds 200,000 vertices.')
                marks.append(mark)
                seen.add((rid,sid))
            except (KeyError,TypeError,ValueError,OverflowError,AttributeError):
                issues.append(ref+' has invalid geometry, style or plane metadata.')
    if marks and source == 'OMERO WebGateway':
        warnings.append('WebGateway can omit ROI names, authors, categories and channel restrictions. '
                        'Shapes without a channel restriction appear in every exported group.')
    return dict(source=source,rois=len(rows),total=count,marks=marks,issues=issues,warnings=warnings)


def fetch_rois(client, info):
    """Try OMERO's paged API, then its public WebGateway representation."""
    try:
        return normalize(read_pages(client,info['id']),info,'OMERO JSON API')
    except (Problem,ValueError,TypeError,AttributeError,KeyError):
        pass
    try:
        rows=client.request(f"/webgateway/get_rois_json/{info['id']}/",kind='rois',timeout=30)
        return normalize(rows,info,'OMERO WebGateway')
    except (Problem,ValueError,TypeError,AttributeError,KeyError) as exc:
        reason=str(exc) if isinstance(exc,Problem) else 'Invalid ROI response.'
        return dict(source='Unavailable',rois=0,total=0,marks=[],issues=[],
                    warnings=['Could not load ROIs. '+reason])


def summary(data):
    marks=data['marks']
    return dict(source=data['source'],rois=data['rois'],total=data['total'],valid=len(marks),
                unnamed=sum(m['unnamed'] for m in marks),
                authors=len({m['author'] for m in marks if m['author']}),
                types=dict(Counter(m['kind'] for m in marks)),
                skipped=data['total']-len(marks),warnings=len(data['warnings']),
                details=(data['issues']+data['warnings'])[:100])


def project(story, data, z, t, options):
    """Map full-resolution source pixels to unrotated Mosaic image-height units."""
    mode=options.get('layer','category')
    check(mode in ('author','category','single'), 'Invalid ROI layer selection.')
    include_authors=options.get('authors') is True
    check(mode!='author' or include_authors, 'Enable author names to group by author.')
    factor=story['Images'][0]['Height']*story['MosaicDownsample']
    views=story['Stories'][0]['Waypoints']
    palette={}
    report=summary(data)
    report.update(imported=0,copies=0)
    weight=0
    for m in data['marks']:
        targets=[wp for g,wp in zip(story['Groups'],views)
                 if m['c'] is None or m['c']+1 in g['OMEROChannelNumbers']]
        reason=''
        if m['z'] not in (None,z) or m['t'] not in (None,t):
            reason='belongs to another Z/T plane.'
        elif not targets:
            reason='belongs to an excluded channel.'
        if reason:
            report['skipped']+=1
            if len(report['details'])<100:
                report['details'].append(m['ref']+' '+reason)
            continue
        who=m['author'] if include_authors else ''
        cat=m['category']
        palette.setdefault(cat,m['stroke'])
        layer={'single':'OMERO','category':cat,'author':who or 'Unassigned'}[mode][:100]
        pts=[[x/factor,y/factor] for x,y in m['points']]
        x,y=pts[0]
        u,v=pts[-1]
        meta={k:m[k] for k in ('roi','shape','label','description','kind','stroke','alpha','fill',
                              'opacity','width','start','end','z','t','c')}
        meta['originalCategory']=cat
        typ=m['form']
        if typ == 'label':
            meta['vertices']=pts
        weight+=len(targets)*(len(json.dumps(meta))+len(pts)*36+200)
        check(weight<=14_000_000, 'Too many ROI copies. Export fewer channel groups or exclude annotations.')
        for wp in targets:
            if typ in ('box','ellipse','polygon'):
                fields=wp.setdefault('MosaicRegionInfo',{})
                fields.setdefault(typ,[]).append(dict(name=m['name'],category=cat,layer=layer,
                                                     author=who,omero=meta))
                if typ=='box':
                    wp['Overlays'].append(dict(x=min(x,u),y=min(y,v),width=abs(x-u),height=abs(y-v)))
                elif typ=='ellipse':
                    wp.setdefault('MosaicEllipses',[]).append(dict(x=x,y=y,u=u,v=v))
                else:
                    wp.setdefault('MosaicPolygons',[]).append(pts)
            elif typ in ('point', 'line', 'polyline'):
                # Retain source identity and style separately from the editable geometry.
                wp.setdefault('MosaicPaths', []).append(dict(
                    type=typ, points=pts, name=m['name'], category=cat, layer=layer, author=who,
                    marker='dot', size=4, weight=m['width'], opacity=100*m['alpha'],
                    head=m['end'], label=True, omero=meta))
            else:
                wp['Arrows'].append(dict(MosaicTail=[x,y],Point=[u,v],MosaicLayer=layer,MosaicAuthor=who,
                    MosaicCategory=cat,MosaicName=m['name'],MosaicVector=meta,Text=m['label'],
                    Angle=math.degrees(math.atan2(v-y,u-x)),HideArrow=not m['end']))
            wp.setdefault('MosaicMarkOrder',[]).append('arrow' if typ == 'label' else typ)
            report['copies']+=1
        report['imported']+=1
    story['MosaicCategories']=[dict(name=name,color=color) for name,color in palette.items()]
    story['SlideportROIReport']=report
    return report
