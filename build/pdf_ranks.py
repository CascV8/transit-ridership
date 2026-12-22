"""How source/2017/bus_annual_boardings_*_from_pdf.csv were made: read the ranked route tables in TransLink's 2017 and 2018
reports (text from `pdftotext -layout`, in pdf/). The boardings column comes out one row below its route, so each page's values
are paired with its ranks in order; the 2018 table is then compared with the 2018 spreadsheet. Kept for reference."""
import re,csv,json,sys
def table(f,start):
    t=open(f,encoding='cp1252',errors='replace').read();t=t[t.index(start):]
    out={};last=0
    for page in t.split('\f'):
        rk=[];v=[]
        for l in page.splitlines():
            m=re.match(r'\s+(\d{1,3})\s+(SeaBus|[A-Z]{0,2}\d{1,3}(?:/[A-Z]?\d+)?)(?:\s|$)(.*)',l)
            n=re.search(r'(?<![\d,])(\d{1,3}(?:,\d{3})+|\d{3})\s*$',l)
            if m and int(m[1])==last+1:rk.append((int(m[1]),m[2]));last+=1;l2=m[3];n=re.search(r'(?<!\S)(\d{1,3}(?:,\d{3})+|\d{3})\s*$',l2)
            elif not re.match(r'\s{15,}[A-Za-z/ ]*\s+[\d,]+\s*$',l) or not rk:n=None
            if n:v.append(int(n[1].replace(',','')))
        if not rk:
            if out:break
            continue
        print(f,'page ranks',rk[0],rk[-1],len(rk),'values',len(v),'monotone',all(a>=b for a,b in zip(v,v[1:])),v[-2:])
        if len(rk)-len(v) in (0,1):out.update({r:x for (_,r),x in zip(rk,v)})
    return out
a17=table('pdf/2017_tspr_summary.txt','Table D -- 2017 Bus') if 'Table D -- 2017 Bus' in open('pdf/2017_tspr_summary.txt',encoding='cp1252',errors='replace').read() else None
a18=table('pdf/2018_tspr.txt','Table E -- 2018 Bus Routes')
c={r['line_no']:float(r['Annual_Boardings']) for r in csv.DictReader(open('source/2022/tspr2022_bus_keyindicators_year.csv',encoding='utf-8-sig')) if r['Year']=='2018' and r['Annual_Boardings']!='NULL'}
nz=lambda s:'/'.join(x.lstrip('0') for x in s.split('/'))
c={nz(k):v for k,v in c.items()};p={nz(k):v for k,v in a18.items()}
both=[k for k in p if k in c];print('2018 pdf',len(p),'csv',len(c),'shared',len(both),'off by >2%',[(k,p[k],round(c[k])) for k in both if abs(p[k]-c[k])>max(1500,.02*c[k])])
P={k:v for k,v in p.items() if k not in c};Q={k:v for k,v in c.items() if k not in p}
print('pdf only',P);print('csv only',{k:round(v) for k,v in Q.items()})
json.dump([a17,a18],open('rank.json','w'));print('2017',len(a17 or {}),{k:(a17 or {}).get(k) for k in('99','2','SeaBus','41','C23')})
