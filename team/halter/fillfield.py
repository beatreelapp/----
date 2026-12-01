# his filled area (painter) -> a smooth signed field on Robin's skin: >0 fabric, <0 skin, 0 = his line (no mesh saw teeth)
import json, numpy as np
from scipy.spatial import cKDTree
from scipy.sparse import coo_matrix, diags
from scipy.sparse.csgraph import dijkstra
def load(body_json, runs_txt):
    bj=json.load(open(body_json)); q=np.array(bj['pos']); P=np.c_[q[:,0],q[:,2],-q[:,1]]; T=np.array(bj['tri'])
    on=np.zeros(len(P),bool)
    for r in open(runs_txt).read().strip().split(','):
        a,b=map(int,r.split('-')); on[a:b+1]=True
    E=np.unique(np.sort(np.r_[T[:,[0,1]],T[:,[1,2]],T[:,[2,0]]],1),axis=0)
    L=np.linalg.norm(P[E[:,0]]-P[E[:,1]],axis=1); n=len(P)
    G=coo_matrix((np.r_[L,L],(np.r_[E[:,0],E[:,1]],np.r_[E[:,1],E[:,0]])),shape=(n,n)).tocsr()
    # distance (along the skin) to the other side; the boundary sits halfway on each crossing edge
    cross=on[E[:,0]]!=on[E[:,1]]; bnd=np.unique(E[cross].ravel())
    d=dijkstra(G,indices=bnd,min_only=True)
    # half-edge correction: boundary vertices are about half an edge from the true line
    half=np.zeros(n); np.maximum.at(half,E[cross,0],L[cross]/2); np.maximum.at(half,E[cross,1],L[cross]/2)
    f=np.where(on,1,-1)*(d+np.where(half>0,half,0)*0+np.minimum(d,0)+0.0)
    f=np.where(on,d,-d); f=f+np.where(on,1,-1)*0.5*np.median(L[cross])     # boundary verts ~half an edge from the line
    # smooth the field along the skin: the zig-zag of the coarse mesh averages out to his smooth line
    A=coo_matrix((np.ones(2*len(E)),(np.r_[E[:,0],E[:,1]],np.r_[E[:,1],E[:,0]])),shape=(n,n)).tocsr()
    deg=np.asarray(A.sum(1)).ravel(); W=diags(1/deg)@A
    for _ in range(12): f=0.5*f+0.5*(W@f)
    return P, f, cKDTree(P)
def sample(Vw, center, P, f, kd, k=6):
    pp=np.c_[Vw[:,0]*1000,(Vw[:,2]-center[2])*1000,-(Vw[:,1]-center[1])*1000]
    dd,ii=kd.query(pp,k=k); w=1/np.maximum(dd,1.0)**2
    return (f[ii]*w).sum(1)/w.sum(1)
