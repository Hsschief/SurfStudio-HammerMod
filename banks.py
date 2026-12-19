# SPDX-License-Identifier: GPL-3.0-only
"""Standalone geometry for stock CS2 Hammer, coordinates in Hammer units."""
from pathlib import Path
import sys, math, os, re, json
from dataclasses import dataclass, asdict
import numpy as np
ROOT = Path(sys.executable if getattr(sys,'frozen',False) else __file__).resolve().parent

from cs2map.mesh import Mesh
from cs2map.vmap import VMap


CS = Path(os.getenv('CS2_ROOT',r'C:\Program Files (x86)\Steam\steamapps\common\Counter-Strike Global Offensive'))
ADDONS = CS/'content/csgo_addons'
GRID='materials/dev/dev_measuregeneric01.vmat'
CLIP='materials/tools/toolsplayerclip.vmat'

@dataclass(frozen=True)
class Bank:
    profile:str='Straight'
    length:float=1536
    run:float=256
    angle:float=53.130102354
    radius:float=1536
    sweep:float=90
    steps:int=12
    drop:float=0
    turn:str='Left'
    high:str='Right'
    lead:float=256
    material:str=GRID

    def geometry(self):
        arc=self.profile!='Straight'
        if self.profile not in ('Straight','Curve','Spiral') or self.turn not in ('Left','Right') or self.high not in ('Left','Right'):
            raise ValueError('Unknown bank orientation or profile')
        if not re.fullmatch(r'[a-z0-9_/-]+\.vmat',self.material) or self.material.startswith('/'):
            raise ValueError('Use an addon-relative .vmat path')
        if not 46<=self.angle<=75 or not 64<=self.run<=1024:
            raise ValueError('Use 46–75 degrees and a horizontal run of 64–1024')
        if not 0<=self.drop<=12000: raise ValueError('Drop must be between 0 and 12000')
        side=1 if self.high=='Left' else -1
        b=side*math.tan(math.radians(self.angle))
        if arc:
            if not self.run*1.5<=self.radius<=8000: raise ValueError('Radius must be at least 1.5 × run and at most 8000')
            if not 96<=self.lead<=2048: raise ValueError('Entry and exit must be 96–2048')
            if not 1<=self.sweep<=(720 if self.profile=='Spiral' else 270): raise ValueError('Use 1–270° or up to 720° for spirals')
            if not 2<=self.steps<=192 or self.sweep/self.steps>15: raise ValueError('Use 2–192 divisions and at most 15° per division')
            if self.profile=='Spiral' and self.drop<=0: raise ValueError('Set a positive spiral drop')
            turn=1 if self.turn=='Left' else -1
            a=turn*math.radians(self.sweep)/self.steps
            half=self.radius*math.tan(abs(a)*.5)
            spans=np.full(self.steps+1,2*half)
            spans[[0,-1]]=half+self.lead
            angles=np.arange(len(spans))*a
        else:
            if not 128<=self.length<=16000: raise ValueError('Length must be 128–16000')
            spans=np.array([float(self.length)])
            angles=np.zeros(1)
        slope=-self.drop/spans.sum()
        if abs(slope)>.45: raise ValueError('Reduce drop to 45% of path length or less')
        if arc and self.sweep>=270 and self.drop*360/self.sweep<abs(b)*self.run+240:
            raise ValueError('Increase vertical clearance per turn')
        t=np.column_stack((np.cos(angles),np.sin(angles)))
        n=np.column_stack((-t[:,1],t[:,0]))
        g=slope*t+b*n
        mids=np.vstack((np.zeros(3),np.cumsum(np.column_stack((t*spans[:,None],slope*spans)),axis=0)))
        # The shared joint runs parallel to the average gradient, orthogonal
        # to the change of plane. Both banks agree along the whole edge.
        w=np.vstack((n[0],n))
        if arc:
            w[1:-1]=(g[:-1]+g[1:])/(2*b*math.cos(a/2))
            w[[0,-1]]*=math.cos(a/2)*(1+(slope/b)**2)
        width=np.column_stack((w,(w*np.vstack((g[0],g))).sum(axis=1)))*self.run/2
        rows=np.stack((mids-width,mids+width),axis=1)
        if not np.isfinite(rows).all() or np.abs(rows).max()>15800: raise ValueError('Outside local coordinate range')
        delta=np.diff(rows,axis=0)
        if (delta[:,:,:2]*t[:,None,:]).sum(axis=2).min()<48: raise ValueError('Panels too short. Reduce divisions or increase radius')
        if delta[:,:,2].max()>1e-5: raise ValueError('Rising edge detected. Adjust drop or angle')
        for i,grad in enumerate(g):
            points=rows[i:i+2].reshape(-1,3)-mids[i]
            if np.max(abs(points[:,2]-points[:,:2]@grad))>1e-5: raise ValueError('Nonplanar joint')
        return rows,g,spans

def surface(rows,material,back=False):
    m=Mesh()
    for (a,b),(c,d) in zip(rows,rows[1:]):
        m.face([a,b,d,c] if back else [a,c,d,b],material)
    return m

def skin(rows,material,recess):
    lower=rows-[0,0,64]
    top=rows-[0,0,recess]
    m=surface(lower,material,True)
    for i in range(len(rows)-1):
        for j,k,l in ((0,i,i+1),(1,i+1,i)):
            m.face([top[k,j],lower[k,j],lower[l,j],top[l,j]],material)
    for i,j,k in ((0,1,0),(-1,0,1)):
        m.face([top[i,j],lower[i,j],lower[i,k],top[i,k]],material)
    return m

def slab(pair,grad):
    p=pair.reshape(-1,3)[[0,2,3,1]]
    normal=np.r_[-grad,1.]
    q=p-2*normal/np.linalg.norm(normal)
    m=Mesh()
    m.face(p,CLIP)
    m.face(q[::-1],CLIP)
    for i in range(4):
        m.face([p[i-1],q[i-1],q[i],p[i]],CLIP)
    return m

def outside_clips(rows,grad):
    """Keep the longer cover on the low edge for both turn directions."""
    delta=np.diff(rows,axis=0)
    lengths=np.linalg.norm(delta,axis=2)
    if lengths.min()<48:
        raise ValueError('Outside bank has a short edge below 48 HU. Reduce divisions.')
    yield surface(rows,CLIP),'mesh'
    stagger=(rows[:-1]+rows[1:])/2
    end=rows[-1]-.02*delta[-1]-[0,0,4]
    yield surface(np.concatenate((rows[:1],stagger,end[None])),CLIP),'mesh'
    cap=rows[-2:].copy()
    cover=np.where(rows[-1,:,2] < rows[-1,:,2].mean(),32.,20.)
    cap[0]+=.28*delta[-1]
    cap[1]+=cover[:,None]*delta[-1]/lengths[-1,:,None]
    yield slab(cap,grad),'mesh'


def meshes(bank):
    rows,g,_=bank.geometry()
    visual=skin(rows,bank.material,0)
    for (a,b),(c,d) in zip(rows,rows[1:]):
        visual.face([a,c,d,b],bank.material)
    yield visual,'none'
    yield skin(rows,CLIP,4),'mesh'
    if len(g)==1:
        yield slab(rows,g[0]),'mesh'
    elif bank.turn==bank.high:
        yield from outside_clips(rows,g[-1])
    else:
        for i,grad in enumerate(g):
            pair=rows[i:i+2].copy()
            step=pair[1]-pair[0]
            extension=42*step/np.linalg.norm(step,axis=1)[:,None]
            if i: pair[0]-=extension
            if i+1<len(g): pair[1]+=extension
            yield slab(pair,grad),'convex_multi'

def make(bank):
    v=VMap.from_template(CS,'empty')
    for mesh,physics in meshes(bank):
        v.attach(v.new_mesh(mesh,options=dict(physicsType=physics,bakelighting=physics=='none')))
    return v

def save(bank,folder,name,anchor=None):
    if name in {'con','prn','aux','nul',*(f'{n}{i}' for n in ('com','lpt') for i in range(1,10))}: raise ValueError('Reserved Windows filename')
    if not re.fullmatch('[a-z][a-z0-9_]{0,52}',name): raise ValueError('Use lowercase letters, digits and underscores')
    if anchor is None:data=make(bank).to_bytes()
    else:
        from ramps import anchored
        data=anchored(bank,anchor).to_bytes()
    (ROOT/'recipes').mkdir(exist_ok=True)
    folder.mkdir(parents=True,exist_ok=True)
    for i in range(1,1000):
        path=folder/(name+('' if i==1 else f'_v{i}')+'.vmap')
        try:
            with path.open('xb') as f: f.write(data)
        except FileExistsError: continue
        preset=ROOT/'recipes'/(path.stem+'_'+str(path.stat().st_mtime_ns)+'.json')
        preset.parent.mkdir(exist_ok=True)
        with preset.open('x') as f:
            payload=asdict(bank)
            if anchor is not None:
                payload['_pose']=[x.tolist() for x in anchor]
            json.dump(payload,f,indent=2)
        return path
    raise ValueError('Choose a fresh name')

PRESETS={
 'straight':Bank(),
 'descent':Bank(drop=256,high='Left'),
 'left_90':Bank('Curve'),
 'right_90':Bank('Curve',turn='Right',high='Left'),
 'outside_45':Bank('Curve',sweep=45,steps=6,high='Left'),
 'spiral_360':Bank('Spiral',radius=1280,sweep=360,steps=48,drop=1152),
}




def inspect_file(path):
    """Report upward slopes in mesh-local coordinates. Never writes to the source."""
    results=[]
    skipped=0
    for node in VMap.load(Path(path)).iter_nodes():
        if node.type=='CMapPrefab':
            skipped+=1
            continue
        if node.type!='CMapMesh':continue
        try:
            md=node['meshData']
            if any(md['subdivisionData']['subdivisionLevels']) or any(abs(a)>1e-5 for a in node['angles']) or any(abs(s-1)>1e-5 for s in node['scales']):
                skipped+=1
                continue
            pos=next(s['data'] for s in md['vertexData']['streams'] if s['semanticName']=='position')
            mats=next(s['data'] for s in md['faceData']['streams'] if s['semanticName']=='materialindex')
            for index,first in enumerate(md['faceEdgeIndices']):
                points=[]
                edge=first
                while True:
                    vertex=md['edgeVertexIndices'][edge]
                    points.append(pos[md['vertexDataIndices'][vertex]])
                    edge=md['edgeNextIndices'][edge]
                    if edge==first: break
                    if len(points)>len(md['edgeNextIndices']):raise ValueError('Invalid edge loop')
                pts=np.array(points,dtype=float)
                pts-=pts.mean(axis=0)
                normal=np.cross(pts,np.roll(pts,-1,axis=0)).sum(axis=0)
                if normal[2]<=1e-8:continue
                normal/=np.linalg.norm(normal)
                angle=math.degrees(math.acos(min(1,normal[2])))
                if angle<1 or angle>=89.999:continue
                deviation=max(abs(pts@normal))
                material=md['materials'][mats[md['faceDataIndices'][index]]]
                results.append((node['nodeID'],index,round(angle,5),round(deviation,5),node.get('physicsType','default'),Path(material).stem))
        except (KeyError,IndexError,StopIteration,ValueError,TypeError):
            skipped+=1
    return results,skipped
