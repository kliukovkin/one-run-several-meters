import csv,glob,os,statistics as st,collections,sys
R=collections.defaultdict(list)
for d in sorted(glob.glob('results/*/')):
    n=os.path.basename(d.rstrip('/')); lock=n.split('-')[1]
    stages=list(csv.DictReader(open(d+'stages.csv')))
    pm=[(float(r['t_s']),float(r['ch4_mW'])/1000,float(r['ch7_mW'])/1000) for r in csv.DictReader(open(f'raw/{n}/pmd_all16.csv'))]
    nv=list(csv.DictReader(open(f'raw/{n}/nvml.csv')))
    tk=[k for k in nv[0] if k.startswith('t')][0]; pk=[k for k in nv[0] if 'mw' in k.lower() or 'power' in k.lower() or k.lower().endswith('_w')][0]
    sc=0.001 if 'mw' in pk.lower() else 1
    nv=[(float(r[tk]),float(r[pk])*sc) for r in nv]
    for s in stages:
        ks=list(s); name=s[ks[0]]; t0=float(s[[k for k in ks if 'start' in k.lower() or k.lower() in('t0','t0_s')][0]]); t1=float(s[[k for k in ks if 'end' in k.lower() or k.lower() in('t1','t1_s')][0]])
        a=t0+(5 if name.startswith('idle') else 10)
        p=[x for x in pm if a<=x[0]<=t1]; v=[x[1] for x in nv if a<=x[0]<=t1]
        if not p or not v: continue
        # time-weighted would be better; frames are uniform in polling so mean is fine
        R[(lock,name)].append((st.mean(v),st.mean(x[1] for x in p),st.mean(x[2] for x in p)))
print('lock stage n | NVML | 16pin | slot | NVML-16pin | NVML-(16pin+slot) mean sd')
for (lock,name),v in sorted(R.items()):
    g=[a-b for a,b,c in v]; g2=[a-b-c for a,b,c in v]
    print(lock,name,len(v),'| %.1f | %.1f | %.2f | %.1f | %.1f sd %.2f'%(st.mean(a for a,b,c in v),st.mean(b for a,b,c in v),st.mean(c for a,b,c in v),st.mean(g),st.mean(g2),st.pstdev(g2) if len(g2)>1 else 0))
