"""Seamline: local, experimental paper-fragment matching. No network calls."""
import argparse, csv, html, io, json, math, os, shutil, subprocess, sys
from pathlib import Path
import numpy as np
from scipy import ndimage as ndi
from scipy.spatial import cKDTree, ConvexHull
from PIL import Image, ImageOps, ImageDraw

def sample_boundary(mask, step=2.2):
    # Directed grid edges leave interior on the same side of each trace.
    p=np.pad(mask,1)
    pairs={}
    for dy,dx,start,end in [(-1,0,(0,0),(1,0)),(0,1,(1,0),(1,1)),(1,0,(1,1),(0,1)),(0,-1,(0,1),(0,0))]:
        y,x=np.where(mask & ~p[1+dy:1+dy+mask.shape[0],1+dx:1+dx+mask.shape[1]])
        for a,b in zip(x.tolist(),y.tolist()):
            pairs[(a+start[0],b+start[1])]=(a+end[0],b+end[1])
    loops=[]
    while pairs:
        node=next(iter(pairs)); loop=[]
        while node in pairs:
            loop.append(node); node=pairs.pop(node)
        if len(loop)>2:loops.append(loop)
    if not loops:return np.empty(0)
    curve=np.array(max(loops,key=len)+[max(loops,key=len)[0]],float)-.5
    ds=np.r_[0,np.cumsum(np.linalg.norm(np.diff(curve,axis=0),axis=1))]
    n=max(12,round(ds[-1]/step))
    t=np.linspace(0,ds[-1],n,endpoint=False)
    return ndi.gaussian_filter1d(np.column_stack([np.interp(t,ds,curve[:,k]) for k in (0,1)]),.72,axis=0,mode='wrap')

def segment(im, thresh=None):
    a=np.asarray(im,dtype=np.float32);gray=a[:,:,0]*.299+a[:,:,1]*.587+a[:,:,2]*.114
    sat=(a.max(2)-a.min(2))/np.maximum(a.max(2),1)
    if thresh is None:
        fg=(gray>181)&(sat<.255)
    else:fg=gray>thresh
    fg=ndi.binary_closing(fg,iterations=2)
    fg=ndi.binary_fill_holes(fg)
    lab,n=ndi.label(fg); counts=np.bincount(lab.ravel())
    out=[]
    dist,near_idx=ndi.distance_transform_edt(lab==0,return_indices=True)
    nearest=lab[tuple(near_idx)]
    dark=(gray<115)&(sat<.225)&(dist<=6.5)
    for j,b in enumerate(ndi.find_objects(lab),1):
        if b is None or counts[j]<max(300,fg.size*.00055) or counts[j]>fg.size*.6:continue
        y0,x0=b
        y=slice(max(0,y0.start-7),min(lab.shape[0],y0.stop+7));x=slice(max(0,x0.start-7),min(lab.shape[1],x0.stop+7))
        b=(y,x); m=lab[b]==j; cont=sample_boundary(m)
        if len(cont)<28:continue
        z=np.stack(np.where(ndi.binary_erosion(m,iterations=2))[::-1],axis=1)
        if len(z)<20:continue
        z=z[::max(1,len(z)//450)]
        rgb=im.crop((x.start,y.start,x.stop,y.stop)).convert('RGBA')
        rgb.putalpha(Image.fromarray((m | (dark[b] & (nearest[b]==j))).astype(np.uint8)*255))
        out.append(dict(id=len(out)+1,area=counts[j],mask=m,cont=cont,tree=cKDTree(cont),interior=z,sprite=rgb,xy=(x.start,y.start)))
    return out

def fit(b,a):
    # b -> a using rotation+translation only.
    v=b-b.mean(0); u=a-a.mean(0)
    M=v.T@u
    phi=np.arctan2(M[0,1]-M[1,0],M[0,0]+M[1,1])
    co,si=math.cos(phi),math.sin(phi)
    R=np.array([[co,-si],[si,co]])
    return R, a.mean(0)-R@b.mean(0)

def xform(r,t):
    T=np.eye(3);T[:2,:2]=r;T[:2,2]=t;return T

def apply(T, pts):return pts@T[:2,:2].T+T[:2,2]
def inv(T):
    R=T[:2,:2].T;return xform(R,-R@T[:2,2])

def occupancy(p, xy):
    x,y=np.rint(xy).astype(int).T
    m=p['mask']; valid=(x>=0)&(y>=0)&(x<m.shape[1])&(y<m.shape[0])
    return np.count_nonzero(m[y[valid],x[valid]])/max(1,len(x))

def arc_db(parts,L):
    ds=[]; arc=[]; owners=[]
    for i,p in enumerate(parts):
        P=p['cont']; n=len(P)
        if n<L+14:continue
        ids=np.arange(0,n,2)[:,None]+np.rint(np.linspace(0,L,13)).astype(int)
        aa=P[ids%n]
        z=aa[:,:,0]+1j*aa[:,:,1]; c=z[:,-1]-z[:,0]; mag=np.abs(c)
        local=(z-z[:,:1])*np.conj(c[:,None])/np.maximum(mag[:,None],1e-5)
        strength=np.sqrt(np.mean(local.imag**2,axis=1))
        keep=(strength>1.0)&(mag>L*1.35)
        for k in np.flatnonzero(keep):
            zz=local[k];ds.append(np.r_[zz.real[1:],zz.imag[1:]])
            arc.append(aa[k]);owners.append(i)
    return np.array(ds),np.array(arc),np.array(owners)

def match(parts):
    # Nearest arc proposals, then reject fits with paper-on-paper overlap.
    candidates={}
    for L in (23,35,50,68):
        d,ar,own=arc_db(parts,L)
        if len(d)<2:continue
        # Reversed arc in its new chord coordinates: z'(s)=end-z(1-s).
        z=d[:,:12]+1j*d[:,12:]
        z=np.c_[np.zeros(len(z)),z]
        z=z[:,-1:]-z[:,::-1]
        q=np.c_[z[:,1:].real,z[:,1:].imag]
        D,I=cKDTree(d).query(q,k=min(34,len(d)))
        for k in range(len(d)):
            i=own[k]
            per=set()
            for dist, l in zip(np.atleast_1d(D[k]),np.atleast_1d(I[k])):
                j=own[l]
                if j==i or j in per or dist>17:continue
                per.add(j)
                if i<j: a,b=ar[k],ar[l][::-1]
                else: a,b=ar[l],ar[k][::-1]
                R,t=fit(b,a)
                error=np.sqrt(np.mean(np.sum((b@R.T+t-a)**2,axis=1)))
                if error>3.7:continue
                key=(min(i,j),max(i,j))
                tick=(round(np.arctan2(R[1,0],R[0,0])/.075),*np.rint(t/7).astype(int))
                score=error-.011*L
                rec=candidates.setdefault(key,{})
                if tick not in rec or rec[tick][0]>score:rec[tick]=(score,xform(R,t),L)
                if len(per)>=4:break
    edges=[]
    for (i,j), candidates_j in candidates.items():
        a,b=parts[i],parts[j]
        for _,T,L in sorted(candidates_j.values(),key=lambda x:x[0])[:16]:
            bb=apply(T,b['cont'])
            bd,ai=a['tree'].query(bb)
            good=bd<3.6
            if good.sum()<max(13,int(L*.52)):continue
            R,t=fit(b['cont'][good],a['cont'][ai[good]])
            T2=xform(R,t)
            bd2,_=a['tree'].query(apply(T2,b['cont']))
            if np.minimum(bd2,5).sum()<np.minimum(bd,5).sum(): T,bd=T2,bd2
            over=max(occupancy(a,apply(T,b['interior'])),occupancy(b,apply(inv(T),a['interior'])))
            if over>.065:continue
            # A matching arc must be long and most samples must be close.
            near=bd<3.15
            span=float(np.sum(np.maximum(0,1-bd[near]/4.2)))
            if span<12:continue
            score=span/(1+over*10)
            edges.append((score,i,j,T,over,round(float(np.mean(bd[near])),2)))
    if len(parts)<9:return sorted(edges,key=lambda v:-v[0])
    pairs={}
    for s,i,j,T,o,e in sorted(edges,key=lambda v:-v[0]):
        pair=pairs.setdefault((i,j),[])
        if len(pair)<3:pair.append((s,T))
    direct={(i,j):vs for (i,j),vs in pairs.items()}
    direct.update({(j,i):[(s,inv(T)) for s,T in vs] for (i,j),vs in pairs.items()})
    ranked=[]
    for s,i,j,T,o,e in edges:
        votes=[]
        ref=np.array([[0,0],[90,0],[0,90]])
        coords=apply(T,ref)
        for k in range(len(parts)):
            if (i,k) not in direct or (k,j) not in direct:continue
            val=0.
            for sk,U in direct[i,k]:
                for sj,V in direct[k,j]:
                    er=np.mean(np.linalg.norm(apply(U@V,ref)-coords,axis=1))
                    if er<8:val=max(val,min(sk,sj)*(.7+.3*(1-er/8)))
            if val>0:votes.append(val)
        support=sum(sorted(votes,reverse=True)[:3])
        ranked.append((s+support*.68,i,j,T,o,e))
    return sorted(ranked,key=lambda v:-v[0])

def assemble(parts, edges, minimum=19.0):
    groups={i:{i:np.eye(3)} for i in range(len(parts))}
    owners={i:i for i in groups}; used=[]
    for s,i,j,T,o,e in edges:
        if s<minimum:break
        a,b=owners[i],owners[j]
        if a==b:continue
        A,B=groups[a],groups[b]
        M=A[i]@T@inv(B[j])
        transformed={k:M@v for k,v in B.items()}
        bad=False
        for k,R in transformed.items():
            for n,S in A.items():
                Q=inv(S)@R
                if max(occupancy(parts[n],apply(Q,parts[k]['interior'])),occupancy(parts[k],apply(inv(Q),parts[n]['interior'])))>.054:
                    bad=True;break
            if bad:break
        if bad:continue
        A.update(transformed)
        for k in B:owners[k]=a
        del groups[b]
        used.append((i,j,s,e))
    return sorted(groups.values(),key=lambda g:(len(g),sum(parts[k]['area'] for k in g)),reverse=True),used

def bounds(p,T):
    w,h=p['sprite'].size
    return apply(T,np.array([[0,0],[w,0],[w,h],[0,h]]))

def render(parts,group,selected=None):
    pts=np.concatenate([bounds(parts[k],v) for k,v in group.items()])
    lo=np.floor(pts.min(0))-13;hi=np.ceil(pts.max(0))+13
    wh=tuple((hi-lo).astype(int))
    if wh[0]*wh[1]>40_000_000:raise ValueError('Geometry out of bounds; raise the edge threshold.')
    im=Image.new('RGBA',wh,(255,255,255,0))
    for k,T in group.items():
        if selected is not None and k not in selected:continue
        p=parts[k]
        mins=np.floor(bounds(p,T).min(0)).astype(int)-2
        maxs=np.ceil(bounds(p,T).max(0)).astype(int)+2
        sz=tuple((maxs-mins).astype(int))
        A=T.copy();A[:2,2]-=mins
        X=inv(A)
        moved=p['sprite'].transform(sz,Image.Transform.AFFINE,tuple(X[:2].ravel()),Image.Resampling.BICUBIC)
        im.alpha_composite(moved,tuple((mins-lo).astype(int)))
    return im

def deskew_angle(im):
    m=np.asarray(im.getchannel('A'))>190
    y,x=np.where(m & ~ndi.binary_erosion(m))
    if len(x)<10:return 0
    q=np.c_[x,y]
    hull=q[ConvexHull(q).vertices]
    dif=np.diff(np.r_[hull,hull[:1]],axis=0)
    angles=np.unique(np.round(np.arctan2(dif[:,1],dif[:,0])%(np.pi/2),5))
    best=(np.inf,0)
    for a in angles:
        c,s=np.cos(a),np.sin(a)
        r=hull@np.array([[c,-s],[s,c]])
        w,h=np.ptp(r,axis=0)
        if w*h<best[0]: best=(w*h,a+(np.pi/2 if h>w else 0))
    return float(np.degrees(best[1]))

def find_tesseract():
    """Find an explicit executable, then PATH, then the common Windows folder."""
    custom=os.environ.get('SEAMLINE_TESSERACT')
    if custom:
        p=Path(custom)
        return str(p.resolve()) if p.is_file() else None
    exe=shutil.which('tesseract')
    if not exe and os.name=='nt':
        p=Path(os.environ.get('ProgramFiles',r'C:\Program Files'))/'Tesseract-OCR'/'tesseract.exe'
        if p.exists():exe=str(p)
    return exe

def check_ocr(language='eng'):
    exe=find_tesseract()
    if not exe:
        return None,'OCR unavailable: install Tesseract OCR and the English language data. See README.md.'
    try:
        r=subprocess.run([exe,'--list-langs'],capture_output=True,timeout=5)
        available=set(r.stdout.decode('utf-8','replace').splitlines()[1:])
        missing=set(language.split('+'))-available
    except (OSError,subprocess.TimeoutExpired):
        return None,'OCR unavailable: Tesseract could not start.'
    if r.returncode:
        return None,'OCR unavailable: Tesseract could not find its language data.'
    if missing:
        return None,'OCR unavailable: missing language data for '+', '.join(sorted(missing))+'.'
    return exe,'OCR ready: '+language

def ocr(im, language):
    exe,message=check_ocr(language)
    if not exe:return '',None,message
    base=deskew_angle(im)
    best=('',None,0)
    for rot in (base,base+180,base+90,base+270):
        a=im.rotate(rot,expand=True,resample=Image.Resampling.BICUBIC)
        a=a.crop(a.getchannel('A').getbbox() or (0,0,*a.size))
        a=Image.alpha_composite(Image.new('RGBA',a.size,'white'),a).convert('L')
        a.thumbnail((1400,1400))
        v=np.asarray(a)
        # Work only on ink already present. Suppress pale cut/shadow artifacts.
        ink=ndi.binary_closing(v<84,iterations=1)
        if ink.mean()<.001:ink=ndi.binary_closing(v<122,iterations=1)
        prepared=ImageOps.expand(Image.fromarray((~ink).astype(np.uint8)*255),border=27,fill=255)
        data=io.BytesIO();prepared.save(data,format='PNG')
        try:r=subprocess.run([exe,'stdin','stdout','-l',language,'--psm','11','tsv'],input=data.getvalue(),capture_output=True,timeout=12)
        except (OSError,subprocess.TimeoutExpired):continue
        if r.returncode:return '',None,'Tesseract could not load that language. Run the OCR check and install the relevant language data.'
        rows=csv.DictReader(io.StringIO(r.stdout.decode('utf-8','replace')),delimiter='\t')
        lines={}; num=0
        for row in rows:
            w=(row.get('text') or '').strip()
            if not w:continue
            try:c=float(row['conf'])
            except (ValueError,TypeError):continue
            if not any(x.isalnum() for x in w):continue
            if c<40:w='[unreadable]'
            else:num+=(c/100)**2*min(10,len(w))
            key=tuple(row[k] for k in ('block_num','par_num','line_num'))
            lines.setdefault(key,[]).append(w)
        if num>best[2]:best=('\n'.join(' '.join(ss) for ss in lines.values() if any(x!='[unreadable]' for x in ss)),rot,num)
    return (best[0],best[1],'Automatic OCR. Check the original image, especially handwriting.') if best[0] and best[2]>=3 else ('',None,'No reliably readable text was found.')

def editor(out,parts,groups,im_size,rotation):
    data=[]
    for i,p in enumerate(parts):
        file=f'fragment_{i+1:02d}.png'
        p['sprite'].save(out/file)
        w,h=p['sprite'].size;x,y=p['xy']
        fac=min(1100/im_size[0],650/im_size[1])
        data.append(dict(file=file,source=[(x+w/2)*fac+30,(y+h/2)*fac+25,0,fac]))
    big=groups[0]
    a=-np.radians(rotation)
    turn=xform(np.array([[np.cos(a),-np.sin(a)],[np.sin(a),np.cos(a)]]),np.zeros(2))
    t={k:turn@v for k,v in big.items()}
    xy=np.concatenate([bounds(parts[k],v) for k,v in t.items()])
    lo,hi=xy.min(0),xy.max(0)
    fac=min(825/max(1,hi[0]-lo[0]),620/max(1,hi[1]-lo[1]))
    for k,v in t.items():
        w,h=parts[k]['sprite'].size
        x,y=(apply(v,np.array([[w/2,h/2]]))[0]-lo)*fac+[30,30]
        data[k]['auto']=[float(x),float(y),float(np.arctan2(v[1,0],v[0,0])),float(fac)]
    extras=[k for k in range(len(parts)) if k not in t]
    for j,k in enumerate(extras):
        w,h=parts[k]['sprite'].size
        data[k]['auto']=[890+((j%3)*93),44+(j//3)*43,0,min(74/w,38/h)]
    # Inline sprites so the offline file picker can export a canvas on browsers
    # that treat nearby file:// images as cross-origin.
    import base64
    for p in data:
        raw=(out/p['file']).read_bytes()
        p['file']='data:image/png;base64,'+base64.b64encode(raw).decode('ascii')
    template=Path(__file__).with_name('editor_template.html').read_text(encoding='utf-8')
    (out/'edit.html').write_text(template.replace('__PIECES__',json.dumps(data)),encoding='utf-8')

def report(out,stats,steps,groups):
    data=json.dumps(steps,ensure_ascii=False).replace('</','<\\/')
    tx=html.escape(stats['text'] or 'No transcript available.')
    imgs=''.join(f'<a href="group_{i:02d}.png">Group {i} · {len(g)} fragments</a>' for i,g in enumerate(groups,1))
    (out/'report.html').write_text(f'''<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>Seamline • report</title>
<style>body{{margin:0 auto;max-width:1180px;padding:24px;background:#1a1715;color:#eee6db;font:16px system-ui}} h1{{font:52px Georgia;margin:10px 0}} .row{{display:grid;grid-template-columns:repeat(auto-fit,minmax(280px,1fr));gap:26px}} figure{{margin:0}} img{{width:100%;height:380px;object-fit:contain;background:#38302a}} button,a{{color:#f6bf94}} button{{background:#28211d;padding:8px 18px;border:1px solid #6b5344;border-radius:4px}} a{{display:inline-block;margin:8px 12px 8px 0}} input{{width:66%;accent-color:#eaa87d}} pre{{white-space:pre-wrap;background:#25211e;padding:15px}}</style>
<h1>Seamline</h1><p>{stats['detected']} detected · {stats['largest']} in the largest group · {len(groups)} groups. These are candidate joins, not verified reconstructions.</p>
<div class="row"><figure><figcaption>Input photo · detected fragments</figcaption><img src="segmented.jpg" alt="Detected paper fragments"></figure><figure><figcaption>Assembly sequence · largest group</figcaption><img id="frame" src="step_00.png" alt="Assembly step"></figure></div>
<p><button id="play">Play</button> <input aria-label="Step" id="step" type="range" min="0" max="{len(steps)-1}" value="{len(steps)-1}"> <span id="label"></span></p>
<h2>OCR transcript · largest group</h2><pre>{tx}</pre><p>{html.escape(stats['ocr_note'])} Missing text is not filled in by guessing.</p>{imgs}<a href="edit.html">Adjust the layout manually</a>
<script>const steps={data},s=document.querySelector('#step'),f=document.querySelector('#frame'),p=document.querySelector('#play'),l=document.querySelector('#label');let timer=null;function draw(){{let n=+s.value;f.src=steps[n].file;l.textContent=steps[n].label}}s.oninput=draw;p.onclick=()=>{{if(timer){{clearInterval(timer);timer=null;p.textContent='Play';return}}s.value=0;draw();p.textContent='Pause';timer=setInterval(()=>{{if(+s.value>=steps.length-1){{clearInterval(timer);timer=null;p.textContent='Play'}}else{{s.value=+s.value+1;draw()}}}},460)}};draw();</script>''',encoding='utf-8')

def run(path,out,threshold=None,min_score=19,language='eng',max_px=1800):
    out.mkdir(parents=True,exist_ok=True)
    im=ImageOps.exif_transpose(Image.open(path)).convert('RGB');im.thumbnail((max_px,max_px))
    parts=segment(im,threshold)
    if not parts:raise ValueError('No fragments detected. Try an overhead photo of light paper on a dark, matte surface.')
    if len(parts)>45:raise ValueError('More than 45 objects were detected. Crop the background or use fewer separate fragments.')
    edges=match(parts);groups,links=assemble(parts,edges,min_score)
    seg=im.copy();d=ImageDraw.Draw(seg)
    for p in parts:
        x,y=p['xy']; c=p['cont']+[x,y]
        d.line([tuple(a) for a in c]+[tuple(c[0])],fill='#df894a',width=3)
        d.text((x+3,y+3),str(p['id']),fill='white',stroke_width=2,stroke_fill='#32221a')
    seg.save(out/'segmented.jpg',quality=92)
    for i,g in enumerate(groups,1):render(parts,g).save(out/f'group_{i:02d}.png')
    big=groups[0]
    txt,rotation,note=ocr(render(parts,big),language)
    if rotation is None:rotation=deskew_angle(render(parts,big))
    glinks=[(i,j,sc,e) for i,j,sc,e in links if i in big and j in big]
    graph={i:[] for i in big}
    for i,j,s,e in glinks:
        graph[i].append((s,j));graph[j].append((s,i))
    order=[max(big,key=lambda k:parts[k]['area'])]
    while len(order)<len(big):
        q=[(s,i,j) for i in order for s,j in graph[i] if j not in order]
        if not q:break
        order.append(max(q)[2])
    steps=[]
    for k,p in enumerate(order):
        name=f'step_{k:02d}.png';a=render(parts,big,set(order[:k+1])).rotate(rotation,expand=True,resample=Image.Resampling.BICUBIC)
        a.save(out/name)
        steps.append(dict(file=name,label=f'{k+1} / {len(order)} · fragment {parts[p]["id"]}'))
    stats=dict(detected=len(parts),largest=len(big),groups=[len(g) for g in groups],text=txt,ocr_note=note,links=[dict(a=int(i)+1,b=int(j)+1,score=round(float(s),1),mean_edge_error_px=e) for i,j,s,e in links])
    (out/'result.json').write_text(json.dumps(stats,ensure_ascii=False,indent=2),encoding='utf-8')
    (out/'transcript.txt').write_text(txt,encoding='utf-8')
    report(out,stats,steps,groups)
    editor(out,parts,groups,im.size,rotation)
    return stats

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('photo',type=Path,nargs='?');p.add_argument('--check-ocr',action='store_true');p.add_argument('--out',type=Path,default=Path('seamline_result'));p.add_argument('--threshold',type=int);p.add_argument('--min-score',type=float,default=19);p.add_argument('--language',default='eng');p.add_argument('--max-px',type=int,default=1800)
    a=p.parse_args()
    if a.check_ocr:
        exe,note=check_ocr(a.language);print(note)
        sys.exit(0 if exe else 2)
    if not a.photo:p.error('provide a photo or use --check-ocr')
    try: print(json.dumps(run(a.photo,a.out,a.threshold,a.min_score,a.language,a.max_px),ensure_ascii=False))
    except (ValueError,OSError) as exc: p.exit(2,str(exc)+'\n')
