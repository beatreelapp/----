# all the lines the dress is built from, put on her skin (painter frame, mm) -> mylines.json for the painter
import json, sys, numpy as np, trimesh
sys.path.insert(0,'/home/claude/halter'); from strap_v2_lines import STRAP_OUTER, STRAP_INNER, UNDER_BUST
bj=json.load(open('/home/claude/dresspaint/body.json')); q=np.array(bj['pos']); P=np.c_[q[:,0],q[:,2],-q[:,1]]
M=trimesh.Trimesh(P,np.array(bj['tri']),process=False)
def on_skin(pts, step=2.0):
    pts=np.array(pts,float); out=[pts[0]]
    for a,b in zip(pts[:-1],pts[1:]):
        n=max(1,int(np.ceil(np.linalg.norm(b-a)/step)))
        for t in np.arange(1,n+1)/n: out.append(a+(b-a)*t)
    out=np.array(out); c,_,tid=trimesh.proximity.closest_point(M,out)
    nrm=M.face_normals[tid]; return np.round(c+nrm*0.8,1).tolist()
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import dijkstra
_T=np.array(bj['tri']); _E=np.unique(np.sort(np.r_[_T[:,[0,1]],_T[:,[1,2]],_T[:,[2,0]]],1),axis=0); _L=np.linalg.norm(P[_E[:,0]]-P[_E[:,1]],axis=1)
_G=coo_matrix((np.r_[_L,_L],(np.r_[_E[:,0],_E[:,1]],np.r_[_E[:,1],_E[:,0]])),shape=(len(P),)*2).tocsr()
def on_skin_path(pts):
    # follow her skin from control point to control point (never jumps across a fold), then soften and lift 0.8 mm
    pts=np.array(pts,float); idx=[int(np.argmin(np.linalg.norm(P-p,axis=1))) for p in pts]; path=[idx[0]]
    for a,b in zip(idx[:-1],idx[1:]):
        if a==b: continue
        _,pr=dijkstra(_G,indices=a,return_predecessors=True); seg=[b]
        while seg[-1]!=a: seg.append(pr[seg[-1]])
        path+=seg[::-1][1:]
    V=P[path].astype(float)
    for _ in range(4): V[1:-1]=V[1:-1]*0.5+(V[:-2]+V[2:])*0.25
    return on_skin(V,2.0)
def smooth(pts,it=3):
    p=np.array(pts,float)
    for _ in range(it): p[1:-1]=(p[:-2]+2*p[1:-1]+p[2:])/4
    return p
lines={}
lines['strap_outer']=smooth([(131,332,-63),(132,342,-55),(133,349,-50),(135,362,-40),(137,370,-34),(138,380,-27),(139,392,-22),(139,400,-19)]+list(STRAP_OUTER[::-1]),2)[::-1]
_si=[p for p in STRAP_INNER if p[1]>=320]+[(17,315,75),(12,305,45),(6,285,31),(2,255,27),(0,232,26)]   # the V bottom follows the valley between the breasts
lines['strap_inner']=smooth(_si,2)
lines['under_bust']=smooth(UNDER_BUST,2)
lines['back_v']=smooth([(0,160,-100),(10,177,-96),(20,189,-95),(30,200,-96),(40,210,-97),(50,219,-98),(60,227,-100),(70,236,-100),(80,248,-97),(90,262,-94),(100,278,-91),(110,291,-86),(120,307,-79),(126,318,-73),(130,327,-66),(131,332,-63)],2)
lines['neck_top']=smooth([(66,566,-108),(57,566,-112),(48,565,-115),(40,564,-118),(30,562,-121),(20,561,-122),(10,560,-123),(0,559,-123)],1)
lines['neck_bottom']=smooth([(94,542,-100),(85,538,-110),(72,535,-120),(60,533,-127),(45,531,-131),(30,529,-134),(15,528,-136),(0,527,-137)],1)
# hem: slice both legs at 30 cm from the floor (y = -500), and the slit on her left leg (+x) up to 60 cm
sec=M.section(plane_origin=[0,-500,0],plane_normal=[0,1,0]); paths=sec.discrete
hem=[]
for pth in paths:
    pth=np.array(pth)
    if np.abs(pth[:,0]).max()<250 and len(pth)>8: hem.append(pth)
out=[{'p':on_skin_path(v),'m':True,'k':'pen','c':k} for k,v in lines.items()]
for i,h in enumerate(hem):
    if h[:,0].mean()>0: continue                      # one leg; the other is the mirror
    out.append({'p':on_skin(np.r_[h,h[:1]],3),'m':True,'k':'pen','c':'hem'})
# slit: outer side of the +x leg, two edges 5 mm apart meeting at the top
ys=np.arange(-500,-196,8); edge_a=[];edge_b=[]
for y in ys:
    s=M.section(plane_origin=[0,y,0],plane_normal=[0,1,0])
    if s is None: continue
    pts=np.vstack([np.array(p) for p in s.discrete]); pts=pts[pts[:,0]>0]
    if not len(pts): continue
    o=pts[np.argmax(pts[:,0])]; edge_a.append(o+[0,0,5]); edge_b.append(o+[0,0,-5])
top=(edge_a[-1]+edge_b[-1])/2+[0,12,0]
out.append({'p':on_skin(edge_a+[top]),'m':False,'k':'pen','c':'slit'})
out.append({'p':on_skin(edge_b+[top]),'m':False,'k':'pen','c':'slit'})
json.dump(out,open('/home/claude/dresspaint/mylines.json','w'))
print([(s['c'],len(s['p'])) for s in out], 'hem loops',len(hem))
