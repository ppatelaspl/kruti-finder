"""Fixed before any app output was seen.  usage: score_blind.py CODE_DIR CACHE OUT.json
S hit: a row starting within 1 page has the label's opening (30 key letters) at the start of First Line.
E hit: a row ending within 1 page has the label's closing (30 key letters) at the end of Last Line.
A window 15 letters longer than the label part is allowed; partial_ratio >= 70 (labels are typed by
eye, the app's text is OCR). '?' labels are never scored, but a row matching one is not 'extra'.
Extra row: starts on a judged page and matches no S label."""
import sys,json,os,re,collections
code,cache,out=sys.argv[1:4]; B=os.path.dirname(os.path.abspath(__file__)); R='/Users/pratik/workspace/kruti-finder/'
sys.path.insert(0,code); os.chdir(R)
from rapidfuzz import fuzz
from kruti.layout import read_layout
from kruti.gatha_lines import classify_book,gatha_config
from kruti.gatha import split_gathas,confidence
import kruti.gatha as G
from kruti.normalize import key_only,light_normalize
from kruti.ocr_setup import configure_ocr
cfg=gatha_config({"layout_cache_dir":cache}); configure_ocr(cfg)
def key(t): return re.sub(r'[\W\d_]+','',key_only(re.sub(r'^\s*\([^)]*\)','',t)))
def okS(l,first): k=key(l)[:30]; return len(k)>5 and fuzz.partial_ratio(k,key(first)[:len(k)+15])>=70
def okE(l,last): k=key(l)[-30:]; return len(k)>5 and fuzz.partial_ratio(k,key(last)[-(len(k)+15):])>=70
def rows(k):
    if hasattr(G,'spans'):
        return [dict(kr=k.no,title=k.title,part=s.part,n=s.total,nos=[s.first_no,s.last_no],first=s.first,last=s.last,p=list(s.pages),conf=confidence(s,cfg["low_ocr_confidence"]),checks=s.checks) for s in G.spans(k)]
    gs=[]
    for g in k.gathas:
        if gs and gs[-1][-1].part==g.part: gs[-1].append(g)
        else: gs.append([g])
    return [dict(kr=k.no,title=k.title,part=x[0].part,n=len(x),nos=[x[0].no,x[-1].no],first=x[0].first+"\n"+x[0].last,last=x[-1].first+"\n"+x[-1].last,p=[x[0].pages[0],x[-1].pages[1]],conf='',checks=[]) for x in gs]
lab=collections.defaultdict(list)
for l in open(B+'/labels.txt',encoding='utf-8'):
    if l.strip() and l[0]!='#':
        i,t,p,x=l.rstrip('\n').split('|',3); lab[i].append((t,int(p) if p else 0,x))
res=[]; T=collections.Counter(); C=collections.Counter()
for s in json.load(open(B+'/selection.json')):
    allrows=[]
    for w in s['windows']:
        ps=read_layout(R+s['file'],cfg,only=set(range(w,w+8)))
        allrows+=[dict(r,win=w) for k in split_gathas(classify_book(ps,cfg)[0],cfg) for r in rows(k)]
    r={'id':s['id'],'file':s['file'],'rows':allrows,'missS':[],'missE':[],'extra':[]}; res.append(r)
    if not s['judge']: continue
    a,b=s['judge']; w0=s['windows'][0]; R0=[x for x in allrows if x['win']==w0]; c=collections.Counter(); L=lab[s['id']]; assert L,s['id']
    for t,p,x in L:
        if t=='S': h=any(abs(q['p'][0]-p)<=1 and okS(x,q['first']) for q in R0); c['S']+=1; c['Sok']+=h; h or r['missS'].append((p,x))
        if t=='E': h=any(abs(q['p'][1]-p)<=1 and okE(x,q['last']) for q in R0); c['E']+=1; c['Eok']+=h; h or r['missE'].append((p,x))
    for q in R0:
        if a<=q['p'][0]<=b:
            c['rows']+=1; good=any(t[0]=='S' and okS(x,q['first']) for t,p,x in L)
            if not good: c['extra']+=1; r['extra'].append(q)
            C[q['conf'],good]+=1
    if L[0][0]=='NONE': c['none_books']+=1; c['none_clean']+=not any(q['p'][1]>=a and q['p'][0]<=b for q in R0)
    r['c']=dict(c); T.update(c)
json.dump(res,open(out,'w'),ensure_ascii=False,indent=0)
for r in res: print(r['id'],r.get('c'),len(r['rows']),os.path.basename(r['file'])[:34])
print('TOTAL',dict(T)); print('by confidence (conf, starts right):',dict(C))
