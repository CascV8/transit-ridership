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
# 2011 to 2016: against the tables read from the PDF reports
OLD={'96':'r1','95':'r5','239':'r2','43':'r4'};PAIR={x:p for r in R.values() if '/' in r['label'] and r['mode']=='bus' for p in[r['label']] for x in p.split('/')}
old=[r for r in rd('source/older/bus_routes.csv') if r['Year']!='2010'];tot={}
for r in old:
    l=r['Name']
    if l in PAIR and r['Year'] not in R[rid(l)]['y'] if rid(l) in R else l in PAIR:
        for k in('yr','wk','sat','sun'):
            if r[k]:tot[PAIR[l],r['Year'],k]=tot.get((PAIR[l],r['Year'],k),0)+float(r[k])
        continue
    y=R.get('route-'+OLD.get(l,l.lower()),{'y':{}})['y'].get(r['Year'])
    if y is None:
        n+=1
        if any(r[k] not in('','0') for k in('yr','wk','sat','sun')):bad.append(('missing',l,r['Year']))
        continue
    for k in('yr','wk','sat','sun','bph','load','kmh'):same((l,r['Year'],k),y.get(k),r[k] if r[k]!='0' else '',.06)
for (p,y,k),v in tot.items():same((p,y,k),R[rid(p)]['y'][y].get(k),str(v),.5)
for f,key in(('rail_lines',{'Canada Line':'canada-line','West Coast Express':'west-coast-express'}),):
    for r in rd(f'source/older/{f}.csv'):
        if r['Year']<'2016' and r['Name'] in key:
            for k in('yr','wk','sat','sun'):
                if not(k=='yr' and r['Name'][:4]=='West'):same((r['Name'],r['Year'],k),R[key[r['Name']]]['y'][r['Year']].get(k),r[k],.5)
for r in rd('source/older/rail_yearly_annual_report.csv'):
    g=lambda i:R[i]['y'][r['Year']]['yr']/1000
    same(('West Coast Express',r['Year'],'yr'),g('west-coast-express'),r['West Coast Express (thousands)'],.5);same(('Expo and Millennium',r['Year'],'yr'),g('expo-line')+g('millennium-line'),r['Expo and Millennium (thousands)'],1.1)
# the SkyTrain lines should add up to their stations in every year
for y in range(2016,2026):
    for k in('wk','yr'):
        a=sum(R[i]['y'][str(y)].get(k) or 0 for i in('canada-line','expo-line','millennium-line'));sky=('canada-line','expo-line','millennium-line');b=0
        for r in R.values():
            e=r['y'].get(str(y),{})
            if r['mode']!='station':continue
            b+=sum(v.get(k) or 0 for l,v in e['p'].items() if l in sky) if 'p' in e else (e.get(k) or 0)*(r['on'][0] in sky)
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
            w=sum(v.get('wk') or 0 for l,v in e['p'].items() if l!='seabus' and (l!='west-coast-express' or 'West' in e.get('of','West'))) if 'p' in e else e['wk']
            if abs(sum(e['hour'])-w)>max(15,.015*w):bad.append(('hours',r['id'],y,sum(e['hour']),e['wk']))
# an interchange's total is the sum of its parts
for r in R.values():
    for y,e in r['y'].items():
        for k in('yr','wk','sat','sun'):
            if r['mode']=='station' and 'p' in e and e.get(k) is not None:
                n+=1
                if abs(sum(v.get(k) or 0 for v in e['p'].values())-e[k])>1:bad.append(('parts',r['id'],y,k,e[k],e['p']))
for r in R.values():
    if r['map'] and not any(f['properties'].get('id')==r['id'] for f in N):bad.append(('no line',r['id']))
print(n,'values checked,',len(bad),'mismatches');print(*bad[:20],sep='\n');sys.exit(bool(bad))
