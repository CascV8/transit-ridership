"""Population density by census dissemination area, 2021, from Statistics Canada (Open Licence): writes site/population.json.
Usage: python build/fetch_population.py site"""
import csv,io,json,sys,urllib.parse,urllib.request
from concurrent.futures import ThreadPoolExecutor
MAP='https://geo.statcan.gc.ca/geo_wa/rest/services/2021/Cartographic_boundary_files/MapServer/12/query'
API='https://api.statcan.gc.ca/census-recensement/profile/sdmx/rest/data/STC_CP,DF_DA/A5.%s.1.1.1'   # total gender, population 2021, counts
def get(u,h={}):return urllib.request.urlopen(urllib.request.Request(u,headers={'User-Agent':'transit-map-build',**h}),timeout=60).read().decode('utf-8-sig')
q=dict(geometry='-123.56,48.94,-122.18,49.5',geometryType='esriGeometryEnvelope',inSR=4326,spatialRel='esriSpatialRelIntersects',outSR=4326,outFields='DGUID,LANDAREA',geometryPrecision=5,maxAllowableOffset=.0001,f='geojson')
areas=json.loads(get(MAP+'?'+urllib.parse.urlencode(q)))['features']
ids=[a['properties']['DGUID'] for a in areas]
def batch(b):return {r['REF_AREA']:float(r['OBS_VALUE']) for r in csv.DictReader(io.StringIO(get(API%'+'.join(b),{'Accept':'text/csv'}))) if r['OBS_VALUE']}
pop={}
with ThreadPoolExecutor(3) as ex:
    for d in ex.map(batch,[ids[i:i+120] for i in range(0,len(ids),120)]):pop.update(d)
out=[];gone=0
for a in areas:
    p=a['properties'];n=pop.get(p['DGUID'])
    if n is None or not p['LANDAREA']:gone+=1;continue
    out.append({'type':'Feature','properties':{'p':int(n),'d':round(n/p['LANDAREA'])},'geometry':a['geometry']})
json.dump({'type':'FeatureCollection','features':out},open(sys.argv[1]+'/population.json','w',newline='\n'),separators=(',',':'))
print('areas',len(out),'without a count',gone,'people',sum(f['properties']['p'] for f in out))
d=sorted(f['properties']['d'] for f in out);print('density percentiles',[d[int(len(d)*q)] for q in(.05,.1,.25,.5,.75,.9,.97,.995)])
