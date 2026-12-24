"""Read TransLink's 2012 to 2016 performance review PDFs into source/older/*.csv. Needs PyMuPDF.
usage: python -I build/read_old_reports.py <folder with the PDFs> [folder holding PyMuPDF]
The PDFs are TransLink's own, kept by the Internet Archive; SRC gives each one's address. When reports overlap, the newest wins."""
import sys,re,os,csv,collections as C,urllib.request
from concurrent.futures import ProcessPoolExecutor
D=sys.argv[1]
if len(sys.argv)>2:sys.path.insert(0,sys.argv[2])
import fitz
W='https://web.archive.org/web/';P='id_/https://www.translink.ca/-/media/Documents/plans_and_projects/managing_the_transit_network/';M='id_/http://www.translink.ca/~/media/Documents/plans_and_projects/managing_the_transit_network/'
t15=P+'2015%20TSPR/2015%20TSPR%20Appendix%20';t16=P+'2016-TSPR/2016-TSPR-Appendix-'
SRC={'a2012-1':W+'20160304000542'+M+'2012%20BSPR/2012_BSPR_Appendix_C_Routes_1_99.ashx','a2012-3':W+'20160207003352'+M+'2012%20BSPR/2012_BSPR_Appendix_C_Routes_300_799.ashx',
 'a2013-1':W+'20140908045111'+M+'2013%20bspr/2013_bspr_appendix_c_routes_1_99.ashx',
 'a2015-2':W+'20170727073315'+t15+'C2%20Routes%20100%20299.pdf','a2015-3':W+'20170727073323'+t15+'C3%20Routes%20300%20799.pdf','a2015-4':W+'20170727073331'+t15+'C4%20Routes%20C1%20C99.pdf','a2015-5':W+'20170727073340'+t15+'C5%20Routes%20N1%20N99.pdf',
 'a2015-6':W+'20170727073618'+t15+'D%20SeaBus.pdf','a2015-7':W+'20161019222418'+t15+'E%20Rail%20Line%20Summaries.pdf','a2015-8':W+'20170727073633'+t15+'F1%20Rail%20Station%20Summaries%20Canada%20Line.pdf',
 'a2015-9':W+'20170727073635'+t15+'F2%20Rail%20Station%20Summaries%20Expo%20Line.pdf','a2015-10':W+'20170727073637'+t15+'F3%20Rail%20Station%20Summaries%20Millennium%20Line.pdf',
 'a2016-1':W+'20170815103245'+t16+'C1-Routes-001-099.pdf','a2016-2':W+'20190415155500'+t16+'C2-Routes-100-299.pdf?la=en&hash=5E1B36C9A26AA0808098C0F16DC3847D0F4785DF',
 'a2016-3':W+'20190415170143'+t16+'C3-Routes-300-799.pdf?la=en&hash=D473BA4D9E05ADF327B2C97A62BEA80933D41AD4','a2016-4':W+'20190415150734'+t16+'C4-Routes-C1-C99.pdf?la=en&hash=F4C03FDF946CFEB516D7D8DC36F043C95DF1D8DA',
 'a2016-5':W+'20190415154021'+t16+'C5-Routes-N1-N99.pdf?la=en&hash=94DA1A6ED2AF598ECFF47D1D831A98B053FC8841','a2016-6':W+'20190415163050'+t16+'D-SeaBus.pdf?la=en&hash=FF017A699633774F4E484613E8DDF1A6F7C671D0','a2016-7':W+'20170727020732'+t16+'E-Rail-Line-Summaries.pdf'}
A=r'(?:Avg\.|Average) '
KEY=[('yr',r'Annual (APC |Station )?(Boardings|Entries):'),('wk',A+r'Daily (APC |Station )?(Boardings|Entries) \(Mon'),('sat',A+r'Daily (APC |Station )?(Boardings|Entries) \(Sat'),('sun',A+r'Daily (APC |Station )?(Boardings|Entries) \(Sun'),
     ('bph',A+r'(APC )?Boardings (/|per) Rev(\.|enue) Hour'),('load',r'Peak Load Factor'),('kmh',r'Average Speed')]
def tables(doc):
    """Every Cost & Performance / Performance table: (page, title, {measure: {year: text}})"""
    for pg in doc:
        ws=[w[:5] for w in pg.get_text('words')];lines=[]
        for w in sorted(ws,key=lambda w:(w[1]+w[3])/2):
            c=(w[1]+w[3])/2
            if lines and c-lines[-1][0]<3:lines[-1][1].append(w)
            else:lines.append([c,[w]])
        lab=[]
        for c,l in lines:
            s=' '.join(w[4] for w in sorted(l))
            for k,p in KEY:
                m=re.search(p,s)
                if m and k not in [q for q,_ in lab]:
                    first=m[0].split()[0];lab.append((k,min((abs((w[1]+w[3])/2-c),(w[1]+w[3])/2) for w in l if w[4]==first)[1]))
        lab=dict(lab)
        if 'wk' not in lab:continue
        ys=[w for w in ws if re.fullmatch(r'20(09|1[0-6])',w[4]) and w[1]<lab['wk']];hd=None
        for w in ys:
            row=[v for v in ys if abs(v[1]-w[1])<3]
            if len(row)>=3 and (hd is None or row[0][1]>hd[0][1]):hd=row
        if not hd:continue
        span=max((s for b in pg.get_text('dict')['blocks'] for l in b.get('lines',[]) for s in l['spans'] if s['text'].strip()),key=lambda s:s['size'])['text'].strip()
        o={}
        for k,c in lab.items():
            for h in hd:
                x=(h[0]+h[2])/2;v=[w for w in ws if re.fullmatch(r'\$?[\d,.]+%?',w[4]) and abs((w[1]+w[3])/2-c)<4 and abs((w[0]+w[2])/2-x)<24 and w is not h]
                if v:o.setdefault(k,{})[h[4]]=min(v,key=lambda w:abs((w[1]+w[3])/2-c))[4]
        yield pg.number+1,span,' '.join(w[4] for w in ws),o
def run(n):
    d=fitz.open(f'{D}/{n}.pdf');out=[]
    head={p.number+1:m[1].lstrip('0') for p in d for m in [re.search(r'\bRoute ([CN]?\d{1,3})\s',p.get_text()[:400]+' ')] if m and 'Boardings' in p.get_text() and 'Characteristics' in p.get_text()}
    for pg,title,txt,o in tables(d):
        m=re.search(r'\bRoute ([CN]?\d{1,3})\b',txt) if n[-1] in'12345' and n!='a2015-10' and int(n.split('-')[1])<6 else None
        out.append((pg,m[1].lstrip('0') if m else title,o))
    return n,out,sorted(set(head.values())-{t for _,t,_ in out})
def val(k,s):
    v=float(re.sub(r'[$,%]','',s));return round(v*100,1) if k=='load' and '%' not in s and v<=3 else v
if __name__=='__main__':
    for n,u in SRC.items():
        if not os.path.exists(f'{D}/{n}.pdf'):urllib.request.urlretrieve(u,f'{D}/{n}.pdf')
    R={}
    with ProcessPoolExecutor(4) as p:
        for n,o,lost in p.map(run,SRC):R[n]=o;print(n,len(o),'tables',('NOT READ '+str(lost)) if lost else '')
    K=[k for k,_ in KEY]
    def write(f,names,skip=lambda k,y:False):
        V=C.defaultdict(dict);rep={}
        for n in names:   # oldest first, so newer reports overwrite
            for _,t,o in R[n]:
                for k,e in o.items():
                    for y,s in e.items():
                        if not skip(t,y):V[t,y][k]=val(k,s);rep[t,y]=n[1:5]
        with open('source/older/'+f,'w',newline='\n',encoding='utf8') as h:
            w=csv.writer(h,lineterminator='\n');w.writerow(['Name','Year']+K+['Report'])
            for (t,y),e in sorted(V.items()):w.writerow([t,y]+[('%g'%e[k] if e[k]<1e5 else str(int(e[k]))) if k in e else '' for k in K]+[rep[t,y]])
        print(f,len(V),'rows',dict(sorted(C.Counter(y for _,y in V).items())))
    write('bus_routes.csv',['a2012-1','a2012-3','a2013-1','a2015-2','a2015-3','a2015-4','a2015-5','a2016-1','a2016-2','a2016-3','a2016-4','a2016-5'])
    write('seabus.csv',['a2015-6','a2016-6']);write('rail_lines.csv',['a2015-7','a2016-7'])
    write('stations_canada_line.csv',['a2015-8']);write('stations_expo.csv',['a2015-9']);write('stations_millennium.csv',['a2015-10'])
