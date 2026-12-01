import json,glob,os,random,pymupdf,collections,sys
R='/Users/pratik/workspace/kruti-finder'; os.chdir(R); out=sys.argv[1]
used=collections.defaultdict(set)
for f in glob.glob('tests/gatha_truth/*.json'):
    d=json.load(open(f)); a,b=d['pages']; used[os.path.realpath(d['file'])]|=set(range(a-3,b+4))
books=sorted(glob.glob('kruti-samples/**/*.pdf',recursive=True)+glob.glob('kruti-samples-extra/**/*.pdf',recursive=True)+glob.glob('test-results/*.pdf'))
rng=random.Random(20261201); sel=[]
for k,b in enumerate(books):
    n=pymupdf.open(b).page_count; bad=used[os.path.realpath(b)]; W=8; wins=[]; taken=set(bad)
    starts=[s for s in range(1,n-W+2) if not taken&set(range(s,s+W))]
    while starts and len(wins)<3:
        s=rng.choice(starts); wins.append(s); taken|=set(range(s,s+W))
        starts=[s for s in starts if not taken&set(range(s,s+W))]
    sel.append({"id":f"V{k:02d}","file":b,"pages":n,"windows":wins,"judge":[wins[0]+3,wins[0]+4] if wins else []})
json.dump(sel,open(out,'w'),ensure_ascii=False,indent=1)
print(len(sel),'books; windows',collections.Counter(len(s['windows']) for s in sel),'pages',sum(8*len(s['windows']) for s in sel))
for s in sel:
    if len(s['windows'])<3: print('  fewer:',s['id'],s['pages'],s['windows'],s['file'])
