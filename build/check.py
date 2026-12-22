"""Compare site/routes.json and site/network.json with the source spreadsheets. usage: python build/check.py"""
import csv,json,glob,sys
R={r['id']:r for r in json.load(open('site/routes.json',encoding='utf8'))};N=json.load(open('site/network.json',encoding='utf8'))
rd=lambda p:list(csv.DictReader(open(glob.glob(p)[0],encoding='utf-8-sig')))
rid=lambda l:'route-'+'-'.join(p.lstrip('0') for p in l.split('/')).lower()
bad=[];n=0
def same(what,got,want,tol):
    global n;n+=1
    want=None if want in('NULL','','-') else float(want)
    if (got is None)!=(want is None) or (want is not None and abs(got-want)>tol):bad.append((what,got,want))
for f,yc,lc,cols,years in(('source/2022/*bus_keyindicators_year.csv','Year','line_no',dict(yr='Annual_Boardings',wk='Avg Daily Brdgs MF',sat='Avg Daily Brdgs Sat',sun='Avg Daily Brdgs SunHol',crowd='Perc_Trips_w_Overcrowding',load='Average_Peak_Load_Factor',otp='On_Time_Performance_Percentage'),'2018 2019 2022'),
  ('source/2025/*bus_yearline.csv','CalendarYear','Lineno_renamed',dict(yr='AnnualBoardings',wk='AVG_Daily_Boardings_MF',sat='AVG_Daily_Boardings_Sat',sun='AVG_Daily_Boardings_SunHol',crowd='Perc_Trips_w_Overcrowding',load='Average_Peak_Load_Factor',otp='On_Time_Performance_Percentage'),'2023 2024 2025')):
    for r in rd(f):
        if r[yc] not in years.split():continue
        y=R.get(rid(r[lc]),{'y':{}})['y'].get(r[yc])
        if y is None:
            if any(r[c] not in('NULL','') for c in cols.values()):bad.append(('missing',r[lc],r[yc]))
            continue
        if r[yc]=='2018' and r['Annual_Boardings']=='NULL':continue   # total filled from the PDF
        for k,c in cols.items():same((r[lc],r[yc],k),y.get(k),r[c],.51 if k in('yr','wk','sat','sun') else .06)
# the SkyTrain lines should add up to their stations in every year
for y in range(2016,2026):
    for k in('wk','yr'):
        a=sum(R[i]['y'][str(y)].get(k) or 0 for i in('canada-line','expo-line','millennium-line'));b=sum(f['properties'].get(f'{k}{y}') or 0 for f in N if f['properties'].get('sys')=='sky')
        n+=1
        if a and abs(a-b)/a>.005:bad.append(('stations vs lines',y,k,round(a),round(b)))
# loops: against the exchange table, and against the sum of their routes
N2=lambda n:'Lynn Valley' if n.startswith('Lynn Valley') else n
for r in rd('source/exchanges/exchange_point.csv'):
    q=R.get('loop-'+__import__('re').sub('[^a-z0-9]+','-',N2(r['Exchange_Name']).lower()).strip('-'))
    if float(r['BusExch_MF_Avg_Daily_Boardings'] or 0) and not(r['TSPR_Year']=='2024' and r['Exchange_Name'] in('Waterfront','Lonsdale Quay')):
        same((r['Exchange_Name'],r['TSPR_Year']),q['y'][r['TSPR_Year']]['wk'],r['BusExch_MF_Avg_Daily_Boardings'],.6)
# each station's hours should add up to its weekday total
for r in R.values():
    for y,e in r['y'].items():
        if r['mode']=='station' and 'hour' in e:
            n+=1
            if abs(sum(e['hour'])-e['wk'])>max(15,.015*e['wk']):bad.append(('hours',r['id'],y,sum(e['hour']),e['wk']))
for r in R.values():
    if r['map'] and not any(f['properties'].get('id')==r['id'] for f in N):bad.append(('no line',r['id']))
print(n,'values checked,',len(bad),'mismatches');print(*bad[:20],sep='\n');sys.exit(bool(bad))
