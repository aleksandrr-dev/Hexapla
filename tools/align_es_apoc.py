# -*- coding: utf-8 -*-
"""Verse pairs of the Spanish Apocrypha (rv slots 66-81, Reina 1569) with every other translation that has
these books -> tools/es_apoc_pairs.json, which build_versemap.py puts into versemap.json.

    python -X utf8 tools/align_es_apoc.py --cache DIR            # DRY RUN: compute, compare with the file on disk
    python -X utf8 tools/align_es_apoc.py --cache DIR --apply    # write tools/es_apoc_pairs.json
    python -X utf8 tools/align_es_apoc.py --install              # put that file into versemap.json, nothing else
    python -X utf8 tools/align_es_apoc.py --cache DIR --only lut # one partner, printed only (see below)

Needs numpy. The first run learns the word tables (some minutes a partner) and keeps them and the
unaided links in DIR: use a new DIR after a change of any text.

METHOD  1. Word pairs (IBM model 1, both directions) learnt per partner from the 66 canon books, whose verses
           versemap.json already pairs. The spelling of 1569 is folded to the 1909 one for this only.
        2. Every apocrypha chapter is aligned by CONTENT: the best way through the chapter with 1:1, 1:n, n:1,
           and unpaired verses. A verse Reina printed wholly in [ ] is text from another version, so it may
           well have no partner in a version translated from the Greek.
        3. kjv and vul: the places that are not verse for verse were read against both texts (2026-12-25), and
           then every verse whose words fit another verse much better than its own partner. READ holds the
           corrections.
        4. The other partners take the settled vul or kjv chapter where it has their verse count and fits
           their words, else their own alignment. These were NOT read through: they were scored by content,
           and only the verses that the same second scan threw up were looked at (corrections in READ).

FORMAT  partner -> book -> runs [partner ch, v0, v1, rv ch, v0, v1], as in versemap.json, with the partner in
        the place of the KJV. An rv verse the partner lacks: [ch, a, a-1, rv ch, v0, v1], a = the partner
        verse before it. A partner verse rv lacks: rv v0 > v1. Empty list: the whole book is alike.

The Luther apocrypha (lut) has tables of its own, also for rv: align_lut_apoc.py.
A NEW PARTNER: add it to FILES and run again. check_es_apoc_versemap.py
fails while a translation has apocrypha and no table here.

Not possible in this map: pairs across BOOKS. Susanna 65 is Bel 1:1 in the KJV, Baruch 6 is a book of its own
in the Slavonic Bibles; those verses stand alone.
"""
import argparse,json,pickle,re,sys,unicodedata
from collections import Counter
from pathlib import Path
import numpy as np
ROOT=Path(__file__).resolve().parent.parent
B=ROOT/'app/src/main/assets'; OUT=ROOT/'tools/es_apoc_pairs.json'; CACHE=Path('.')
FILES=dict(kjv='en_kjv',vul='la_vulgata',wyc='enm_wycliffe',csl='cu_elizabeth',syn='ru_synodal',glk='lv_gluck',zoh='hy_zohrab',bak='ka_bakar',kxii='sv_karlxii',kie='tr_kieffer')
VM=json.loads((B/'versemap.json').read_text(encoding='utf-8'))
MV=[(1,1,0),(1,2,3),(2,1,3)]+[(1,k,3+2*(k-2)) for k in range(3,8)]+[(k,1,3+2*(k-2)) for k in range(3,7)]+[(1,0,6),(0,1,6)]
PRIOR=2.0
def load(n): return json.loads((B/'bibles'/(n+'.json')).read_text(encoding='utf-8-sig'))
def clean(t): return re.sub(r'\{[^}]*\}|\[\d+\]','',t)
def deacc(t): return ''.join(c for c in unicodedata.normalize('NFD',t) if not unicodedata.combining(c))
def eskey(t):
    t=unicodedata.normalize('NFD',clean(t).lower())
    t=re.sub('q\u0303','que',t); t=t.replace('n\u0303','ñ'); t=t.replace('c\u0327','z')
    t=re.sub('([aeiou])\u0301?\u0303',r'\1n',t); t=deacc(t.replace('ñ','7')).replace('ſ','s').replace('&','y')
    out=[]
    for w in re.findall(r'[a-z7]+',t):
        w=re.sub(r'ss','s',w); w=re.sub('ph','f',w); w=re.sub('th','t',w);w=re.sub('ch(?=[rl])','c',w)
        w=re.sub(r'[uv](?=[aeiou])','b',w) if not w.startswith('hu') else 'g'+w[1:]
        w=re.sub(r'(?<=q)b','u',w); w=re.sub(r'(?<=g)b(?=[aeiou])','u',w)
        w=re.sub(r'^v','u',w); w=re.sub('y','i',w); w=re.sub('^i(?=[aeou])','j',w); w=re.sub(r'(?<=[aeiou])i(?=[aou])','j',w)
        w=re.sub('[xg](?=[ei])|x','j',w); w=re.sub('c(?=[ei])|z','s',w); w=re.sub('qu(?=a)','cu',w); w=w.replace('h','').replace('nb','mb').replace('np','mp').replace('mp','mp')
        w=re.sub('sc','s',w)
        if len(w)>1: out.append(w[:5])
    return out
def xkey(id):
    def f(t):
        t=deacc(clean(t).lower())
        if id in('vul',): t=t.replace('j','i').replace('v','u').replace('æ','ae').replace('œ','oe')
        if id=='wyc': t=t.replace('y','i').replace('v','u').replace('ȝ','g').replace('þ','th')
        if id=='kxii':
            for a,b in (('ck','k'),('dt','t'),('hw','v'),('fw','v'),('hv','v'),('fv','v'),('w','v'),('ij','i'),('j','i'),('gh','g'),('dh','d'),('th','t'),('x','ks'),('q','k'),('c','k')): t=t.replace(a,b)
            t=re.sub(r'(\w)\1',r'\1',t); return [w[:4] for w in re.findall(r'\w+',t) if len(w)>1]
        return [w[:5] for w in re.findall(r'\w+',t) if len(w)>1]
    return f
def fromk(id,b,c,v):
    rs=VM.get(id,{}).get(str(b))
    if rs is None: return [(c,v)]
    o=[];m=False
    for r in rs:
        if r[0]==c and r[1]<=v<=r[2]:
            m=True
            if r[4]>r[5]: continue
            if r[2]-r[1]==r[5]-r[4]: o.append((r[3],r[4]+v-r[1]))
            else: o+=[(r[3],x) for x in range(r[4],r[5]+1)]
    return o if m else [(c,v)]
def train(id):
    es=load('es_rv'); X=load(FILES[id]); kx=xkey(id)
    P=[]
    for b in range(66):
        if b>=len(X): break
        for ci,ch in enumerate(es[b]['chapters']):
            for vi,t in enumerate(ch):
                tx=' '.join(X[b]['chapters'][c-1][v-1] for c,v in fromk(id,b,ci+1,vi+1) if c-1<len(X[b]['chapters']) and v-1<len(X[b]['chapters'][c-1]))
                e=eskey(t); x=kx(tx)
                if e and x and len(e)<90 and len(x)<90: P.append((e,x))
    def voc(i):
        from collections import Counter
        c=Counter(w for p in P for w in set(p[i])); n=len(P)
        return {w:k for k,w in enumerate(sorted(w for w,z in c.items() if z>=2))},{w:z/n for w,z in c.items()}
    (Ve,De),(Vx,Dx)=voc(0),voc(1)
    I=[];J=[];S=[]
    for s,(e,x) in enumerate(P):
        a=np.array(sorted({Ve[w] for w in e if w in Ve}),dtype=np.int64); d=np.array(sorted({Vx[w] for w in x if w in Vx}),dtype=np.int64)
        I.append(np.repeat(a,len(d)));J.append(np.tile(d,len(a)));S.append(np.full(len(a)*len(d),s))
    I=np.concatenate(I);J=np.concatenate(J);S=np.concatenate(S)
    key=I*len(Vx)+J; uk,inv=np.unique(key,return_inverse=True)
    ui=uk//len(Vx); uj=uk%len(Vx)
    def em(src,tgt,usrc,nsrc,ntgt):   # t(tgt|src)
        t=np.ones(len(uk)); g=S*ntgt+tgt; ug,gi=np.unique(g,return_inverse=True)
        for _ in range(5):
            p=t[inv]; z=np.bincount(gi,p)+0.05*0.01
            w=p/z[gi]; c=np.bincount(inv,w); n=np.bincount(usrc,c,minlength=nsrc); t=c/(n[usrc]+0.5)
        return t
    txe=em(I,J,ui,len(Ve),len(Vx)); tex=em(J,I,uj,len(Vx),len(Ve))
    iv={k:w for w,k in Ve.items()}; ix={k:w for w,k in Vx.items()}
    T={}
    for k in np.nonzero(np.maximum(txe,tex)>0.004)[0]: T[(iv[ui[k]],ix[uj[k]])]=(float(tex[k]),float(txe[k]))
    pickle.dump((T,De,Dx),open(CACHE/f'm1_{id}.pkl','wb')); print(id,len(P),len(T),flush=True)
class Model:
    def __init__(s,id):
        if not (CACHE/f'm1_{id}.pkl').exists(): train(id)
        s.T,s.De,s.Dx=pickle.load(open(CACHE/f'm1_{id}.pkl','rb')); s.kx=xkey(id); s.id=id
    def sc(s,A,Bb):
        """symmetric log likelihood ratio of word lists A (es), Bb (x)"""
        if not A or not Bb: return 0.
        tot=0
        for w in A:
            bg=max(s.De.get(w,1e-4)/12,2e-5); q=0
            for x in Bb:
                r=s.T.get((w,x)); 
                if r: q+=r[0]
                elif len(w)>=4 and w[:4]==x[:4]: q+=.15
            tot+=np.log(.35+.65*q/len(Bb)/bg) if q else np.log(.35)
        for x in Bb:
            bg=max(s.Dx.get(x,1e-4)/12,2e-5); q=0
            for w in A:
                r=s.T.get((w,x))
                if r: q+=r[1]
                elif len(w)>=4 and w[:4]==x[:4]: q+=.15
            tot+=np.log(.35+.65*q/len(A)/bg) if q else np.log(.35)
        return tot/2
def align(M,E,X,prior=PRIOR):
    """E, X: lists of (ref, text). -> [(i0,i1,j0,j1,score,margin)]"""
    # verses Reina set wholly in square brackets come from other versions: a gap is likely
    br=[];o=False
    for _,t in E:
        n=z=0
        for ch in t:
            if ch=='[': o=True
            elif ch==']': o=False
            elif ch.isalpha(): n+=1; z+=o
        br.append(z>.92*max(n,1))
    if M.id not in ('kjv','csl','syn','glk'): br=[False]*len(E)
    a=[eskey(t) for _,t in E]; b=[M.kx(t) for _,t in X]; n,m=len(a),len(b)
    def pre(P,Q,look,D):
        W=[w for p in P for w in p]; off=np.cumsum([0]+[len(p) for p in P])
        q=np.zeros((len(W),len(Q)+1))
        for k,w in enumerate(W):
            bg=max(D.get(w,1e-4)/12,2e-5)
            for j,y in enumerate(Q):
                z=0
                for x in y:
                    r=look(w,x)
                    if r: z+=r
                    elif len(w)>=4 and w[:4]==x[:4]: z+=.15
                q[k,j+1]=z/bg
        return off,np.cumsum(q,1),np.cumsum([0]+[len(y) for y in Q])
    g=lambda k:(lambda w,x:(lambda r:r[k] if r else 0)(M.T.get((w,x) if k==0 else (x,w))))
    oa,qa,lb=pre(a,b,g(0),M.De); ob,qb,la=pre(b,a,g(1),M.Dx)
    C={}
    def sc(i,x,j,y):
        k=(i,x,j,y)
        if k not in C:
            nx,ny=lb[j+y]-lb[j],la[i+x]-la[i]
            if x and y and nx and ny:
                C[k]=(np.log(.35+.65*(qa[oa[i]:oa[i+x],j+y]-qa[oa[i]:oa[i+x],j])/nx).sum()+np.log(.35+.65*(qb[ob[j]:ob[j+y],i+x]-qb[ob[j]:ob[j+y],i])/ny).sum())/2
            else: C[k]=0
            if x==1==y: C[k]=max(C[k],-4)+(prior if E[i][0]==X[j][0] else 0)
            elif x and y: C[k]=max(C[k],-4)
        return C[k]
    def brp(i,x,y):
        if y==0: return -4 if br[i] else 0
        return 3*sum(br[i:i+x]) if x>1 else 0
    band=max(14,abs(n-m)+12)
    D=np.full((n+1,m+1),-1e9); D[0,0]=0; Bk={}
    for i in range(n+1):
        for j in range(m+1):
            if abs(j-i*m/max(n,1))>band: continue
            for x,y,p in MV:
                if i>=x and j>=y and D[i-x,j-y]>-1e8:
                    s=D[i-x,j-y]+sc(i-x,x,j-y,y)-p-brp(i-x,x,y)
                    if s>D[i,j]: D[i,j]=s; Bk[i,j]=(x,y)
    # backward
    R=np.full((n+1,m+1),-1e9); R[n,m]=0
    for i in range(n,-1,-1):
        for j in range(m,-1,-1):
            if abs(j-i*m/max(n,1))>band: continue
            for x,y,p in MV:
                if i+x<=n and j+y<=m and R[i+x,j+y]>-1e8:
                    s=R[i+x,j+y]+sc(i,x,j,y)-p-brp(i,x,y)
                    if s>R[i,j]: R[i,j]=s
    out=[];i,j=n,m; F=D+R; best=D[n,m]
    while i or j:
        x,y=Bk[i,j]
        # margin of the boundary (i,j): best path not passing through it
        oth=[F[i,q] for q in range(m+1) if q!=j]; mg=best-max(oth) if i<n else 99
        out.append((i-x,i,j-y,j,sc(i-x,x,j-y,y),mg)); i-=x;j-=y
    return out[::-1],best
_RAW={}
def unaided(id):
    """{(book, chapter): [(rv verses, partner verses, score, margin)]}"""
    f=CACHE/f'links_{id}.pkl'
    if id not in _RAW and f.exists(): _RAW[id]=pickle.load(open(f,'rb'))
    if id in _RAW: return _RAW[id]
    M=Model(id); es=load('es_rv'); X=load(FILES[id]); out={}
    for b in range(66,min(82,len(X))):
        for ci,c in enumerate(es[b]['chapters']):
            x=X[b]['chapters'][ci] if ci<len(X[b]['chapters']) else []
            E=[(i+1,t) for i,t in enumerate(c) if t.strip()]; Y=[(i+1,t) for i,t in enumerate(x) if t.strip()]
            if not E or not Y: continue
            p,_=align(M,E,Y)
            out[b,ci+1]=[([e for e,_ in E[i0:i1]],[y for y,_ in Y[j0:j1]],s,mg) for i0,i1,j0,j1,s,mg in p]
    _RAW[id]=out; pickle.dump(out,open(f,'wb'))
    return out
def seg(s,c):
    out=[]
    for p in s.split(';'):
        p=p.strip(); 
        if not p: continue
        a,b=p.split('=')
        def rng(x):
            x=x.strip()
            if x=='-': return []
            cc=c
            if ':' in x: cc,x=x.split(':'); cc=int(cc)
            r=[]
            for q in x.split('+'):
                if '-' in q: u,v=q.split('-'); r+=range(int(u),int(v)+1)
                else: r.append(int(q))
            return [(cc,v) for v in r]
        A=[v for _,v in rng(a)]; Bb=rng(b)
        if len(A)==len(Bb) and len(A)>1: out+=[([x],[y]) for x,y in zip(A,Bb)]
        else: out.append((A,Bb))
    return out
# (partner, book, chapter): replaces every link that touches one of the named verses
READ={
 'kjv':{
  (68,9):'', 
  (69,3):'3=3;4+5+6=4',
  (69,11):'15+16+17=18+19;14=17',
  (69,13):'25+26=19+20;27-31=14:6+7',
  (69,14):'5=4;-=5;-=6;-=7;-=8;-=9',
  (69,16):'18-19=15-16;20+21=17',
  (71,1):'2-4=2-4',
  (71,3):'26=24;27=26;28=-;29=25',
  (71,9):'22=16;23=15',
  (71,12):'4=4;5=7;6=5;7=6',
  (71,20):'3=4;4=3',
  (71,22):'7=9+10;8=7;9=8',
  (71,28):'8+9=7;10=8;11=9',
  (71,33):'13+14=13',
  (71,37):'7=10;8=7;9=8;10=9;11+12+13+14=11',
  (71,44):'26=45:1',
  (79,1):'29=29+30;30=31;31=33;32=32;33=34;34=35;35=37;36=36;37-45=38-46;46=49;47=50;48=47;49=48;50-67=51-68',
  (81,1):'-=1;1=2',
 },
 'vul':{
  (68,9):'4=5;5=4',
  (69,11):'8=8+9;9=-;10=10+11;11=12;12=-',
  (69,12):'10-11=10-11', (69,13):'20+21=20+21', (69,15):'2+3=2;4=3+4',
  (70,2):'3+4=3+4;5=5',
  (71,1):'22=22+23', (71,3):'15+16=15+16', (71,4):'18+19=18+19;20+21=20+21', (71,7):'9=11;10=9+10;11=12',
  (71,10):'25=-;26=25', (71,19):'', (71,20):'1=19:28;2=1;3=2+3;4=4',
  (71,22):'21=22+23', (71,26):'28-33=-;34=25', (71,29):'16-17=-;18=16+17+18', (71,38):'7+8=7+8', (71,41):'29=42:1',
  (75,1):'36+37=36+37;65+66=65+66',
 },
 # The partners below were not read through; these are the places a second scan of the words found wrong.
 'csl':{(71,26):'22=22;23=23;24-33=-;34=24;35=25+26;36=27', (71,37):'7=10;8=7;9=8;10=9;11+12=11;13=12;14=13+14'},
 'syn':{(71,26):'22=22;23=23;24-33=-;34=24;35=25+26;36=27', (71,37):'7=10;8=7;9=8;10=9;11+12=11;13=12;14=13+14'},
 'bak':{(71,26):'22=22;23=23;24-33=-;34=24;35=25+26;36=27', (71,37):'7=10;8=7;9=8;10=9;11+12=11;13=12;14=13+14'},
 'kxii':{(71,26):'22=22;23=23;24-33=-;34=24;35=25+26;36=27', (71,37):'6=6+7;7=11;8-10=8-10;11+12=12',
  (71,4):'25=25+26;26=27;27=28;28=29;29=30;30+31=31;32=32', (71,10):'18=19;19=20;20=-;21=21;22+23=22+23', (71,35):'1=1;2+3=2;4=3+4'},
 'wyc':{(71,1):'14=15;15=14'},
 'zoh':{(66,8):'19=18+19;20=20;21=-;22=21'},
 'glk':{(71,26):'27-33=-;34+35=19;36=20'},
 'kie':{
  (68,10):'13=16+17', (68,12):'6=6+7', (68,13):'6=7+8',
  (69,5):'26=6:1;27=6:2;28=6:3+4;29=-', (69,6):'1=5;2=6', (69,13):'25=24+25;26=26;27+28+29+30+31=14:8+9',
  (69,14):'3-5=4-6;6=12;-=7;-=10;-=11', (69,15):'13=17+18+19;14=20+21',
  (71,7):'16+17=17+18', (71,9):'20=18;21=19;22=21;23=20', (71,37):'7=10;8=7;9=8;10=9;11=11;12=12;13=13;14=14+15',
  (71,38):'16=16+17', (71,44):'26=45:1', (71,45):'9=13+14;10=15+16+17;11=18', (71,47):'21=27+28',
  (71,48):'16=18+19', (71,50):'16=17+18', (78,16):'5+6=5;7=6;8=7;9=8',
 }}
DROPX={('vul',71,19):[28],('kjv',69,14):[6,7],
       ('kie',69,6):[1,2,3,4],('kie',69,14):[8,9],('kie',71,45):[1]}
def corrected(id,b,c,L):
    s=READ.get(id,{}).get((b,c),'')
    if s:
        new=seg(s,c); E={v for e,_ in new for v in e}; Y={y for _,ys in new for y in ys if y[0]==c}
        for e,ys in L:
            hit=(set(e)&E) or (set(ys)&Y)
            if hit: assert set(e)<=E and {y for y in ys if y[1] not in DROPX.get((id,b,c),[])}<=Y,(id,b,c,'fix does not cover',e,ys)
        L=[x for x in L if not (set(x[0])&E) and not (set(x[1])&Y)]+new
    L=[(e,[y for y in ys if y[0]!=c or y[1] not in DROPX.get((id,b,c),[])]) for e,ys in L]
    L=[x for x in L if x[0] or x[1]]
    L.sort(key=lambda x:(min(x[0]) if x[0] else 999,min(x[1]) if x[1] else (999,)) if x[0] else (min(q for q in [y[1] for y in x[1]])-.5,))
    return L
def tables(id):
    return {(b,c):corrected(id,b,c,[(e,[(c,y) for y in Y]) for e,Y,_,_ in p]) for (b,c),p in unaided(id).items()}
def score(M,es,xc,L):
    t=0
    for e,ys in L:
        ys=[y for y in ys]
        if e and ys:
            q=M.sc(eskey(' '.join(es[v-1] for v in e)),M.kx(' '.join(xc[c-1][v-1] if c-1<len(xc) and v-1<len(xc[c-1]) else '' for c,v in ys)))
            t+=max(q,-4)-(0 if len(e)==len(ys)==1 else 3)
        else: t-=6*max(len(e),len(ys))
    return t
def trim(M,ec,xc,L):
    """One verse against three or more of the other side, far too long together: the aligner swallowed verses
    that stand alone (Sirach 26). Keep the best run of them that has a fitting length; the rest are alone."""
    n=lambda e:sum(len(ec[v-1]) for v in e); m=lambda ys:sum(len(xc[c-1][v-1]) for c,v in ys)
    q=lambda e,ys:M.sc(eskey(' '.join(ec[v-1] for v in e)),M.kx(' '.join(xc[c-1][v-1] for c,v in ys)))
    R=sorted(n(e)/max(1,m(ys)) for e,ys in L if len(e)==1==len(ys)); mid=R[len(R)//2] if R else 1; out=[]
    for e,ys in L:
        r=n(e)/max(1,m(ys))/mid if e and ys else 1
        if len(e)>=3 and len(ys)==1 and r>2.2:
            c=[e[i:j] for i in range(len(e)) for j in range(i+1,len(e)+1) if j==i+1 or n(e[i:j])/m(ys)/mid<=1.5]
            b=max(c,key=lambda k:q(k,ys)); out+=[(b,ys)]+[([v],[]) for v in e if v not in b]
        elif len(ys)>=3 and len(e)==1 and r<1/2.2:
            c=[ys[i:j] for i in range(len(ys)) for j in range(i+1,len(ys)+1) if j==i+1 or m(ys[i:j])*mid/n(e)<=1.5]
            b=max(c,key=lambda k:q(e,k)); out+=[(e,b)]+[([],[y]) for y in ys if y not in b]
        else: out.append((e,ys))
    return out
def choose(id,quiet=False):
    es=load('es_rv'); X=load(FILES[id]); vx=load('la_vulgata'); kx=load('en_kjv'); M=Model(id)
    VT,KT=tables('vul'),tables('kjv'); raw=unaided(id); out={}; how={}
    for (b,c),p in raw.items():
        xc=X[b]['chapters']; n=len(xc[c-1]); own=[(e,[(c,y) for y in Y]) for e,Y,_,_ in p]
        if b!=66: own=trim(M,es[b]['chapters'][c-1],xc,own)        # 1 Esdras 5: lists of names, long against short
        cand={'own':own}
        if (b,c) in VT and n==len(vx[b]['chapters'][c-1]): cand['vul']=VT[b,c]
        if (b,c) in KT and n==len(kx[b]['chapters'][c-1]): cand['kjv']=KT[b,c]
        S={k:score(M,es[b]['chapters'][c-1],xc,L) for k,L in cand.items()}
        tb=[k for k in S if k!='own']
        pick='own'
        if tb:
            k=max(tb,key=S.get)
            if S[k]>=S['own']-15: pick=k
        out[b,c]=corrected(id,b,c,cand[pick]); how[b,c]=(pick,{k:round(float(v)) for k,v in S.items()})
    return out,how
def flat(M,id,b,c,X,ychs):
    E=[(i+1,t) for i,t in enumerate(es[b]['chapters'][c-1]) if t.strip()]
    Y=[((cc,i+1),t) for cc in ychs for i,t in enumerate(X[b]['chapters'][cc-1]) if t.strip()]
    p,_=align(M,E,Y,prior=0); out=[]
    for i0,i1,j0,j1,s,m in p: out.append(([e for e,_ in E[i0:i1]],[y for y,_ in Y[j0:j1]]))
    return out
def links(id):
    X=load(FILES[id]); M=Model(id)
    if id in('kjv','vul'): T=tables(id); how={k:('read',{}) for k in T}
    else:
        T,how=choose(id)
        for (b,c),L in list(T.items()):   # plain identity wins when nothing clearly beats it
            n=len(es[b]['chapters'][c-1]); xc=X[b]['chapters']
            if n==len(xc[c-1]):
                I=[([v],[(c,v)]) for v in range(1,n+1)]; ec=es[b]['chapters'][c-1]
                a,o=score(M,ec,xc,I),score(M,ec,xc,L)
                if a>=o-6 and (b,c) not in READ.get(id,{}) and (id,b,c) not in DROPX: T[b,c]=I; how[b,c]=('identity',{})
        if id=='glk':
            for k in range(1,8): T[78,k+9]=flat(M,id,78,k+9,X,[k]); how[78,k+9]=('own',{})
            T[79,1]=flat(M,id,79,1,X,[1,2]); T[81,1]=flat(M,id,81,1,X,[1,2]); how[79,1]=how[81,1]=('own',{})
    if len(X)>74 and X[74]['chapters']:
        n=len(X[74]['chapters'][0]); T[74,1]=[([1],[(1,v) for v in range(1,n+1)])]; how[74,1]=('one verse',{})
    return T,how,X
def runs(T,X):
    """-> {book: runs [xc,x0,x1, ec,e0,e1]} for every chapter that is not plain identity"""
    # an empty list = the whole book is verse for verse alike, NOT «no table»
    out={str(b): [] for b,_ in T}; T=dict(T)
    for b in {b for b,_ in T}:                      # a chapter the partner has not got at all: every verse alone
        for c,ec in enumerate(es[b]['chapters'],1):
            if (b,c) not in T and any(t.strip() for t in ec): T[b,c]=[([v],[]) for v in range(1,len(ec)+1)]
    claimed={(b,cc) for (b,c),L in T.items() for _,ys in L for cc,_ in ys if cc!=c}
    for (b,c),L in sorted(T.items()):
        ec=es[b]['chapters'][c-1]
        ident=all(len(e)==1==len(y) and y[0]==(c,e[0]) for e,y in L if e or y)
        if ident and (b,c) not in claimed and len(ec)==(len(X[b]['chapters'][c-1]) if c<=len(X[b]['chapters']) else 0): continue
        R=[]; last=next((ys[0] for _,ys in L if ys),None)
        if not last: last=max(((cc,len(x)) for cc,x in enumerate(X[b]['chapters'],1) if cc<=c and x),default=None) or next((cc,1) for cc,x in enumerate(X[b]['chapters'],1) if x)
        for v in range(1,len(ec)+1):
            if not ec[v-1].strip() and not any(v in e for e,_ in L): L=L+[([v],[])]
        L=sorted(L,key=lambda x:(x[0][0] if x[0] else x[1][0][1]-.5))
        for e,ys in L:
            if e and ys:
                assert e==list(range(e[0],e[-1]+1)),(b,c,e)
                bych={}
                for cc,v in ys: bych.setdefault(cc,[]).append(v)
                for cc,vs in bych.items():
                    vs.sort(); assert vs==list(range(vs[0],vs[-1]+1)),(b,c,vs)
                    r=[cc,vs[0],vs[-1],c,e[0],e[-1]]
                    p=R[-1] if R else None
                    if len(vs)==len(e)==1 and p and p[0]==cc and p[2]-p[1]==p[5]-p[4] and p[2]>=p[1] and p[5]>=p[4] and p[2]+1==vs[0] and p[5]+1==e[0]: p[2]=vs[0];p[5]=e[0]
                    else: R.append(r)
                last=ys[-1]
            elif e:
                for v in e:
                    p=R[-1] if R else None
                    if p and p[2]==p[1]-1 and p[5]+1==v: p[5]=v
                    else: R.append([last[0],last[1],last[1]-1,c,v,v])
            else:
                for cc,v in ys: R.append([cc,v,v,c,1,0])
        out.setdefault(str(b),[]).extend(R)
    return out
def install():
    """Put the pair tables into versemap.json, as build_versemap.py does; every other id stays as it is."""
    vm=json.loads((B/'versemap.json').read_text(encoding='utf-8')); pairs=json.loads(OUT.read_text(encoding='utf-8'))
    new={k:v for k,v in vm.items() if k!='rv' and not k.startswith('pair:rv:')}
    new['rv']={b:r for b,r in pairs['kjv'].items() if r}
    new.update(('pair:rv:'+p,t) for p,t in pairs.items())
    with open(B/'versemap.json','w',encoding='utf-8') as f: json.dump(new,f,separators=(',',':'))
    print('versemap.json: rv and',len(pairs),'pair tables in place,',len(new)-len(pairs)-1,'other ids untouched')
def main():
    global CACHE,es
    ap=argparse.ArgumentParser(); ap.add_argument('--cache'); ap.add_argument('--apply',action='store_true'); ap.add_argument('--install',action='store_true'); ap.add_argument('--only')
    a=ap.parse_args()
    if a.install: return install()
    if not a.cache: ap.error('--cache DIR')
    CACHE=Path(a.cache); CACHE.mkdir(parents=True,exist_ok=True); es=load('es_rv'); res={}
    for id in ([a.only] if a.only else FILES):
        T,how,X=links(id); res[id]=runs(T,X)
        print(id,'runs',sum(map(len,res[id].values())),dict(Counter(v[0] for v in how.values())),'rv verses alone',sum(len(e) for L in T.values() for e,y in L if not y),'partner verses alone',sum(len(y) for L in T.values() for e,y in L if not e),flush=True)
    text='{\n'+',\n'.join(json.dumps(k)+': '+json.dumps(v,separators=(',',':')) for k,v in res.items())+'\n}\n'
    if a.only: print(text); return
    old=OUT.read_text(encoding='utf-8') if OUT.exists() else ''
    print('same as the file on disk' if old==text else 'DIFFERS from the file on disk')
    if a.apply: OUT.write_text(text,encoding='utf-8',newline='\n'); print('wrote',OUT)
if __name__=='__main__': main()
