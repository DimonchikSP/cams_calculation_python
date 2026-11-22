# Розрахунок покриття та густини пікселів камер для тестової аудиторії.
# Координати: x – поперек (0 = стіна з шафою, W = стіна з вікнами), y – уздовж (0 = торцева стіна з шафою).
import numpy as np, math, json
W,L,H=6.0,9.0,2.6
hc=2.4
wardrobe=(0,0.65,0,2.98)          # x0,x1,y0,y1
col1=(W-0.45,W,1.75,2.15)
col2=(W-0.45,W,L-0.45,L)
obst=[col1,col2]   # wardrobe against wall: footprint excluded, h=2.2
def inside(o,x,y): return o[0]<=x<=o[1] and o[2]<=y<=o[3]
def seg_rect(p,q,r):
    # does segment p->q (2D) intersect rect r (strict interior)
    n=60
    for t in np.linspace(0.02,0.98,n):
        x=p[0]+(q[0]-p[0])*t; y=p[1]+(q[1]-p[1])*t
        if r[0]+1e-6<x<r[1]-1e-6 and r[2]+1e-6<y<r[3]-1e-6: return True
    return False
pts=[]
for x in np.arange(0.1,W,0.2):
  for y in np.arange(0.1,L,0.2):
    if any(inside(o,x,y) for o in obst+[wardrobe]): continue
    pts.append((x,y))
pts=np.array(pts)
CAM={'std':(66,41),'wide':(102,67)}
def seen(cam,p,typ,tilt):
    hf,vf=CAM[typ]
    cx,cy,pan=cam
    dx,dy=p[0]-cx,p[1]-cy
    d=math.hypot(dx,dy)
    if d<0.05: return False,0
    ang=math.degrees(math.atan2(dy,dx))-pan
    ang=(ang+180)%360-180
    if abs(ang)>hf/2: return False,d
    # vertical: feet z=0 and head z=1.8 must be within [tilt-vf/2, tilt+vf/2] (angles below horizontal)
    a_feet=math.degrees(math.atan2(hc-0,d)); a_head=math.degrees(math.atan2(hc-1.8,d))
    if not (tilt-vf/2<=a_head and a_feet<=tilt+vf/2): return False,d
    for o in obst:
        if seg_rect((cx,cy),p,o): return False,d
    return True,d
def evaluate(cams,typ,Nh):
    hf=CAM[typ][0]
    best=None
    for tilt in np.arange(10,60,1.0):
        cnt=np.zeros(len(pts)); rho=np.zeros(len(pts))
        for c in cams:
            for i,p in enumerate(pts):
                s,d=seen(c,p,typ,tilt)
                if s:
                    cnt[i]+=1
                    ds=math.hypot(d,hc-1.1)
                    rho[i]=max(rho[i],Nh/(2*ds*math.tan(math.radians(hf/2))))
        cov=(cnt>=1).mean(); red=(cnt>=2).mean()
        key=(cov,red)
        if best is None or key>best[0]:
            best=(key,tilt,cnt,rho)
    (cov,red),tilt,cnt,rho=best
    seenr=rho[cnt>=1]
    return dict(cov=round(cov*100,1),red=round(red*100,1),tilt=tilt,
                rho_min=round(seenr.min(),0) if len(seenr) else 0,
                f80=round((rho>=80).mean()*100,1),f125=round((rho>=125).mean()*100,1),
                f250=round((rho>=250).mean()*100,1))
opts={
 'В1 1×Std, центр торцевої стіни':([(W/2,L,-90)],'std'),
 'В2 1×Wide, центр торцевої стіни':([(W/2,L,-90)],'wide'),
 'В3 1×Wide, кут стіни навпроти вікон':([(0,L,-45)],'wide'),
 'В4 2×Wide, обидва кути стіни навпроти вікон':([(0,L,-45),(0,0,45)],'wide'),
 'В5 2×Wide, протилежні кути по діагоналі':([(0,L,-45),(W,0,135)],'wide'),
 'В6 2×Wide, стіна з вікнами':([(5.5,L-0.5,-135),(W,0,135)],'wide'),
}
res={}
for k,(c,t) in opts.items():
    for Nh in (1920,4608):
        r=evaluate(c,t,Nh); res[f'{k} | {Nh}']=r; print(k,Nh,r)
import os
out=os.path.join(os.path.dirname(os.path.abspath(__file__)),'cams.json')
json.dump(res,open(out,'w',encoding='utf-8'),ensure_ascii=False,indent=1)
print('Результати збережено:',out)
print('points',len(pts))
