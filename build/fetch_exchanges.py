"""Download TransLink's exchange tables from its TSPR open data catalogue
(https://experience.arcgis.com/experience/bedca58037104e468cbcf97aa38ca602) into source/exchanges/."""
import csv,json,urllib.request,urllib.parse
B='https://services7.arcgis.com/WpS8F3vcmrEQUG8m/arcgis/rest/services/TSPR_OpenData_Archive/FeatureServer/'
for layer,out in((1,'exchange_point'),(3,'bus_stop_exchange_only')):
    rows=[]
    while True:
        q=urllib.parse.urlencode({'where':'1=1','outFields':'*','returnGeometry':'false','orderByFields':'OBJECTID','resultOffset':len(rows),'resultRecordCount':2000,'f':'json'})
        d=json.load(urllib.request.urlopen(f'{B}{layer}/query?{q}',timeout=60));got=[f['attributes'] for f in d['features']];rows+=got
        if not d.get('exceededTransferLimit') or not got:break
    for r in rows:
        for k in('GlobalID','OBJECTID_1','OBJECTID_2'):r.pop(k,None)
    with open(f'source/exchanges/{out}.csv','w',newline='',encoding='utf8') as f:
        w=csv.DictWriter(f,rows[0].keys());w.writeheader();w.writerows(rows)
    print(out,len(rows))
