"""Write source/route-lines/<year>.json: each bus route's lines as they ran that year, {route: {pattern: [line, ...]}}.
2018-2024: weekly archive of TransLink's own route patterns, https://github.com/carsonyl/translink-derived-datasets, at the commits
below (each October). 2015-2017: TransLink's schedule files kept by OpenMobilityData on 16 October 2015, 22 October 2016 and 21 October 2017. 2025: the one saved by the
Internet Archive on 30 August 2025. usage: python -I build/fetch_route_lines.py <download dir>"""
import tarfile,zipfile,re,json,csv,io,sys,os,math,urllib.request,collections as C
D=sys.argv[1];SHA={2018:'1ea465ad71',2019:'8cf8ca7009',2020:'f40b924917',2021:'ed6df44f52',2022:'5f4013a031',2023:'f86bce2a15',2024:'b803f374d1'}
def get(u,p):
    if not os.path.exists(p):urllib.request.urlretrieve(u,p)
    return p
def simp(p,eps=4e-5):
    k=math.cos(math.radians(49.2));keep={0,len(p)-1};st=[(0,len(p)-1)]
    while st:
        a,b=st.pop();ax,ay=p[a];bx,by=p[b];dx,dy=(bx-ax)*k,by-ay;L=dx*dx+dy*dy;m=0;mi=0
        for i in range(a+1,b):
            px,py=(p[i][0]-ax)*k,p[i][1]-ay;t=max(0,min(1,(px*dx+py*dy)/L)) if L else 0;d=math.hypot(px-t*dx,py-t*dy)
            if d>m:m,mi=d,i
        if m>eps:keep.add(mi);st+=[(a,mi),(mi,b)]
    return [[round(p[i][0],5),round(p[i][1],5)] for i in sorted(keep)]
norm=lambda s:s.lstrip('0') or s
def save(y,o):json.dump({r:o[r] for r in sorted(o)},open(f'source/route-lines/{y}.json','w',newline='\n'),separators=(',',':'));print(y,len(o),'routes')
def join(ls):
    """The archive stores a line as many short pieces: chain pieces whose ends meet."""
    out=[]
    for l in ls:
        l=[(c[0],c[1]) for c in l]
        if out and math.dist(out[-1][-1],l[0])<2e-5:out[-1]+=l[1:]
        elif out and math.dist(out[-1][-1],l[-1])<2e-5:out[-1]+=l[::-1][1:]
        elif out and math.dist(out[-1][0],l[-1])<2e-5:out[-1]=l[:-1]+out[-1]
        elif out and math.dist(out[-1][0],l[0])<2e-5:out[-1]=l[::-1][:-1]+out[-1]
        else:out.append(l)
    return out
def year(a):
    y,sha=a;o=C.defaultdict(dict);t=tarfile.open(get(f'https://codeload.github.com/carsonyl/translink-derived-datasets/tar.gz/{sha}',f'{D}/c{y}.tgz'))
    for m in t:
        g=re.search(r'route-patterns/([^/]+)/[^/]+?-([^/]+)\.geojson$',m.name)
        if not g:continue
        q=json.load(t.extractfile(m))['geometry'];ls=join([q['coordinates']] if q['type']=='LineString' else q['coordinates'])
        ls=[simp(l) for l in ls if len(l)>1]
        if ls:o[norm(g[1])][g[2]]=ls
    save(y,o)
def schedule(y,u):
    z=zipfile.ZipFile(get(u,f'{D}/g{y}.zip'))
    rd=lambda n:csv.DictReader(io.TextIOWrapper(z.open(n),'utf-8-sig'))
    name={r['route_id']:norm(r['route_short_name'].strip()) for r in rd('routes.txt') if r['route_type']=='3' and r['route_short_name']}
    use=C.defaultdict(C.Counter)
    for t in rd('trips.txt'):
        if t['route_id'] in name and t['shape_id']:use[name[t['route_id']],t['direction_id']][t['shape_id']]+=1
    want={s for c in use.values() for s,_ in c.most_common(4)};sh=C.defaultdict(list)
    for r in rd('shapes.txt'):
        if r['shape_id'] in want:sh[r['shape_id']].append((int(r['shape_pt_sequence']),float(r['shape_pt_lon']),float(r['shape_pt_lat'])))
    o=C.defaultdict(dict)
    for (r,d),c in use.items():
        for i,(s,k) in enumerate(c.most_common(4)):
            if i==0 or k/sum(c.values())>=.15:o[r][f'D{d}-M{i+1}']=[simp([p[1:] for p in sorted(sh[s])])]
    save(y,o)
    return {norm(r['route_short_name'].strip()):' '.join(r['route_long_name'].split()) for r in rd('routes.txt') if r['route_type']=='3' and r['route_short_name']}
if __name__=='__main__':
    from multiprocessing import Pool
    with Pool(4) as p:p.map(year,SHA.items())
    # TransLink's own route layer for four report years, one line per route: official.json, {year: {route: [line, ...]}}
    B='https://services7.arcgis.com/WpS8F3vcmrEQUG8m/arcgis/rest/services/TSPR_OpenData_Archive/FeatureServer/0/query'
    off={}
    for y in(2019,2022,2023,2024):
        d=json.load(open(get(f"{B}?where=TSPR_Year%3D%27{y}%27&outFields=Line,TSPR_Year&outSR=4326&geometryPrecision=5&f=geojson",f'{D}/tspr{y}.json'),encoding='utf8'));o={}
        for f in d['features']:
            q=f['geometry'];o['/'.join(map(norm,f['properties']['Line'].split('/')))]=[simp(l) for l in(q['coordinates'] if q['type']=='MultiLineString' else [q['coordinates']])]
        off[y]=o
    json.dump(off,open('source/route-lines/official.json','w',newline='\n'),separators=(',',':'));print('official',{y:len(o) for y,o in off.items()})
    nm={}
    for y,u in((2015,'https://openmobilitydata-data.s3.us-west-1.amazonaws.com/public/feeds/translink-vancouver/29/20151016/gtfs.zip'),
            (2016,'https://openmobilitydata-data.s3.us-west-1.amazonaws.com/public/feeds/translink-vancouver/29/20161022/gtfs.zip'),
            (2017,'https://openmobilitydata-data.s3.us-west-1.amazonaws.com/public/feeds/translink-vancouver/29/20171021/gtfs.zip'),
            (2025,'https://web.archive.org/web/20250830192448id_/https://gtfs-static.translink.ca/gtfs/google_transit.zip')):
        n=schedule(y,u)
        if y<2018:nm.update(n)
    json.dump(nm,open('source/route-lines/old-names.json','w',newline='\n'),indent=0)   # names of routes that have since gone
