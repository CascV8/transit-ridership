"""Build site/routes.json and site/network.json.
usage: python -I build_data.py <source dir> <unzipped gtfs dir> <out dir>
Each year comes from the report noted beside it below; see README.md for what each report covers."""
import csv,sys,re,json,math,glob,os,zipfile,collections as C
T,G,OUT=sys.argv[1:]
def rd(p):
    raw=open(p,'rb').read()
    try:t=raw.decode('utf-8-sig')
    except UnicodeDecodeError:t=raw.decode('cp1252')
    return csv.DictReader(t.splitlines())
def src(y,n):
    f=glob.glob(f'{T}/{y}/{n}');assert len(f)==1,(y,n,f);return list(rd(f[0]))
def xl(p):
    z=zipfile.ZipFile(p);ss=[re.sub('<[^>]+>','',x) for x in re.findall(r'<si>(.*?)</si>',z.read('xl/sharedStrings.xml').decode(),re.S)]
    return [[ss[int(v)] if 't="s"' in a else v for a,v in re.findall(r'<c ([^>]*)><v>(.*?)</v>',r)] for r in re.findall(r'<row .*?</row>',z.read('xl/worksheets/sheet1.xml').decode(),re.S)]
norm=lambda s:re.sub(r'^0+','',s)
def num(v,d=1):
    v=(v or '').replace(',','').strip()
    return None if v in('','NULL','-') or v[0] in '<R' else round(float(v),d) if d else round(float(v))
D={'MF':'wk','Mon-Fri':'wk','Sat':'sat','SAT':'sat','Sun/Hol':'sun','SUN':'sun'}
YEARS=[str(y) for y in range(2011,2026)]
# ---- gtfs
routes={r['route_id']:r for r in rd(G+'/routes.txt')}
byshort={norm(r['route_short_name']):r for r in routes.values() if r['route_short_name']}
trips=list(rd(G+'/trips.txt'))
shp=C.defaultdict(list)
for r in rd(G+'/shapes.txt'):
    shp[r['shape_id']].append((int(r['shape_pt_sequence']),float(r['shape_pt_lon']),float(r['shape_pt_lat']),float(r['shape_dist_traveled'] or 0)))
for s in shp.values(): s.sort()
def simp(p,eps=4e-5):
    if len(p)<3:return p
    k=math.cos(math.radians(49.2));keep={0,len(p)-1};st=[(0,len(p)-1)]
    while st:
        a,b=st.pop();ax,ay=p[a][0]*k,p[a][1];bx,by=p[b][0]*k,p[b][1];dx,dy=bx-ax,by-ay;L=dx*dx+dy*dy;m=0;mi=None
        for i in range(a+1,b):
            x,y=p[i][0]*k,p[i][1];t=0 if L==0 else max(0,min(1,((x-ax)*dx+(y-ay)*dy)/L))
            d=math.hypot(x-ax-t*dx,y-ay-t*dy)
            if d>m:m,mi=d,i
        if m>eps:keep.add(mi);st+=[(a,mi),(mi,b)]
    return [p[i] for i in sorted(keep)]
rnd=lambda p:[[round(x,5),round(y,5)] for x,y in p]
use=C.defaultdict(C.Counter)
for t in trips:
    if t['shape_id']:use[(t['route_id'],t['direction_id'])][t['shape_id']]+=1
def lines(rid):
    out=[]
    for d in '01':
        c=use.get((rid,d))
        if not c:continue
        n=sum(c.values())
        for i,(s,k) in enumerate(c.most_common(4)):
            if i==0 or k/n>=.15: out.append(rnd(simp([(x[1],x[2]) for x in shp[s]])))
    return out
feats=[];recs=[]
def feat(geom,**p):feats.append({'type':'Feature','properties':p,'geometry':geom})
# ---- bus
B=C.defaultdict(dict)   # label -> year -> measures
lab=lambda l:'/'.join(norm(p) for p in l.split('/'))
KEYS=['yr','wk','sat','sun','bph','crowd','load','otp','bunch','kmh']
def bus(rows,ycol,lcol,cols,years):
    for r in rows:
        if r[ycol] in years:
            m={k:num(r[c],0 if k in('yr','wk','sat','sun') else 1) for k,c in zip(KEYS,cols)}
            if any(v is not None for v in m.values()):B[lab(r[lcol])][r[ycol]]=m
bus(src(2022,'tspr2022_bus_keyindicators_year.csv'),'Year','line_no',['Annual_Boardings','Avg Daily Brdgs MF','Avg Daily Brdgs Sat','Avg Daily Brdgs SunHol','Average_Boarding_Per_Revenue_Hour','Perc_Trips_w_Overcrowding','Average_Peak_Load_Factor','On_Time_Performance_Percentage','Bus_Bunching_Percentage','AVG_speed_km_per_hr'],{'2018','2019','2022'})
bus(src(2025,'tspr2025_bus_yearline.csv'),'CalendarYear','Lineno_renamed',['AnnualBoardings','AVG_Daily_Boardings_MF','AVG_Daily_Boardings_Sat','AVG_Daily_Boardings_SunHol','Average_Boarding_Per_Revenue_Hour','Perc_Trips_w_Overcrowding','Average_Peak_Load_Factor','On_Time_Performance_Percentage','Bus_Bunching_Percentage','AVG_speed_km_per_hr'],{'2023','2024','2025'})
# fall 2020 and fall 2021: daily boardings only
for y,f in((2020,'tspr-2020---avg-daily-bus*.csv'),(2021,'tspr-fall-2021-avg-daily-bus*.csv')):
    for r in src(y,f):
        v=num(r['AvgDailyBoardings'],0)
        if v is not None:B[lab(r['Route'])].setdefault(str(y),{})[D[r['DayType']]]=v
# 2017, and the routes the 2018 spreadsheet leaves out (NightBus and others): yearly totals from the PDF reports' ranked tables.
# Renames shown by equal 2018 totals in the PDF (old number) and the spreadsheet (new number).
RENAMED={'96':'R1','95':'R5','239':'R2','43':'R4'}
for y in('2017','2018'):
    for r in src(2017,f'bus_annual_boardings_{y}_from_pdf.csv'):
        l=lab(r['Route'])
        if l=='SeaBus' or (y=='2018' and (l in RENAMED or l in('246','68/70') or y in B.get(l,{}))):continue
        m={'yr':num(r['AnnualBoardings'],0)}
        if l in RENAMED:m['was']=l;l=RENAMED[l]
        B[l][y]=m
# 2017 boardings per hour of service: the report lists the 25 highest and 25 lowest routes only (same method as 2018)
for r in src(2017,'bus_boardings_per_hour*.csv'):
    l=lab(r['Route']);l=RENAMED.get(l,l)
    if '2017' in B.get(l,{}):B[l]['2017']['bph']=num(r['BoardingsPerRevenueHour'],1)
# 2011 to 2016: read from the PDF reports by read_old_reports.py. 2010 covers only 86 routes, so it is left out.
OLDER=[str(y) for y in range(2011,2017)]
def older(n):return [r for r in rd(f'{T}/older/{n}.csv') if r['Year'] in OLDER]
def om(r,ks):return {k:v for k in ks if (v:=num(r[k],0 if k in('yr','wk','sat','sun') else 1))}
for r in older('bus_routes'):
    l=r['Name'];m=om(r,('yr','wk','sat','sun','bph','load','kmh'))
    if not m:continue   # the reports print zeros for a route that had not started yet
    if l in RENAMED:m['was']=l;l=RENAMED[l]
    B[l][r['Year']]=m
# TransLink reports these pairs together in the spreadsheets but apart in 2017, 2020 and 2021: add them up
for pair in [l for l in list(B) if '/' in l]:
    a,b=pair.split('/')
    for y in(*OLDER,'2017','2020','2021'):
        pa,pb=B.get(a,{}).get(y),B.get(b,{}).get(y)
        if pa and pb and y not in B[pair]:
            B[pair][y]={k:pa[k]+pb[k] for k in('yr','wk','sat','sun') if k in pa and k in pb}
            del B[a][y],B[b][y]
    for x in(a,b):
        if x in B and not B[x]:del B[x]
# how full, by time of day, fall weekdays, busier direction
BAND={'04:00-06:00':'4','06:00-09:00':'6','09:00-15:00':'9','15:00-18:00':'15','18:00-21:00':'18','21:00-24:00':'21','24:00-04:00':'24'}
def prof(l,y,h,v):
    if v is not None and y in B.get(l,{}):
        p=B[l][y].setdefault('prof',{});p[h]=max(p.get(h,0),round(v))
for r in src(2025,'tspr2025_bus_peakload*.csv'):
    if r['Season']=='Fall' and r['DayType']=='MF':prof(lab(r['Lineno_renamed']),r['SeasonYear'],r['HourRange'],num(r['Average_Peak_Load_Factor']))
for r in xl(glob.glob(T+'/2022/*timerange.xlsx')[0])[1:]:
    if len(r)==16 and r[2]=='MF' and r[3]=='Fall':
        for v in(r[13],r[15]):prof(lab(r[1]),r[0],BAND[r[4]],None if v=='NULL' else float(v)*100)
OLDNAME={}
word=lambda s:re.sub(r'\b(Stn|Exch|Ubc|Sfu|Bcit)\b',lambda m:{'Ubc':'UBC','Sfu':'SFU','Bcit':'BCIT'}.get(m[0],m[0]),re.sub(r'(\d)(St|Nd|Rd|Th)\b',lambda m:m[1]+m[2].lower(),s.strip().title()))
for l,n in json.load(open(T+'/route-lines/old-names.json')).items():OLDNAME[l]=word(n)
rows=list(csv.reader(open(glob.glob(T+'/2019/*bus-key*')[0],encoding='utf-8-sig')))
for r in rows[1:]:
    if r and r[0]:OLDNAME[lab(r[0])]=re.sub(r'\b(Stn|Exch|Ubc|Sfu|Bcit)\b',lambda m:{'Ubc':'UBC','Sfu':'SFU','Bcit':'BCIT'}.get(m[0],m[0]),r[2].strip().title())
SEASONAL={'42':'Spanish Banks (seasonal)','150':'White Pine Beach (seasonal)','179':'Buntzen Lake (seasonal)','222':'Metrotown / Phibbs Exchange'}
nomap=[]
LINES={int(re.search(r'(\d+)\.json',f)[1]):json.load(open(f)) for f in glob.glob(T+'/route-lines/2*.json')}   # year -> route -> pattern -> lines
NAMES={'R2':'Marine Drive'}   # today's schedule names it Marine-Willingdon, after its 2026 extension to Metrotown
OFFICIAL={int(y):o for y,o in json.load(open(T+'/route-lines/official.json')).items()};fromofficial=[]
KX,KY=111320*math.cos(math.radians(49.2)),110574
STEP=30
def dots(ls,step=STEP):
    """Points every 30 m along the lines, in metres."""
    out=[]
    for l in ls:
        for a,b in zip(l,l[1:]):
            ax,ay,bx,by=a[0]*KX,a[1]*KY,b[0]*KX,b[1]*KY;n=max(1,int(math.hypot(bx-ax,by-ay)/step))
            out+=[(ax+(bx-ax)*i/n,ay+(by-ay)*i/n) for i in range(n)]
    return out
def cells(pts,c=45):return {(int(x//c)+i,int(y//c)+j) for x,y in pts for i in(-1,0,1) for j in(-1,0,1)}
def missing(pts,cs,c=45):return [p for p in pts if (int(p[0]//c),int(p[1]//c)) not in cs]
def split(n):
    m=re.match(r'(.*-)([A-Z]*)(\d+)(.*)$',n);return (m[1],int(m[3]),len(m[4]),m[4]) if m else (n,99,9,'')
def mains(pat):
    """The main pattern in each direction."""
    best={}
    for n in pat:
        d,num,k,suf=split(n)
        if d not in best or (num,k,suf)<best[d][0]:best[d]=((num,k,suf),n)
    return [n for _,n in best.values()]
SCHED={2015,2016,2017,2025}   # from schedule files, which already hold only the common patterns
PC={}
def pd(num,y,n):
    """Cached (points, cells) for one pattern."""
    k=(num,y,n)
    if k not in PC:d=dots(LINES[y][num][n]);PC[k]=(d,cells(d))
    return PC[k]
RL={}
def route_line(num,y):
    if (num,y) in RL:return RL[num,y]
    pat=LINES.get(y,{}).get(num)
    if not pat:return None
    use=list(pat) if y in SCHED else mains(pat);have=set().union(*(pd(num,y,n)[1] for n in use));ref=None
    if y not in SCHED:   # a branch counts when another year's main lines, or a schedule's common ones, also run there
        for n in sorted(set(pat)-set(use),key=split):
            d,cs=pd(num,y,n);new=missing(d,have)
            if len(new)*STEP<=max(600,.15*STEP*len(d)):continue
            if ref is None:ref=set().union(*(pd(num,z,q)[1] for z,e in LINES.items() if z!=y and num in e for q in(e[num] if z in SCHED else mains(e[num]))))
            if len(missing(new,ref))<.1*len(new):use.append(n);have|=cs
    RL[num,y]=[l for n in use for l in pat[n]];return RL[num,y]
OLDNUM={v:k for k,v in RENAMED.items()}
nearest=[];CHG={}
def by_year(label,years):
    """[(lines, [years])], newest first; a year shares the next year's shape unless more than 300 m differs."""
    out=[]
    for y in sorted(years,reverse=True):
        ls=[]
        for q in label.split('/'):
            z=max(y,2015)   # nothing older is archived, so 2011 to 2014 use the fall 2015 lines
            got=route_line(q,z) or (route_line(OLDNUM[q],z) if q in OLDNUM else None)
            if not got and y<2015:got=route_line(q,2016) or (route_line(OLDNUM[q],2016) if q in OLDNUM else None)
            elif not got:
                for z in sorted(LINES,key=lambda z:(abs(z-y),z)):
                    got=route_line(q,z)
                    if got:nearest.append((label,y,z));break
            ls+=got or []
        o=OFFICIAL.get(y,{}).get(label) or OFFICIAL.get(y,{}).get(OLDNUM.get(label))
        if o:   # the archive misses some routes and branches: add its patterns that TransLink's own line follows, or use that line
            od=dots(o,60);gap=missing(od,cells(dots(ls))) if ls else od
            if len(gap)>.2*len(od):
                for q in label.split('/'):
                    q=q if q in LINES[y] else OLDNUM.get(q)
                    for n in sorted(LINES[y].get(q,{}),key=split):
                        left=missing(gap,pd(q,y,n)[1])
                        if len(left)<.6*len(gap):ls=ls+LINES[y][q][n];gap=left
            if len(gap)>.2*len(od):ls=o;fromofficial.append((label,y))
        if not ls:continue
        if out:
            if ls==prev:out[-1][1].append(y);continue
            prev=ls
            if not last:last=dots(out[-1][0]);last=(last,cells(last))
            b,cb=last;a=dots(ls)
            far=STEP*max(len(missing(a,cb)),len(missing(b,cells(a))))
            if far<300:out[-1][1].append(y);continue
            if far>=1500:CHG.setdefault(label,[]).append(min(out[-1][1]))
        out.append((ls,[y]));prev=ls;last=None
    return out
for label,y in B.items():
    parts=label.split('/');g=[byshort[p] for p in parts if p in byshort];ident='route-'+'-'.join(parts).lower()
    name=' + '.join(dict.fromkeys(NAMES.get(norm(x['route_short_name']),x['route_long_name']) for x in g)) or SEASONAL.get(label) or OLDNAME.get(label) or ' + '.join(OLDNAME[p] for p in parts if p in OLDNAME) or ('Community shuttle' if label[0]=='C' else 'Discontinued route')
    shapes=by_year(label,map(int,y));drawn={z for _,ys in shapes for z in ys}
    for ls,ys in shapes:feat({'type':'MultiLineString','coordinates':[[list(c) for c in l] for l in ls]},id=ident,ys=' '.join(map(str,sorted(ys))))
    for z,e in y.items():
        if int(z) not in drawn:e['nomap']=1;nomap.append(label+"'"+z[2:])
        if label in OLDNUM and z in('2018','2019'):e['was']=OLDNUM[label]
    real=CHG.get(label)
    ml=bool(shapes)
    recs.append(dict(id=ident,label=label,name=name,mode='rapid' if label[0]=='R' else 'night' if label[0]=='N' else 'bus',map=ml,former=not g,**({'chg':sorted(real)} if real else {}),y=dict(sorted(y.items()))))
# ---- rail + seabus + wce
rl={r['route_long_name']:i for i,r in routes.items() if r['route_type']!='3'}
stops={s['stop_id']:s for s in rd(G+'/stops.txt')}
parent=lambda s:stops[s['parent_station']] if s['parent_station'] else s
railtrip={}
for t in trips:
    if t['route_id'] in(rl['Canada Line'],rl['Expo Line'],rl['Millennium Line']) and t['shape_id']:railtrip.setdefault((t['route_id'],t['shape_id']),t['trip_id'])
want={v:k for k,v in railtrip.items()};seq=C.defaultdict(list)
_f=open(G+'/stop_times.txt',encoding='utf-8-sig');_h=next(_f)
for r in csv.DictReader([_h]+[l for l in _f if l[:l.index(',')] in want]):
    seq[r['trip_id']].append((int(r['stop_sequence']),float(r['shape_dist_traveled'] or 0),r['stop_id']))
def key(n):
    n=re.sub(r'\s+(stn|station)\b.*$','',n.lower()).replace('avenue','').replace('av','') if not n.lower().startswith('vancouver') else 'vancouver city'
    n=re.sub(r'[^a-z0-9]','',n.replace(' st','').replace('street',''))
    for a,b in(('commercial','comm'),('waterfront','waterfront'),('brentwood','brentwood'),('lougheed','lougheed'),('production','production'),('stadium','stadium'),('main','main'),('joyce','joyce'),('29th','29'),('22nd','22'),('lafarge','lafarge'),('mood','moody'),('sperling','sperling'),('seaisland','seaisland'),('yvr','yvr'),('coquitlam','coqu'),('langara','langara'),('oakridge','oakridge'),('richmondbrig','brighouse'),('vancouvercity','vcc_ctr')):
        if n.startswith(a):return b
    return n
cut={}
for tid,s in seq.items():
    s.sort();rid,sid=want[tid];pts=shp[sid]
    for (_,d0,a),(_,d1,b) in zip(s,s[1:]):
        ka,kb=key(parent(stops[a])['stop_name']),key(parent(stops[b])['stop_name']);k=frozenset((ka,kb))
        if k in cut or len(k)<2:continue
        def at(d):
            for p,q in zip(pts,pts[1:]):
                if p[3]<=d<=q[3]:
                    f=0 if q[3]==p[3] else (d-p[3])/(q[3]-p[3]);return(p[1]+f*(q[1]-p[1]),p[2]+f*(q[2]-p[2]))
            return(pts[-1][1],pts[-1][2])
        cut[k]=rnd(simp([at(d0)]+[(p[1],p[2]) for p in pts if d0<p[3]<d1]+[at(d1)],2e-5))
# Capstan opened in Dec 2024: before that trains ran Aberdeen - Bridgeport directly
_a,_b=cut[frozenset(('aberdeen','capstan'))],cut[frozenset(('capstan','bridgeport'))]
if _a[-1]!=_b[0]:
    if _a[0]==_b[0] or math.dist(_a[0],_b[0])<math.dist(_a[-1],_b[0]):_a=_a[::-1]
    if math.dist(_a[-1],_b[-1])<math.dist(_a[-1],_b[0]):_b=_b[::-1]
cut[frozenset(('aberdeen','bridgeport'))]=_a+_b
seg=C.defaultdict(lambda:C.defaultdict(float));meta={};out=C.defaultdict(float)   # out: passengers leaving Waterfront on each line
# TransLink reports Expo and Millennium together. Only these stations and the track between two of them are shared.
MILL={key(n+' Station') for n in('VCC-Clark','Renfrew','Rupert','Gilmore','Brentwood Town Centre','Holdom','Sperling-Burnaby Lake','Lake City Way','Burquitlam','Moody Centre','Inlet Centre','Coquitlam Central','Lincoln','Lafarge Lake-Douglas')}
EVER={key(n+' Station') for n in('Burquitlam','Moody Centre','Inlet Centre','Coquitlam Central','Lincoln','Lafarge Lake-Douglas')}   # opened December 2016
BOTH={key(n+' Station') for n in('Commercial-Broadway','Production Way-University','Lougheed Town Centre')}
def lines_of(ks):
    if ks<=BOTH:return['expo-line','millennium-line']
    return['millennium-line'] if ks<=MILL|BOTH else['expo-line']
def segrow(yr,mode,day,a,b,d,v):
    k=(mode,frozenset((key(a),key(b))))
    if len(k[1])<2:return
    seg[k][D[day]+yr]+=float(v)
    if 'waterfront' in k[1] and d=='Outbound':out[mode,D[day]+yr]+=float(v)
    if d=='Inbound' or k not in meta:meta[k]=(a,b)
for r in src(2019,'*raildaily-passenger*'):
    if r['Year'] in('2016','2017','2018'):segrow(r['Year'],r['Line'],r['DayType'],r['FromStn_Long'],r['ToStn_Long'],r['SegDir'],r['AvgDailyTravs'])
for y,years in((2023,{'2019','2022'}),(2025,{'2023','2024','2025'})):
    for r in src(y,'*rail_avgdailypassengervol*'):
        if r['TravYear'] in years:segrow(r['TravYear'],r['SegMode'],r['DayType'],r['FromStn_Long'],r['ToStn_Long'],r['SegDir'],r['AvgDailyVol'])
clean=lambda s:re.sub(r' Stn.*$','',s).replace('29th Av','29th Avenue').replace('Moody Center','Moody Centre').replace('Commercial Drive','Commercial-Broadway').replace('22nd St','22nd Street')
miss=[]
for k,v in seg.items():
    if k[1] not in cut:miss.append(meta[k]);continue
    a,b=map(clean,meta[k])
    on=['canada-line'] if k[0]=='C' else lines_of(k[1])
    for i,l in enumerate(on):   # shared track: Expo on the south side, Millennium on the north, as they part at each end; both with the combined passengers
        feat({'type':'LineString','coordinates':cut[k[1]]},id=l,seg=f'{a} – {b}'+(' (both lines)' if len(on)>1 else ''),**({'side':1-2*i} if len(on)>1 else {}),**({'since':2017 if not any(z.endswith('2016') for z in v) else 2016} if k[1]&EVER or k[1]==frozenset((key('Aberdeen Station'),key('Capstan Station'))) else {}),**{x:round(n) for x,n in v.items()})
hourly=C.defaultdict(lambda:C.defaultdict(lambda:[0]*24))
def hrow(yr,m,a,b,d,h,v):
    # both directions share one From/To pair (the inbound order); Direction tells them apart
    hourly[(m,yr)][' to '.join([clean(a),clean(b)][::1 if d=='Inbound' else -1])][int(h)]=round(float(v))
for r in src(2022,'*rollinghour*'):
    if r['DayType']=='MF' and r['Minute_15'] in('0','00'):hrow(r['Year'],r['Line'],r['FromStn_Long'],r['ToStn_Long'],r['Direction'],r['Hour_24'],r['AvgHrlyVol'])
for r in src(2025,'*rollinghour*'):
    if r['DayType']=='MF' and r['Minute_15']=='0':hrow(r['TravYear'],r['SegMode'],r['FromStn_Long'],r['ToStn_Long'],r['Direction'],r['Hour_24'],r['AvgHrlyVol'])
LINE={'Canada Line':('canada-line','C','Canada','Canada Line'),'Expo/Millennium':('expo-millennium','M','Expo/Mill','Expo and Millennium Lines'),'West Coast Express':('west-coast-express','W','WCE','West Coast Express')}
which=lambda s:LINE[next(k for k in LINE if s.startswith(k))]
rr={i:dict(id=i,label=l,name=n,mode='rail',map=True,former=False,y={}) for i,_,l,n in LINE.values()}
def rail(i,y):return rr[i]['y'].setdefault(y,{})
fl=lambda v:float(v.replace(',','')) if v and v.strip() not in('','NULL') else 0
# 2016-17: the report's dashboard gives the Canada Line; the rest of the SkyTrain station total is Expo/Millennium
CANADA={'2016':(43526000,133300,95800,81200),'2017':(46253000,140300,107700,88400)}
tot=C.defaultdict(float)
for r in src(2019,'*skytrainannual*'):tot[r['Calendar_Year'],'yr']+=fl(r['Annual_Station_Boardings'])
for r in src(2019,'*skytraindaily-boardings*'):tot[r['Calendar_Year'],D[r['Day_Type']]]+=fl(r['Average_Daily_Station_Boardings'])
for y,c in CANADA.items():
    for k,v in zip(('yr','wk','sat','sun'),c):rail('canada-line',y)[k]=v;rail('expo-millennium',y)[k]=round(tot[y,k]-v,-3 if k=='yr' else -2)
for r in src(2019,'*west-coast*'):
    if r['Calendar_Year'] in CANADA and r['Day_Type']=='MF':e=rail('west-coast-express',r['Calendar_Year']);e['wk']=e.get('wk',0)+round(fl(r['Average_Daily_Station_Boardings']))
for r in src(2022,'*annual_boarding_by_line*'):
    i=which(r['Line'])[0];e=rail(i,r['Calendar_Year']);e['yr']=e.get('yr',0)+round(fl(r['Annual_Boardings']))
    if i!='west-coast-express' or r['Day_Type']=='MF':e[D[r['Day_Type']]]=round(fl(r['Average_Daily_Boardings']))
for y,f in((2020,'*avg-daily-skytrain*'),(2021,'*avg-daily-skytrain*')):
    for r in src(y,f):
        e=rail(which(r['Mode/Line'])[0],str(y));k=D[r['DayType']];e[k]=e.get(k,0)+round(fl(r['AvgDailyBoardings']))
for r in src(2025,'*rail_ridership*'):
    e=rail(which(r['Mode'])[0],r['CalendarYear']);e.update(yr=num(r['Annual_Boardings'],0),wk=num(r['AvgBrdgs_MF'],0),sat=num(r['AvgBrdgs_Sat'],0),sun=num(r['AvgBrdgs_SunHol'],0))
for i,m,_,_ in LINE.values():
    for y,e in rr[i]['y'].items():
        h=hourly.get((m,y))
        if h:b=max(h,key=lambda z:max(h[z]));e['hour']=h[b];e['hourAt']=b
def h12(s):
    m=re.match(r'(\d+):00(?: (AM|PM))? to \d+:00 (AM|PM)',s)
    return int(m[1])%12+(12 if (m[2] or m[3])=='PM' else 0)
wh=C.defaultdict(lambda:[0]*24)
for y,f,c,dc in((2022,'*wce_avgdaily*','Calendar_Year','Day_Type'),(2025,'*wce_yearstationdaytypehourly*','CalendarYear','DayType')):
    for r in src(y,f):
        if r[dc]=='MF':wh[r[c]][h12(r['Hour'])]+=fl(r['Average_Daily_Station_Boardings'])
for yr,h in wh.items():rail('west-coast-express',yr).update(hour=[round(x) for x in h],hourAt='all stations')
sb=dict(id='seabus',label='SeaBus',name='Waterfront to Lonsdale Quay',mode='rail',map=True,former=False,y={})
IND={'Annual Boardings':('yr',1),'Average Boardings per Revenue Hour':('bph',1),'Average Daily Boardings by Day Type: Mon-Fri':('wk',1),'Average Daily Boardings by Day Type: Saturday':('sat',1),'Average Daily Boardings by Day Type: Sunday/Holidays':('sun',1),'Peak Passenger Load (Factor)':('load',100)}
for y,k,v in xl(glob.glob(T+'/2019/*seabus-annual*.xlsx')[0])[1:]:
    if y in YEARS and k.strip() in IND:a,m=IND[k.strip()];x=float(v)*m;sb['y'].setdefault(y,{})[a]=round(x,1) if a in('bph','load') else round(x)
for y,f,c,cols in((2022,'*seabus_keyindicators_year.csv','Year',['Annual_APC_Boardings','AVG_Daily_APC_Boardings_MF','AVG_Daily_APC_Boardings_Sat','AVG_Daily_APC_Boardings_SunHol','Average_APC_Boarding_Per_Revenue_Hour','Average_Peak_Load_Factor']),(2025,'*seabus_year.csv','CalendarYear',['AnnualBoardings','AVG_Daily_Boardings_MF','AVG_Daily_Boardings_Sat','AVG_Daily_Boardings_SunHol','Boarding_Per_Revenue_Hours','AvgPkLoadFactor'])):
    for r in src(y,f):sb['y'][r[c]]={k:num(r[q],1 if k in('bph','load') else 0) for k,q in zip(('yr','wk','sat','sun','bph','load'),cols)}
for r in src(2021,'*seabus*'):e=sb['y'].setdefault('2021',{});k=D[r['DayType']];e[k]=e.get(k,0)+int(r['AvgDailyBoardings'])
def sbh(y,h,v):
    e=sb['y'][y];e.setdefault('hour',[0]*24);e['hourAt']='both directions, fall';e['hour'][int(h)%24]+=round(float(v))
nb=C.defaultdict(lambda:[0,0])   # (year, day) -> SeaBus passengers northbound, southbound, fall
DT={'Mon-Fri':'wk','Saturday':'sat','Sunday/Holidays':'sun',**D}
for r in src(2019,'*seabuspassenger*'):
    if r['Year'] in('2017','2018') and r['Sheet']=='Fall':nb[r['Year'],DT[r['Day_Type']]][r['Direction']!='Northbound']+=float(r['Hourly Volume'])
    if r['Year'] in('2017','2018') and r['Sheet']=='Fall' and r['Day_Type']=='Mon-Fri':sbh(r['Year'],r['Start_Hour_24'],r['Hourly Volume'])
for y,f,c,s,d,h,years in((2022,'*seabus_hourly*','SheetYear','SheetSeason','DayType','Hour_24',{'2019','2022'}),(2025,'*seabus_capvol*','SeasonYear','Season','day_type','Hourly',{'2023','2024','2025'})):
    for r in src(y,f):
        if r[c] in years and r[s]=='Fall':nb[r[c],D[r[d]]][r['Direction']!='Northbound']+=float(r['AvgDailyVolume'])
        if r[c] in years and r[s]=='Fall' and r[d]=='MF':sbh(r[c],r[h],r['AvgDailyVolume'])
for r in older('rail_lines'):   # these reports have no Expo and Millennium totals before 2016
    if r['Year']!='2016' and r['Name'] in LINE:rail(LINE[r['Name']][0],r['Year']).update(om(r,('yr','wk','sat','sun')))
for r in older('seabus'):
    if r['Year'] not in sb['y'] or not sb['y'][r['Year']].get('wk'):sb['y'][r['Year']]=om(r,('yr','wk','sat','sun','bph','load'))
for e in list(rr.values())+[sb]:e['y']=dict(sorted(e['y'].items()))
recs+=list(rr.values())+[sb]
feat({'type':'MultiLineString','coordinates':lines(rl['SeaBus'])},id='seabus')
feat({'type':'MultiLineString','coordinates':lines(rl['West Coast Express'])},id='west-coast-express')
# ---- stations
sp={}
for s in stops.values():
    if s['location_type']=='1':sp[key(s['stop_name'])]=(s['stop_name'],float(s['stop_lon']),float(s['stop_lat']))
stn={}
def st(name,sysm,y,k,v):
    q=key(name)
    if q not in sp:
        if ('station',name) not in miss:miss.append(('station',name))
        return
    if v is None:return
    e=stn.setdefault((q,sysm),{'name':sp[q][0],'sys':sysm,'xy':[round(sp[q][1],5),round(sp[q][2],5)]});e[k+y]=e.get(k+y,0)+v
for r in src(2019,'*skytrainannual*'):
    if r['Calendar_Year'] in CANADA:st(r['Station_Name'],'sky',r['Calendar_Year'],'yr',num(r['Annual_Station_Boardings'],0))
for r in src(2019,'*skytraindaily-boardings*'):
    if r['Calendar_Year'] in CANADA:st(r['Station_Name'],'sky',r['Calendar_Year'],D[r['Day_Type']],num(r['Average_Daily_Station_Boardings'],0))
for r in src(2019,'*west-coast*'):
    if r['Calendar_Year'] in CANADA and r['Day_Type']=='MF':st(r['Station_Name'],'wce',r['Calendar_Year'],'wk',num(r['Average_Daily_Station_Boardings'],0))
for r in src(2022,'*skytrain_boardings*'):st(r['Station_Name'],'sky',r['Calendar_Year'],'yr',num(r['Annual_Station_Boardings'],0))
for r in src(2022,'*skytrain_avgdaily*'):st(r['Station_Name'],'sky',r['Calendar_Year'],D[r['Day_Type']],num(r['Average_Daily_Station_Boardings'],0))
for r in src(2022,'*wce_boardings*'):st(r['Station_Name'],'wce',r['Calendar_Year'],'yr',num(r['Annual_Station_Boardings'],0))
WF={('expo',r['Year'],'wk'):int(r['wk']) for r in older('stations_expo') if r['Name']=='Waterfront Station'}
for r in older('stations_canada_line'):   # Waterfront here is its Canada Line half only
    for k in('yr','wk','sat','sun'):
        if r['Name']=='Waterfront Station':WF[r['Year'],k]=num(r[k],0)
        if r['Name']!='Waterfront Station' or (r['Year'],k)==('2011','wk'):st(r['Name'],'sky',r['Year'],k,num(r[k],0) or None)
for r in older('stations_expo')+older('stations_millennium'):   # one-day counts, 2011; Commercial-Broadway is in both files
    if not r['Name'].startswith('Commercial ('):st('Commercial-Broadway Station' if r['Name'].startswith('Broadway (') else r['Name'],'sky',r['Year'],'wk',num(r['wk'],0))
wd=C.defaultdict(float)
for r in src(2022,'*wce_avgdaily*'):
    if r['Day_Type']=='MF':wd[r['Station_Name'],r['Calendar_Year']]+=fl(r['Average_Daily_Station_Boardings'])
for (n,y),v in wd.items():st(n,'wce',y,'wk',round(v))
for y in(2020,2021):
    for r in src(y,'*avg-daily-skytrain*'):
        w=r['Mode/Line'].startswith('West')
        if not w or r['DayType']=='Mon-Fri':st(r['Station'],'wce' if w else 'sky',str(y),D[r['DayType']],num(r['AvgDailyBoardings'],0))
for f,sysm in(('*skytrain_yearstation.csv','sky'),('*wce_yearstation.csv','wce')):
    for r in src(2025,f):
        for k,c in(('yr','AnnualStationBrdgs'),('wk','AvgStationBrdgs_MF'),('sat','AvgStationBrdgs_Sat'),('sun','AvgStationBrdgs_SunHol')):st(r['StationName'],sysm,r['CalendarYear'],k,num(r.get(c),0))
# ---- split Expo/Millennium: boardings at one-line stations go to that line; at shared stations they are divided by the
# passengers each line carries on its own tracks beside the station. 2020-21 have no track counts, so use the mean of 2019 and 2022.
def share(y,d):
    def vol(*ps):return sum(seg[('M',frozenset(map(key,p)))][d+y] for p in ps)
    B=('Commercial-Broadway Stn',);L='Lougheed Stn'
    e1=vol(('Nanaimo Stn',*B),(*B,'Main Street Stn'));m1=vol(('Renfrew Stn',*B),(*B,'VCC-Clark Stn'))
    e2=vol(('Braid Stn',L));m2=vol(('Burquitlam Stn',L),('Production Way Stn','Lake City Way Stn'))
    assert min(e1,m1,e2,m2)>0,(y,d,e1,m1,e2,m2)
    return e1/(e1+m1),e2/(e2+m2)
combo=next(r for r in recs if r['id']=='expo-millennium');recs.remove(combo)
two={i:dict(id=i,label=l,name=n,mode='rail',map=True,former=False,y={}) for i,l,n in(('expo-line','Expo','Expo Line'),('millennium-line','Millennium','Millennium Line'))}
for y,c in combo['y'].items():
    for k in('yr','wk','sat','sun'):
        if c.get(k) is None:continue
        d='wk' if k=='yr' else k;a,b=share(y,d) if y not in('2020','2021') else [sum(x)/2 for x in zip(share('2019',d),share('2022',d))]
        g=lambda q:stn.get((q,'sky'),{}).get(k+y,0)
        mill=sum(map(g,MILL));cb=g(key('Commercial-Broadway Station'));lp=sum(map(g,BOTH))-cb
        m=round(mill+cb*(1-a)+lp*(1-b))
        for i,v in(('millennium-line',m),('expo-line',round(c[k])-m)):
            e=two[i]['y'].setdefault(y,{});e[k]=v;e.setdefault('all',{})[k]=round(c[k]);e.setdefault('sh',{})[k]=round(cb+lp)
    h=hourly.get(('M',y),{})
    for i in two:
        own={n:v for n,v in h.items() if lines_of(frozenset(map(key,n.split(' to '))))==[i]}
        if own:b=max(own,key=lambda z:max(own[z]));two[i]['y'][y].update(hour=own[b],hourAt=b)
recs+=two.values()
for (q,sysm),e in stn.items():
    e['on']='west-coast-express' if sysm=='wce' else 'canada-line expo-line' if q=='waterfront' else ' '.join(['millennium-line'] if q in MILL else ['expo-line','millennium-line'] if q in BOTH else ['canada-line'] if any(k[0]=='C' and q in k[1] for k in seg) else ['expo-line'])
# ---- stations as records of their own, with weekday boardings (hour) and exits (off) by hour
sh=C.defaultdict(lambda:([0]*24,[0]*24))
for y,f,c,years,nm,dc,sysm in((2019,'*skytraindaily-ridership*','Calendar_Year',{'2016','2017','2018'},'Station_Name','Day_Type','sky'),(2023,'*skytainavgalights*','CalendarYear',{'2019','2022'},'StationName','DayType','sky'),(2025,'*skytrainavgalights*','CalendarYear',{'2023','2024','2025'},'StationName','DayType','sky'),
  (2022,'*wce_avgdaily*','Calendar_Year',{'2018','2019','2022'},'Station_Name','Day_Type','wce'),(2025,'*wce_yearstationdaytypehourly*','CalendarYear',{'2023','2024','2025'},'StationName','DayType','wce')):
    for r in src(y,f):
        if r[c] in years and r[dc]=='MF':
            on,off=sh[key(r[nm]),sysm,r[c]];h=h12(r['Hour']);on[h]+=round(fl(r['Average_Daily_Station_Boardings']));off[h]+=round(fl(r['Average_Daily_Station_Alightings']))
SHORT={'canada-line':'Canada','expo-line':'Expo','millennium-line':'Mill','west-coast-express':'WCE'}
# An interchange is one station made of parts, one per line. TransLink counts SkyTrain passengers per station, not per line, so:
#   Waterfront: divided by the passengers leaving on each line, which there is everyone boarding; the two add up to the count within 3%
#   Commercial-Broadway, Lougheed, Production Way: divided as in the Expo/Millennium split above
#   SeaBus: Waterfront boards its northbound half. West Coast Express has its own counts.
def mean(f,y,d):return f(y,d) if y not in('2020','2021') else (f('2019',d)+f('2022',d))/2
def wshare(y,d):c,m=out['C',d+y],out['M',d+y];return c/(c+m) if c and m else None
def north(y,k):
    d='wk' if k=='yr' else k;a,b=nb[y,d];return a/(a+b) if a+b else .5
def parts(q,y):
    """{line: {measure: passengers}} for one station and year"""
    sky=stn.get((q,'sky'),{});w=stn.get((q,'wce'),{});o=C.defaultdict(dict);L=sky.get('on','').split()
    for k in('yr','wk','sat','sun'):
        d='wk' if k=='yr' else k;v=sky.get(k+y)
        if len(L)==1 and v is not None:o[L[0]][k]=v
        elif q=='waterfront' and int(y)<2016:
            for l,x in(('canada-line',WF.get((y,k))),('expo-line',WF.get(('expo',y,k)))):
                if x:o[l][k]=x
        elif len(L)>1 and v is not None and y!='2011':
            if q=='waterfront':c=mean(wshare,y,d);o['canada-line'][k]=round(v*c);o['expo-line'][k]=v-round(v*c)
            else:c=mean(lambda y,d:share(y,d)[0 if q==key('Commercial-Broadway Station') else 1],y,d);o['expo-line'][k]=round(v*c);o['millennium-line'][k]=v-round(v*c)
        if w.get(k+y) is not None:o['west-coast-express'][k]=w[k+y]
        if q=='waterfront' and (sb['y'].get(y) or {}).get(k):o['seabus'][k]=round(sb['y'][y][k]*north(y,k))
    return {l:o[l] for l in ORDER if l in o}
ORDER=['expo-line','millennium-line','canada-line','west-coast-express','seabus']
for r in src(2021,'*seabus*'):nb['2021',D[r['DayType']]]['Waterfront' not in r['Terminal']]+=int(r['AvgDailyBoardings'])
STID={}
for q in dict.fromkeys(q for q,_ in stn):
    sky,w=stn.get((q,'sky')),stn.get((q,'wce'));e=sky or w
    n=re.sub(r' Station$','',e['name']);i='station-'+('' if sky else 'wce-')+re.sub('[^a-z0-9]+','-',n.lower()).strip('-');STID[q]=i
    l=[x for x in ORDER if x in ((sky or {}).get('on','')+' '+(w or {}).get('on','')).split() or x=='seabus' and q=='waterfront'];ys={}
    for y in YEARS:
        pt=parts(q,y);v={}
        for k in('yr','wk','sat','sun'):
            whole=(sky or w).get(k+y)            # no total unless SkyTrain is counted in full
            if whole is not None:v[k]=whole+sum(e[k] for x,e in pt.items() if k in e and x in(['west-coast-express'] if sky else [])+['seabus'])
        s1,s2=sh[q,'sky',y],sh[q,'wce',y]
        if sum(s1[0]) or not sky and sum(s2[0]):
            v['hour']=[a+b for a,b in zip(s1[0],s2[0])];v['off']=[a+b for a,b in zip(s1[1],s2[1])]
            if sky and w or q=='waterfront':v['of']='SkyTrain and West Coast Express' if sum(s2[0]) else 'SkyTrain'
        if len(l)>1 and pt:v['p']=pt
        if v:ys[y]=v
    recs.append(dict(id=i,label='Interchange' if len(l)>1 else {'millennium-line':'Millennium'}.get(l[0],SHORT[l[0]]),name=n,mode='station',on=l,map=True,former=False,y=ys))
far=lambda a,b:math.hypot((a[0]-b[0])*KX,(a[1]-b[1])*KY)
def snap(xy,line):
    """The nearest point on a line."""
    best=(9e9,xy)
    for f in feats:
        if f['properties']['id']!=line:continue
        g=f['geometry']
        for l in(g['coordinates'] if g['type']=='MultiLineString' else [g['coordinates']]):
            for a,b in zip(l,l[1:]):
                dx,dy=(b[0]-a[0])*KX,(b[1]-a[1])*KY;L=dx*dx+dy*dy;t=max(0,min(1,((xy[0]-a[0])*KX*dx+(xy[1]-a[1])*KY*dy)/L)) if L else 0
                p=[a[0]+t*(b[0]-a[0]),a[1]+t*(b[1]-a[1])];best=min(best,(far(p,xy),p))
    return best
# ---- bus loops and exchanges (fall, buses only): totals from exchange_point, routes at each from bus_stop_exchange_only
def ex(n):return list(csv.DictReader(open(f'{T}/exchanges/{n}.csv',encoding='utf8')))
DAYS=(('wk','MF','MF_Avg_Daily_Boardings','MF_Avg_Daily_Alightings'),('sat','Sat','Sat_Avg_Daily_Boardings','Sat_Avg_Daily_Alighting'),('sun','SunHol','SunHol_Avg_Daily_Boardi','SunHol_Avg_Daily_Alight'))
OFF={'MF':'Line_Avg_Daily_Alightings_MF','Sat':'Line_Avg_Daily_Alightings_Sat','SunHol':'Line_Avg_Daily_Alightings_SunHo'}
same=lambda n:'Lynn Valley' if n.startswith('Lynn Valley') else n
at=C.defaultdict(lambda:C.defaultdict(lambda:C.defaultdict(float)))   # (exchange,year) -> route -> wk/wkoff/...
for r in ex('bus_stop_exchange_only'):
    for n in {same(x.strip()) for x in r['Exchange_Connections'].split(';')}:
        for k,d,_,_ in DAYS:
            o=at[n,r['TSPR_Year']][lab(r['Line_Number'])];o[k]+=fl(r['Line_Avg_Daily_Boardings_'+d]);o[k+'off']+=fl(r[OFF[d]])
# Where a loop's dot goes: the middle of its bays, weighted by riders. TransLink's own centre point also counts stops blocks away
# (Park Royal's was 120 m off). Where marked bays carry under half the riders, every stop counts.
where=C.defaultdict(lambda:C.defaultdict(lambda:[0,None,False]))
for r in ex('bus_stop_exchange_only'):
    if 'seabus' in r['Line_Number'].lower():continue   # buses only; one SeaBus row is filed under YVR-Airport by mistake
    for n in {same(x.strip()) for x in r['Exchange_Connections'].split(';')}:
        z=where[n,r['TSPR_Year']][r['Stop_Number']];z[0]+=fl(r['Line_Avg_Daily_Boardings_MF'])+fl(r['Line_Avg_Daily_Alightings_MF'])
        z[1]=(float(r['Stop_Longitude']),float(r['Stop_Latitude']));z[2]=bool(re.search(r'\bbay\b ?\d|unload',r['Stop_Name'],re.I))
def middle(n):
    """The point with the least rider-weighted distance to the stops, from the newest year."""
    ys=[y for m,y in where if m==n]
    if not ys:return None
    a=list(where[n,max(ys)].values());b=[z for z in a if z[2]]
    if sum(z[0] for z in b)<.5*sum(z[0] for z in a):b=a
    P=[(max(z[0],1),z[1]) for z in b];x=[sum(w*q[i] for w,q in P)/sum(w for w,_ in P) for i in(0,1)]
    for _ in range(200):
        W=[w/max(1,math.hypot((x[0]-q[0])*KX,(x[1]-q[1])*KY)) for w,q in P];x=[sum(w*q[i] for w,(_,q) in zip(W,P))/sum(W) for i in(0,1)]
    return x
loops={}
known={r['label']:r['id'] for r in recs if r['mode'] in('bus','rapid','night')}
FULL={'UBC':'UBC Exchange','SFU':'SFU Exchange','Marpole':'Marpole Loop','Kootenay':'Kootenay Loop','Dunbar':'Dunbar Loop','NightBus District':'NightBus District (downtown)','Tsawwassen Ferry Terminal':'Tsawwassen Ferry Terminal','Capilano University':'Capilano University','Horseshoe Bay':'Horseshoe Bay','Edgemont Village':'Edgemont Village','Deep Cove':'Deep Cove','Snug Cove':'Snug Cove','Park Royal':'Park Royal','Knight Street-Marine Drive':'Knight Street and Marine Drive','Caulfeild':'Caulfeild','Lynn Valley':'Lynn Valley'}
stid={re.sub(r' Station$','',e['name']):STID[q] for (q,_),e in stn.items()}
stid['Lonsdale Quay']='station-lonsdale-quay'
for r in ex('exchange_point'):
    n,y=same(r['Exchange_Name']),r['TSPR_Year'];rows={l:v for l,v in at.get((n,y),{}).items() if not re.search('Line|Express',l)};sea=rows.pop('SeaBus',None)
    v={}
    for k,_,c,o in DAYS:
        on,off=fl(r['BusExch_'+c]),fl(r['BusExch_'+o])
        if sea and y=='2024':on-=sea[k];off-=sea[k+'off']                 # only the 2024 table counts SeaBus passengers here
        so=sum(x[k+'off'] for x in rows.values())
        if off<.5*so:off=so                                              # Coquitlam Central 2022-23: the table's exits are far below its own routes
        v[k]=round(on);v[k+'off']=round(off)
    if not v['wk']:continue
    v['at']=[[l,known.get(RENAMED.get(l,l.replace('68/70','68')),''),round(x['wk']),round(x['wkoff'])] for l,x in sorted(rows.items(),key=lambda z:-z[1]['wk']) if x['wk'] or x['wkoff']]
    e=loops.setdefault(n,dict(id='loop-'+re.sub('[^a-z0-9]+','-',n.lower()).strip('-'),label='Station' if r['Exchange_Primary_Type']=='Station' else 'Loop',name=FULL.get(n) or n+(' Station' if r['Exchange_Primary_Type']=='Station' else ' Loop' if r['Exchange_Primary_Type']=='Loop' else ' Exchange'),mode='loop',map=True,former=False,y={},stn=stid.get(n)))
    e['y'][y]=v;e['xy']=[round(float(r['Exch_Centre_Longitude']),5),round(float(r['Exch_Centre_Latitude']),5)]
# 2025 loops: TransLink has no counts yet. Each route's riders at a loop in the last count grow as that route did, fall to fall, region-wide.
HRS={'4':2,'6':3,'9':6,'15':3,'18':3,'21':3,'24':4}   # length of each time range
def falls(v):
    """Fall riders on one average day, by (route, year, day type), from one report's seasonal table."""
    o=C.defaultdict(float);n=lambda x:0. if (x or '').strip() in('','NULL') else float(x.replace(',',''))
    for r in csv.DictReader(open(f'{T}/{v}/tspr{v}_bus_yearlinedaytypeseasontimerange.csv',encoding='utf-8-sig')):
        if r['Season']=='Fall':
            l='/'.join(x.lstrip('0') for x in r['Lineno_renamed'].split('/'))
            o[l,r['SeasonYear'],{'MF':'wk','SAT':'sat'}.get(r['DayType'].upper(),'sun')]+=2*HRS[r['Hour_Range']]*n(r['Average_Trips_Per_Clock_Hour_Per_Direction'])*n(r['Average_Boardings_Per_Trip'])
    return o
def onward(n,e,a,b,F):
    """A loop's year b from its year a. Routes without fall figures follow the region; none more than doubles or halves."""
    v={}
    for k in('wk','sat','sun'):
        both=[(F[l,a,d],F[l,b,d]) for l,y,d in list(F) if y==a and d==k and F.get((l,a,k)) and F.get((l,b,k))]
        g0=sum(q for _,q in both)/sum(p for p,_ in both)
        g=lambda l:max(.5,min(2,F[l,b,k]/F[l,a,k])) if F.get((l,a,k)) and F.get((l,b,k)) else g0
        rows={l:x for l,x in at[n,a].items() if l!='SeaBus' and not re.search('Line|Express',l)}
        for o in(k,k+'off'):
            w=sum(x[o] for x in rows.values());v[o]=e['y'][a][o]*(sum(x[o]*g(l) for l,x in rows.items())/w if w else g0)
        if k=='wk':v['at']=[[l,i,on*g(l),off*g(l)] for l,i,on,off in e['y'][a]['at']]
    return v
def tidy(x):return round(x,-2) if x>=1000 else round(x,-1) if x>=100 else round(x)
import statistics
for a,b in(('2022','2023'),('2023','2024')):          # how it would have done in years TransLink did count
    F=falls(b)
    for k in('wk','sat','sun'):
        q=[(onward(n,e,a,b,F)[k],e['y'][a][k],e['y'][b][k]) for n,e in loops.items() if a in e['y'] and b in e['y'] and e['y'][b][k]>=1000]
        print('loop estimate',a,'to',b,k,len(q),'loops, typical error %.1f%%'%(100*statistics.median(abs(x/z-1) for x,_,z in q)),'against %.1f%% for repeating the last count'%(100*statistics.median(abs(y/z-1) for _,y,z in q)),'within 10%%: %d and %d'%(sum(abs(x/z-1)<=.1 for x,_,z in q),sum(abs(y/z-1)<=.1 for _,y,z in q)))
F=falls('2025')
for n,e in loops.items():
    if '2024' in e['y'] and '2025' not in e['y']:
        v=onward(n,e,'2024','2025',F)
        e['y']['2025']={**{k:int(tidy(x)) for k,x in v.items() if k!='at'},'at':sorted(([l,i,int(tidy(p)),int(tidy(q))] for l,i,p,q in v['at']),key=lambda z:-z[2]),'est':['wk','sat','sun']}
shift=[]
for e in loops.values():
    old=e.pop('xy');e['y']=dict(sorted(e['y'].items()));recs.append(e)
    n=next(k for k,v in loops.items() if v is e);xy=middle(n) or old
    d,on=min((snap(xy,i) for i in {a[1] for a in e['y'][max(e['y'])]['at'] if a[1]}),default=(9e9,xy))
    if d<40:xy=on
    xy=[round(c,5) for c in xy];shift.append((round(far(old,xy)),n))
    feats.append({'type':'Feature','properties':{'id':e['id'],'name':e['name'],'loop':1 if e['label']=='Loop' else 2},'geometry':{'type':'Point','coordinates':xy}})
for r in recs:
    if r['mode']=='station':
        l=next((e['id'] for e in loops.values() if e['stn']==r['id']),None)
        if l:r['loop']=l
print('loops moved furthest',sorted(shift,reverse=True)[:14])
print('loops',len(loops),'without a matching station',[n for n,e in loops.items() if e['label']=='Station' and not e['stn']],'routes not in list',sorted({x[0] for e in loops.values() for y in e['y'].values() for x in y['at'] if not x[1]}))
def extend(line,end,to):
    """Carry a line that stops short of its last platforms on to them."""
    done=None;to=[round(c,5) for c in to]
    for f in feats:
        if f['properties']['id']!=line:continue
        g=f['geometry']
        for l in(g['coordinates'] if g['type']=='MultiLineString' else [g['coordinates']]):
            if far(l[0],end)<3:l.insert(0,to);done=to
            elif far(l[-1],end)<3:l.append(to);done=to
    if done:print('line carried on to its platforms',line,to)
    return done
# each part sits where its own platforms are, on its own line; parts within 15 m share a dot, and a link joins the rest
plat=C.defaultdict(list)
for tid,ss in seq.items():
    for _,_,x in ss:plat[key(parent(stops[x])['stop_name']),{v:k for k,v in rl.items()}[want[tid][0]].lower().replace(' ','-')].append((float(stops[x]['stop_lon']),float(stops[x]['stop_lat'])))
for x in stops.values():
    if x['parent_station'] and x['zone_id'].startswith('WCE'):plat[key(parent(x)['stop_name']),'west-coast-express'].append((float(x['stop_lon']),float(x['stop_lat'])))
moved=[];byid={r['id']:r for r in recs}
# Lonsdale Quay, the SeaBus terminal in North Vancouver: boardings are the southbound half
STID['lonsdale-quay']='station-lonsdale-quay'
recs.append(dict(id='station-lonsdale-quay',label='SeaBus',name='Lonsdale Quay',mode='station',on=['seabus'],map=True,former=False,
    y={y:{k:round(e[k])-round(e[k]*north(y,k)) for k in('yr','wk','sat','sun') if e.get(k)} for y,e in sb['y'].items() if e.get('wk')}))
recs[-1]['loop']='loop-lonsdale-quay'
byid['station-lonsdale-quay']=recs[-1]
plat['lonsdale-quay','seabus']=[(-123.083309,49.310142)]
plat['waterfront','seabus']=[(-123.110003,49.286592)]
for q,i in STID.items():
    spots=[];r=byid[i]
    for l in r['on']:
        ps=plat.get((q,l)) or [stn.get((q,'sky')) or stn[q,'wce']][0:1];ps=[p if isinstance(p,tuple) else tuple(p['xy']) for p in ps]
        mid=[sum(p[0] for p in ps)/len(ps),sum(p[1] for p in ps)/len(ps)];d,xy=snap(mid,l)
        if d>90:xy=extend(l,xy,mid) or xy
        moved.append((round(d),r['name'],l))
        near=next((s for s in spots if far(s[0],xy)<15),None)
        if near:near[1].append(l)
        else:spots.append((xy,[l]))
    if len(spots)>1:   # shortest chain through the parts
        import itertools
        best=min(itertools.permutations(spots),key=lambda o:sum(far(a[0],b[0]) for a,b in zip(o,o[1:])))
        feats.append({'type':'Feature','properties':{'id':i,'name':r['name']+' Station','link':1},'geometry':{'type':'LineString','coordinates':[[round(c,5) for c in s[0]] for s in best]}})
        print('interchange',r['name'],[(s[1],round(far(s[0],best[0][0]))) for s in best])
    for xy,ls in spots:feats.append({'type':'Feature','properties':{'id':i,'name':r['name']+' Station','on':' '.join(ls),'station':1},'geometry':{'type':'Point','coordinates':[round(c,5) for c in xy]}})
# ---- estimates for years TransLink left out; each year lists its estimated measures in 'est'
byid={r['id']:r for r in recs}
def ratio(r,k,years):
    """Riders on one such day per yearly rider, from years with both; none if the route changed too much between them."""
    q=[r['y'][y][k]/r['y'][y]['yr'] for y in years if r['y'].get(y,{}).get(k) and r['y'][y].get('yr')]
    return sum(q)/len(q) if q and max(q)/min(q)<1.35 else None
def fill(r,y,years):
    e=r['y'][y]
    for k in('wk','sat','sun'):
        q=ratio(r,k,years)
        if e.get(k) is None and e.get('yr') and q:e[k]=round(e['yr']*q);e.setdefault('est',[]).append(k)
# 2017 buses have yearly totals only. The same sum for 2018 lands within 3% for nine routes in ten.
for r in recs:
    if r['mode'] in('bus','rapid','night') and '2017' in r['y']:fill(r,'2017',('2016','2018'))
# Yearly boardings from TransLink's 2015 Statutory Annual Report, p. 94, thousands. Expo and Millennium are one figure there: split as in 2016.
ANN={r['Year']:r for r in csv.DictReader(open(f'{T}/older/rail_yearly_annual_report.csv',encoding='utf8'))};EM,WCE=({y:int(r[c]) for y,r in ANN.items()} for c in('Expo and Millennium (thousands)','West Coast Express (thousands)'))
ex,mi=byid['expo-line'],byid['millennium-line'];share=ex['y']['2016']['yr']/(ex['y']['2016']['yr']+mi['y']['2016']['yr'])
for y,n in EM.items():
    for r,q in((ex,share),(mi,1-share)):
        r['y'][y]={**r['y'].get(y,{}),'yr':round(n*q)*1000,'est':['yr']};fill(r,y,('2017','2018'))
for y,n in WCE.items():
    r=byid['west-coast-express'];r['y'].setdefault(y,{})['yr']=n*1000;fill(r,y,('2012','2014'))
for r in(ex,mi,byid['west-coast-express']):r['y']=dict(sorted(r['y'].items()))
print('estimated',{y:sum('wk' in r['y'].get(y,{}).get('est',[]) for r in recs) for y in('2011','2013','2017')},'2017 buses still without a weekday',[r['label'] for r in recs if r['mode'] in('bus','rapid','night') and '2017' in r['y'] and r['y']['2017'].get('wk') is None])
dump=lambda rows:'[\n'+',\n'.join(json.dumps(r,ensure_ascii=False,separators=(',',':')) for r in rows)+'\n]\n'
open(OUT+'/routes.json','w',encoding='utf8').write(dump(recs));open(OUT+'/network.json','w',encoding='utf8').write(dump(feats))
print('records',len(recs),'features',len(feats),'segments',sum('seg' in f['properties'] for f in feats),'stations',len(STID))
print('stations moved furthest',sorted(moved,reverse=True)[:8])
print('official line used',len(fromofficial),fromofficial)
print('no map',len(nomap),nomap,'\ndrawn from another year',len(nearest),nearest[:60],'\nper year',{y:(sum(y in r['y'] for r in recs),sum((r['y'].get(y) or {}).get('wk') is not None for r in recs),sum((r['y'].get(y) or {}).get('yr') is not None for r in recs)) for y in YEARS},'\nmissing',miss)
ids=[r['id'] for r in recs];print('unique ids',len(ids)==len(set(ids)))
