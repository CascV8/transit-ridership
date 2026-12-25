"""Population by year, jobs and zoning for the map's area layers: writes population.json, jobs.json and zoning.json.
Usage: python build/fetch_land.py CACHE_DIR site     (downloads are kept in CACHE_DIR; the first run takes about 5 minutes)

Population: Statistics Canada, 2016 and 2021 censuses by dissemination area, and yearly July estimates by municipality.
  Each area holds a share of its municipality: the 2016 share up to 2016, the 2021 share from 2021, a straight line between.
  Share times that year's municipal estimate gives the people in the area, so every year adds up to the official estimate.
Jobs: Statistics Canada, 2021 census, people by census tract of work, usual workplace only (home workers are left out).
  Other years keep the 2021 spread and move the regional total: 1,007,000 jobs in 2016 (Metro Vancouver, 2016 census) and
  Statistics Canada's yearly employment for the metropolitan area. 2017 to 2019 follow 2016; 2020 and 2022 on follow 2021.
Zoning: 21 municipal bylaws harmonised by the UBC Sociology zoning project and MountainMath, 2020. The City of Vancouver also has
  its own maps from 2011, 2015, 2017 and 2018 (Internet Archive); it, Burnaby, Surrey and Coquitlam have today's, used from 2024."""
import collections as C,csv,gzip,io,json,math,os,re,sys,urllib.parse,urllib.request,zipfile
from concurrent.futures import ThreadPoolExecutor
cache,site=sys.argv[1:3];os.makedirs(cache,exist_ok=True)
GEO='https://geo.statcan.gc.ca/geo_wa/rest/services/2021/Cartographic_boundary_files/MapServer/%d/query'
BOX=dict(geometry='-123.56,48.94,-122.18,49.5',geometryType='esriGeometryEnvelope',inSR=4326,spatialRel='esriSpatialRelIntersects',outSR=4326,geometryPrecision=5,maxAllowableOffset=.0001,f='geojson')
def get(u,h={}):return urllib.request.urlopen(urllib.request.Request(u,headers={'User-Agent':'transit-map-build',**h}),timeout=90).read()
def keep(name,make):
    p=os.path.join(cache,name)
    if not os.path.exists(p):
        b=make();open(p,'wb').write(b)
    return open(p,'rb').read()
def layer(url,fields,extra={}):return get(url+'?'+urllib.parse.urlencode({**BOX,'outFields':fields,**extra}))
def feats(name,make):return json.loads(keep(name,make))['features']
def table(name,id):
    z=zipfile.ZipFile(io.BytesIO(keep(name,lambda:get(f'https://www150.statcan.gc.ca/n1/tbl/csv/{id}-eng.zip'))))
    return csv.DictReader(io.TextIOWrapper(z.open(id+'.csv'),encoding='utf-8-sig'))
def paged():
    out=[];n=0
    while True:
        f=json.loads(layer('https://services.arcgis.com/wjcPoefzjpzCgffS/arcgis/rest/services/DisseminationAreas2016_proj/FeatureServer/0/query','DAUID,CSDUID,Pop2016',dict(geometry='-123.9,48.8,-121.3,49.8',resultOffset=n,resultRecordCount=1000,orderByFields='OBJECTID')))['features']
        out+=f;n+=len(f)
        if len(f)<1000:return json.dumps({'features':out}).encode()
da=feats('da2021.geojson',lambda:layer(GEO%12,'DAUID,DGUID,LANDAREA'));old=feats('da2016wide.geojson',paged)
towns=feats('csd2021.geojson',lambda:layer(GEO%9,'CSDUID,CSDNAME,DGUID'));tracts=feats('ct2021.geojson',lambda:layer(GEO%11,'CTUID,DGUID,LANDAREA'))
def counts():
    ids=[a['properties']['DGUID'] for a in da];u='https://api.statcan.gc.ca/census-recensement/profile/sdmx/rest/data/STC_CP,DF_DA/A5.%s.1.1.1'
    one=lambda b:[(r['REF_AREA'],r['OBS_VALUE']) for r in csv.DictReader(io.StringIO(get(u%'+'.join(b),{'Accept':'text/csv'}).decode('utf-8-sig'))) if r['OBS_VALUE']]
    with ThreadPoolExecutor(3) as ex:return '\n'.join(f'{a},{n}' for l in ex.map(one,[ids[i:i+120] for i in range(0,len(ids),120)]) for a,n in l).encode()
p21={a:float(n) for a,n in (l.split(',') for l in keep('pop2021.csv',counts).decode().split())}
# ---- geometry
def polys(g):
    if not g:return []
    if g['type']=='GeometryCollection':return [p for q in g['geometries'] for p in polys(q)]
    return g['coordinates'] if g['type']=='MultiPolygon' else [g['coordinates']] if g['type']=='Polygon' else []
def cross(ring,y):return [a[0]+(y-a[1])*(b[0]-a[0])/(b[1]-a[1]) for a,b in zip(ring,ring[1:]) if (a[1]>y)!=(b[1]>y)]
def inside(g,x,y):return any(sum(c>x for r in p for c in cross(r,y))%2 for p in polys(g))
def box(g):
    q=[c for p in polys(g) for c in p[0]];return min(c[0] for c in q),min(c[1] for c in q),max(c[0] for c in q),max(c[1] for c in q)
# the map service pads the box, so keep only areas centred inside it
W0,S0,E0,N0=map(float,BOX['geometry'].split(','))
def near(f):
    a,b,c,d=box(f['geometry']);return W0<(a+c)/2<E0 and S0<(b+d)/2<N0
tracts=[f for f in tracts if near(f)]
class Find:
    """Which of these areas holds a point."""
    S=.02
    def __init__(s,fs):
        s.c=C.defaultdict(list)
        for f in fs:
            if not f['geometry']:continue
            a,b,c,d=box(f['geometry'])
            for i in range(int(a//s.S),int(c//s.S)+1):
                for j in range(int(b//s.S),int(d//s.S)+1):s.c[i,j].append((a,b,c,d,f))
    def __call__(s,x,y):return next((f for a,b,c,d,f in s.c[int(x//s.S),int(y//s.S)] if a<=x<=c and b<=y<=d and inside(f['geometry'],x,y)),None)
def samples(g,n=6):
    """Points spread through an area, evenly along evenly spaced rows."""
    a,b,c,d=box(g);out=[]
    for i in range(n):
        y=b+(i+.5)*(d-b)/n
        for p in polys(g):
            xs=sorted(x for r in p for x in cross(r,y))
            for l,r in zip(xs[::2],xs[1::2]):
                k=max(1,round((r-l)/max(c-a,1e-9)*n));out+=[(l+(j+.5)*(r-l)/k,y,(r-l)/k) for j in range(k)]
    return out
# ---- 2016 people moved on to the 2021 areas: a split area's people go by where its 2021 people live
in16,inT=Find(old),Find(towns);pieces=C.defaultdict(list);town={}
for a in da:
    i=a['properties']['DGUID'];q=samples(a['geometry']);w=sum(z for *_,z in q) or 1;s=C.Counter();t=C.Counter()
    for x,y,z in q:
        o,u=in16(x,y),inT(x,y)
        if o:s[o['properties']['DAUID']]+=z/w
        if u:t[u['properties']['DGUID']]+=z
    town[i]=t.most_common(1)[0][0] if t else None
    for o,z in s.items():
        if z>.08:pieces[o].append((i,z*max(p21.get(i,0),1)))
p16=C.Counter();lost=0
for o in old:
    n=o['properties']['Pop2016'] or 0;l=pieces.get(o['properties']['DAUID']);k=sum(z for _,z in l) if l else 0
    if not k:lost+=n;continue
    for i,z in l:p16[i]+=n*z/k
est=C.defaultdict(dict)
for r in table('csd.zip','17100155'):
    if r['DGUID'][9:11]=='59' and r['VALUE'] and '2011'<=r['REF_DATE']<='2025':est[r['DGUID']][int(r['REF_DATE'])]=float(r['VALUE'])
T16,T21=C.Counter(),C.Counter()
for i,t in town.items():T16[t]+=p16[i];T21[t]+=p21.get(i,0)
YEARS=range(2011,2026);out=[];tot=C.Counter();noest=set()
for a in da:
    i=a['properties']['DGUID'];km=a['properties']['LANDAREA'];t=town[i]
    if i not in p21 or not km or not near(a):continue     # shares need whole towns, the map only its own part
    v={}
    for y in YEARS:
        k=min(1,max(0,(y-2016)/5));e=est.get(t,{}).get(y)
        if e and T16[t] and T21[t]:n=((1-k)*p16[i]/T16[t]+k*p21[i]/T21[t])*e
        else:n=(1-k)*p16[i]+k*p21[i];noest.add(t)     # reserves without estimates: the censuses alone
        tot[y]+=n;v[f'd{y%100}']=round(n/km)
    out.append({'type':'Feature','properties':v,'geometry':a['geometry']})
def save(n,fs):
    json.dump({'type':'FeatureCollection','features':fs},open(os.path.join(site,n),'w',encoding='utf8',newline='\n'),separators=(',',':'),ensure_ascii=False);print(n,len(fs),'areas',os.path.getsize(os.path.join(site,n)),'bytes')
save('population.json',out);print('2016 people not placed',lost,'of',sum(o['properties']['Pop2016'] or 0 for o in old));print('per year',{y:round(n) for y,n in tot.items()})
print('towns without estimates',len(noest),'holding',round(sum(T21[t] for t in noest)))
print({f['properties']['CSDNAME']:round(T21[f['properties']['DGUID']]) for f in towns if f['properties']['DGUID'] in noest})
named={f['properties']['DGUID']:f['properties']['CSDNAME'] for f in towns}
for w in('Vancouver','Surrey','Burnaby','Coquitlam'):
    t=next(k for k,v in named.items() if v==w);print(w,'census areas add up to',round(T16[t]),round(T21[t]),'estimates',est[t].get(2016),est[t].get(2021))
# ---- jobs
J={}
for r in table('jobs.zip','98100496'):
    if r['DGUID'][:9]=='2021S0507' and r['Place of work status (3)']=='Usual place of work':J[r['DGUID']]=float(r['Total income groups (18):Total - Total income[1]'] or 0)
EMP={int(r['REF_DATE']):float(r['VALUE']) for r in table('lfs.zip','14100468') if r['GEO'].startswith('Vancouver') and r['Employment characteristics']=='Total employed'}
CMA=sum(v for k,v in J.items() if k[9:12]=='933');lift={y:1007000/CMA*EMP[y]/EMP[2016] if y<2020 else EMP[y]/EMP[2021] for y in YEARS};print('jobs against 2021',{y:round(v,2) for y,v in lift.items()})
o=[{'type':'Feature','properties':{f'j{y%100}':round(J[c['properties']['DGUID']]*lift[y]/c['properties']['LANDAREA']) for y in YEARS},'geometry':c['geometry']} for c in tracts if c['properties']['DGUID'] in J and c['properties']['LANDAREA']]
save('jobs.json',o);q=sorted(f['properties']['j21'] for f in o);print('jobs in Vancouver tracts',round(sum(v for k,v in J.items() if k[9:12]=='933')),'density',[q[int(len(q)*z)] for z in(.1,.25,.5,.75,.9,.97,.995)])
# ---- zoning
GROUP={'Single/Duplex':0,'Townhouse':1,'Low-Rise':2,'High-Rise':2,'Mixed Low-Rise':3,'Mixed High-Rise':3,'Commercial':4,'Industrial':5,'Recreational/Civic':6,'Agricultural':7,'Comprehensive Development':8}
def thin(r,tol=6e-5):
    if len(r)<6:return r
    on={0,len(r)-1,len(r)//2};st=[(0,len(r)//2),(len(r)//2,len(r)-1)]
    while st:
        i,j=st.pop();(ax,ay),(bx,by)=r[i][:2],r[j][:2];dx,dy=(bx-ax)*.65,by-ay;L=math.hypot(dx,dy) or 1e-12;m,k=0,0
        for h in range(i+1,j):
            e=abs((r[h][0]-ax)*.65*dy-(r[h][1]-ay)*dx)/L
            if e>m:m,k=e,h
        if m>tol:on.add(k);st+=[(i,k),(k,j)]
    return [r[i] for i in sorted(on)]
area=lambda r:abs(sum(a[0]*b[1]-b[0]*a[1] for a,b in zip(r,r[1:])))/2*.65*111320**2
Z=C.defaultdict(list);seen=C.defaultdict(C.Counter);CODE=C.defaultdict(lambda:C.defaultdict(C.Counter));VAN='City of Vancouver'
def put(g,zone,geo,a,b):
    """Add a zone shown from year a to year b."""
    for q in polys(geo):
        rs=[[[round(c[0],5),round(c[1],5)] for c in thin(r)] for r in q if area(r)>150]
        if rs:Z[g,'CD' if g==8 else zone or '',a,b].append([rs[0] if turn(rs[0])>0 else rs[0][::-1]]+[h if turn(h)<0 else h[::-1] for h in rs[1:]])
turn=lambda r:sum(a[0]*b[1]-b[0]*a[1] for a,b in zip(r,r[1:]))      # outlines anticlockwise, holes clockwise: the page draws a band outside each
NOW={VAN,'City of Burnaby','City of Surrey','City of Coquitlam'}
for f in json.loads(gzip.decompress(keep('zoning.geojson.gz',lambda:get('https://s3.ca-central-1.amazonaws.com/mountainmath/cmhc/metro_van_zoning_aggregate.geojson.gz'))))['features']:
    p=f['properties']
    if p['zc'] not in GROUP or not f['geometry']:continue
    k=GROUP[p['zc']]
    if p['m']=='City of Surrey':k={'RM-10':1,'RM-15':1,'RM-23':1,'RM-30':1,'RM-D':0}.get(p['z'],k)   # townhouses and duplexes, filed as apartments
    CODE[p['m']][(p['z'] or '').upper()][k]+=1;put(k,p['z'],f['geometry'],2020 if p['m']==VAN else 2011,2023 if p['m'] in NOW else 2025)
def group(city,z,rules):
    """The project's own group for this zone where it had one, else the first rule that fits."""
    z=z.strip()
    if CODE[city].get(z.upper()):return CODE[city][z.upper()].most_common(1)[0][0]
    g=next((g for p,g in rules if re.match(p,z,re.I)),None);seen[city][z if g is None else 'by rule']+=1;return g
RV=[('CD',8),('FSD',0),('R1-',1),('RS|RT|RA|FSHCA',0),('RM|RR|R[345]-',2),('C-|DD|FM|FC|HA|IC|MC|BCPED|DEOD',3),('M|I',5),('CWD',6)]
def kml(b):
    z=zipfile.ZipFile(io.BytesIO(b));t=z.read(next(n for n in z.namelist() if n.endswith('.kml'))).decode('utf8','replace')
    ring=lambda x:[[float(v) for v in c.split(',')[:2]] for c in re.search(r'<coordinates>(.*?)</coordinates>',x,re.S)[1].split()]
    for m in t.split('<Placemark')[1:]:
        n=re.search(r'<SimpleData name="(?:ZONE|zone_name)">([^<]*)',m)
        if n:yield n[1],{'type':'MultiPolygon','coordinates':[[ring(o) for o in re.findall(r'<outerBoundaryIs>.*?</outerBoundaryIs>',p,re.S)+re.findall(r'<innerBoundaryIs>.*?</innerBoundaryIs>',p,re.S)] for p in re.findall(r'<Polygon>.*?</Polygon>',m,re.S)]}
for stamp,a,b in(('20111227155243',2011,2014),('20151224161912',2015,2016),('20170703200951',2017,2017),('20180505065408',2018,2019)):
    for n,g in kml(keep(f'van{a}.kmz',lambda:get(f'http://web.archive.org/web/{stamp}id_/http://data.vancouver.ca/download/kml/zoning_districts.kmz'))):
        k=group(VAN,n,RV)
        if k is not None:put(k,n,g,a,b)
def arc(url,fields):
    def run():
        o=[];n=0
        while True:
            f=json.loads(get(url+'/query?'+urllib.parse.urlencode(dict(where='1=1',outFields=fields,outSR=4326,geometryPrecision=6,maxAllowableOffset=.00002,f='geojson',resultOffset=n,resultRecordCount=1000)))).get('features',[]);o+=f;n+=len(f)
            if not f:return json.dumps({'features':o}).encode()
    return run
RB=[('CD',8),('R[12]',1),('R',2),('C',4),('[EIM]',5),('P',6),('A',7)]           # Burnaby's new bylaw reuses old names, so rules only
RC=[('CD',8),('R-',1),('RS|RMH',0),('RT',1),('R[AM]',2),('MU',3),('C|SS',4),('[BM]',5),('P',6),('A',7)]
RS=[('Compre',8),('Acreage|Manufact|Oceanf',0),('.*(Townhouse|Row House|Quarter Acre|Small Lot|Urban Res|Suburban|Compact|Semi-Det|Duplex)',1),('.*(Apartment|Multiple Res|Special Care)',2),('.*(Industr|Business Park)',5),('.*(Agricult|Agro)',7),('.*(Assembly|Cemetery|Golf|Recreation|Child|Institution|Marina|School|Hospital)',6),('.*(Commercial|Gasoline|Tourist|Parking)',4),('.*Resid',1)]
for f in feats('van_now.geojson',lambda:get('https://opendata.vancouver.ca/api/explore/v2.1/catalog/datasets/zoning-districts-and-labels/exports/geojson')):
    z=f['properties']['zoning_district'] or '';k=1 if re.match('FSD|RT-|RM-1N?$',z) else group(VAN,z,RV)   # by 2024 only RT-7, RT-9 and FSD were still limited to two homes a lot, and that ended in June
    if k is not None:put(k,z,f['geometry'],2024,2025)
for city,name,url,key,rules in(('City of Burnaby','burnaby','https://gis.burnaby.ca/arcgis/rest/services/OpenData/OpenData1/MapServer/8','ZONECODE',RB),
  ('City of Surrey','surrey','https://services5.arcgis.com/YRpe0VKTJytZSSIB/arcgis/rest/services/Zoning%20%20Boundaries/FeatureServer/0','ZONING',RS),
  ('City of Coquitlam','coquitlam','https://services2.arcgis.com/Q6Lq3evZUGfPrN7o/arcgis/rest/services/Planning_and_Development/FeatureServer/10','ZONING_CODE',RC)):
    if name!='coquitlam':CODE[city].clear()
    for f in feats(name+'.json',arc(url,key)):
        z=(f['properties'][key] or '').strip();k=group(city,z,rules) if z else None
        if k is not None:put(k,re.sub(' Zone$','',z),f['geometry'],2024,2025)
print('zones matched by rule or not at all',{k:dict(v) for k,v in seen.items()})
save('zoning.json',[{'type':'Feature','properties':{'c':c,'z':z,'a':a,'b':b},'geometry':{'type':'MultiPolygon','coordinates':v}} for (c,z,a,b),v in sorted(Z.items())])
