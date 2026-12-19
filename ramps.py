# SPDX-License-Identifier: GPL-3.0-only
"""Read saved Hammer mesh data. Treat authored visual nodes as immutable input."""
from dataclasses import dataclass
from pathlib import Path
import math
import numpy as np
import banks
from banks import Bank,Mesh,VMap,CLIP,slab,surface

TOL=.02
def key(p):
    return tuple(np.round(p,3))

def unit(p):
    d=np.linalg.norm(p)
    if d<1.e-7: raise ValueError('Zero length edge')
    return p/d

def normal(p):
    q=p-np.mean(p,axis=0)
    return unit(np.cross(q,np.roll(q,-1,axis=0)).sum(axis=0))

def yaw_matrix(a):
    c,s=math.cos(a),math.sin(a)
    return np.array([[c,-s,0],[s,c,0],[0,0,1.]])

@dataclass
class Face:
    ident:int
    index:int
    p:np.ndarray
    material:str
    @property
    def n(self):return normal(self.p)
    @property
    def slope(self):return math.degrees(math.acos(np.clip(self.n[2],-1,1)))
    @property
    def warp(self):return float(np.max(abs((self.p-self.p.mean(0))@self.n)))
    @property
    def grad(self):return -self.n[:2]/self.n[2]
    @property
    def clip(self):return Path(self.material).stem.lower().startswith(('toolsclip','toolsplayerclip'))
    @property
    def ride(self):return not self.clip and 40<=self.slope<85

def faces(node):
    md=node['meshData']
    if any(md['subdivisionData']['subdivisionLevels']):raise ValueError('Bake subdivisions in Hammer first')
    pitch,yaw,roll=node.get('angles',(0,0,0))
    if abs(pitch)+abs(roll)>.0001 or min(node.get('scales',(1,1,1)))<=0:
        raise ValueError('Freeze pitch, roll and mirrored transforms in Hammer first')
    def stream(k,name):return next(s['data'] for s in md[k]['streams'] if s['semanticName']==name)
    pos=np.array(stream('vertexData','position'))*node.get('scales',(1,1,1))
    pos=pos@yaw_matrix(math.radians(yaw)).T+node['origin']
    mat=stream('faceData','materialindex')
    for i,h0 in enumerate(md['faceEdgeIndices']):
        points=[]
        h=h0
        while True:
            points.append(pos[md['vertexDataIndices'][md['edgeVertexIndices'][h]]])
            h=md['edgeNextIndices'][h]
            if h==h0:break
            if len(points)>len(md['edgeNextIndices']):raise ValueError('Damaged half-edge loop')
        yield Face(node['nodeID'],i,np.array(points),md['materials'][mat[md['faceDataIndices'][i]]])

def scan(v,only=None):
    entries={}
    skipped=[]
    refs=[]
    def walk(parent):
        for n in parent.get('children',[]):
            if not hasattr(n,'get'):continue
            if n.type=='CMapPrefab':
                refs.append(n.get('targetMapPath',''))
            elif n.type=='CMapGroup':
                if np.linalg.norm(n.get('angles',[0]*3))<1e-6 and np.allclose(n.get('scales',[1]*3),1) and np.linalg.norm(n.get('origin',[0]*3))<1e-6:
                    walk(n)
                else:skipped.append('Transformed group '+str(n['nodeID']))
            elif n.type=='CMapMesh':
                if only is not None and n['nodeID'] not in only:continue
                try:
                    fs=list(faces(n))
                    if any(f.ride for f in fs):entries[n['nodeID']]=fs
                except (IndexError,TypeError,StopIteration,KeyError,ValueError) as exc:
                    skipped.append(str(n.get('nodeID'))+' '+str(exc))
    walk(v.world)
    return entries,refs,skipped

def edges(p):
    return zip(p,np.roll(p,-1,axis=0))

def simplify(p):
    p=list(p)
    while len(p)>3:
        for i,x in enumerate(p):
            a,b=p[i-1],p[(i+1)%len(p)]
            if np.linalg.norm(np.cross(x-a,unit(b-a)))<.002 and (a-x)@(b-x)<=0:
                p.pop(i)
                break
        else:break
    return np.array(p)

def split_junctions(parts):
    """Match a long edge against multiple short neighbors without moving vertices."""
    if len(parts)<2:return parts
    vertices=np.unique(np.vstack([f.p for f in parts]),axis=0)
    result=[]
    for face in parts:
        outline=[]
        for a,b in edges(face.p):
            outline.append(a)
            vector=b-a
            length=np.linalg.norm(vector)
            if length<.001:raise ValueError('Zero length riding edge')
            direction=vector/length
            offsets=vertices-a
            distance=offsets@direction
            inside=(distance>.001)&(distance<length-.001)
            candidates=np.flatnonzero(inside)
            if not len(candidates):continue
            error=offsets[candidates]-distance[candidates,None]*direction
            hits=candidates[np.linalg.norm(error,axis=1)<.0005]
            seen=set()
            for j in hits[np.argsort(distance[hits])]:
                k=key(vertices[j])
                if k not in seen:
                    outline.append(vertices[j])
                    seen.add(k)
        result.append(Face(face.ident,face.index,np.array(outline),face.material))
    return result


def merge_coplanar(parts):
    parts=split_junctions(parts)
    # Cancel internal directed edges, then walk the remaining perimeter.
    owners={}
    groups=list(range(len(parts)))
    def root(i):
        while groups[i]!=i:i=groups[i]
        return i
    for i,f in enumerate(parts):
        for a,b in edges(f.p):
            pair=key(a),key(b)
            if pair in owners:raise ValueError('Overlapping or duplicate riding edges')
            owners[pair]=i
            j=owners.get(pair[::-1])
            if j is not None and np.linalg.norm(parts[j].n-f.n)<1e-5:
                groups[root(i)]=root(j)
    sets={}
    for i,f in enumerate(parts):sets.setdefault(root(i),[]).append(f)
    result=[]
    for group in sets.values():
        boundary={}
        for f in group:
            for a,b in edges(f.p):
                pair=key(a),key(b)
                if pair[::-1] in boundary:del boundary[pair[::-1]]
                else:boundary[pair]=a
        nxt={k:(b,a) for (k,b),a in boundary.items()}
        if len(nxt)!=len(boundary) or not nxt:raise ValueError('Ambiguous outline')
        start=k=next(iter(nxt))
        loop=[]
        while k in nxt:
            k,p=nxt.pop(k)
            loop.append(p)
        if k!=start or nxt:raise ValueError('Holes or broken perimeter in riding surface')
        f=group[0]
        result.append(Face(f.ident,f.index,simplify(loop),f.material))
    return result

def seam_report(parts):
    pairs=[]
    for f in parts:
        for a,b in edges(f.p):
            if abs(a[2]-b[2])>12:pairs.append((a,b))
    if not pairs:return []
    results=[]
    for i,(a,b) in enumerate(pairs):
        for c,d in pairs[i+1:]:
            if max(np.linalg.norm(a-d),np.linalg.norm(b-c))>12:continue
            gap=max(np.linalg.norm((a-d)[:2]),np.linalg.norm((b-c)[:2]))
            step=max(abs(a[2]-d[2]),abs(b[2]-c[2]))
            if max(step,gap)>.001:results.append(f'Near seam  •  gap {gap:.3f} HU  /  step {step:.3f} HU')
            if len(results)>=6:return results
    return results

def order(parts):
    # A common cross edge defines a join, regardless of the order in the file.
    adj=[{} for _ in parts]
    seen={}
    for i,f in enumerate(parts):
        for a,b in edges(f.p):
            pair=key(a),key(b)
            if pair[::-1] in seen:
                j=seen[pair[::-1]]
                adj[i][j]=pair
                adj[j][i]=pair[::-1]
            seen[pair]=i
    ends=[i for i,a in enumerate(adj) if len(a)==1]
    if len(parts)==1:
        f=parts[0]
        if len(f.p)!=4:raise ValueError('Parametric editing requires four corners')
        i=max(range(4),key=lambda j:abs(f.p[j,2]-f.p[j-1,2]))
        p=np.roll(f.p,-i,axis=0)
        rows=np.array([[p[0],p[3]],[p[1],p[2]]])
    else:
        if len(ends)!=2 or any(len(a)>2 for a in adj):raise ValueError('Select one connected ramp strip. Check gaps or branches.')
        chain=[ends[0]]
        while len(chain)<len(parts):
            nxt=[i for i in adj[chain[-1]] if i not in chain]
            if not nxt:raise ValueError('Disconnected panels')
            chain.append(nxt[0])
        rows=[]
        for j,i in enumerate(chain):
            f=parts[i]
            if len(f.p)!=4:raise ValueError('Curved panels need four corners after merging')
            a=adj[i][chain[j-1] if j else chain[1]][0]
            k=next(l for l,x in enumerate(f.p) if key(x)==a)
            p=np.roll(f.p,-(k+1 if j else k-1),axis=0)
            if j and not np.allclose(rows[-1],p[[0,3]],atol=.001,rtol=0):raise ValueError('Joints must cross the entire riding surface')
            if not j:rows.append(p[[0,3]])
            rows.append(p[[1,2]])
        rows=np.asarray(rows)
    ends=rows.mean(1)
    d=ends[1]-ends[0]
    if ends[-1,2]>ends[0,2]+.01 or (abs(ends[-1,2]-ends[0,2])<.01 and (d[0]<-.01 or (abs(d[0])<.01 and d[1]<0))):
        rows=rows[::-1,::-1].copy()
    return rows

def fit(rows,material):
    mids=rows.mean(1)
    delta=np.diff(mids,axis=0)
    lengths=np.linalg.norm(delta[:,:2],axis=1)
    angles=np.unwrap(np.arctan2(delta[:,1],delta[:,0]))
    w=rows[0,1]-rows[0,0]
    run=np.linalg.norm(w[:2])
    a=math.degrees(math.atan2(abs(w[2]),run))
    kwargs=dict(angle=float(a),run=float(run),high='Left' if w[2]>0 else 'Right',
                drop=max(0,float(mids[0,2]-mids[-1,2])),material=material)
    if len(delta)==1:bank=Bank(length=float(lengths[0]),**kwargs)
    else:
        change=np.diff(angles)
        step=float(np.mean(change))
        if abs(step)<1e-5 or np.max(abs(change-step))>.002 or len(delta)<3:
            raise ValueError('Use exact clips for non-circular paths')
        radius=float(np.median(lengths[1:-1])/(2*math.tan(abs(step)/2)))
        lead=float(lengths[0]-radius*math.tan(abs(step)/2))
        sweep=round(abs(math.degrees(step))*(len(delta)-1),3)
        slope=kwargs['drop']/lengths.sum()
        kwargs['run']=float(run/(math.cos(step/2)*(1+(slope/math.tan(math.radians(a)))**2)))
        bank=Bank('Spiral' if sweep>270 else 'Curve',radius=radius,lead=lead,steps=len(delta)-1,
                  sweep=sweep,turn='Left' if step>0 else 'Right',**kwargs)
    mat=yaw_matrix(angles[0])
    predicted=bank.geometry()[0]@mat.T+mids[0]
    if np.max(abs(predicted-rows))>.12:raise ValueError('Irregular shape. Use exact clips to keep its outline.')
    return bank,mids[0],mat

def extruded(f):
    p=f.p
    q=p-2*f.n
    m=Mesh()
    m.face(p,CLIP)
    m.face(q[::-1],CLIP)
    for i in range(len(p)):m.face([p[i-1],q[i-1],q[i],p[i]],CLIP)
    return m

def trim(p,n,origin):
    # Keep side and back geometry below the riding line, including wedge toes.
    out=[]
    dist=(p-origin)@n+4*n[2]
    for i,b in enumerate(p):
        a=p[i-1]
        x,y=dist[i-1],dist[i]
        if (x<0)!=(y<0):out.append(a+x/(x-y)*(b-a))
        if y<0:out.append(b)
    return np.array(out)

def backs(fs):
    tops=[f for f in fs if f.ride]
    corners={key(x) for f in tops for x in f.p}
    m=Mesh()
    for f in fs:
        if f.ride:continue
        p=f.p.copy()
        if f.clip:raise ValueError('Separate tool clip faces from the visible bank first')
        if f.warp>TOL:raise ValueError(f'Nonplanar back or side on face {f.index}')
        if len(tops)==1:
            p=trim(p,tops[0].n,tops[0].p[0])
        else:
            # A shared boundary edge on a vertical side must lower as a unit.
            top=[key(x) in corners for x in p]
            if any(top):
                if abs(f.n[2])>.01:raise ValueError('Nonvertical side shares a riding joint. Separate its mesh first.')
                p[top,2]-=4
        if len(p)>=3:
            try:m.face(p,CLIP)
            except ValueError as e:raise ValueError('Degenerate side after trim. Inspect thin geometry.') from e
    return m

def analyze(entries,ids):
    if not ids:raise ValueError('Select one or more visible ramp meshes')
    allfaces=[f for i in ids for f in entries[i]]
    riding=[f for f in allfaces if f.ride]
    if len(riding)>512:raise ValueError('Select one bank at a time (up to 512 riding faces)')
    if not riding:raise ValueError('No riding surface')
    notes=seam_report(riding)
    bad=[f for f in riding if f.warp>TOL]
    if bad:raise ValueError(f'Warp {bad[0].warp:.3f} HU on mesh {bad[0].ident}, face {bad[0].index}. Flatten in Hammer first.')
    if notes:raise ValueError('\n'.join(notes))
    parts=merge_coplanar(riding)
    if any(f.warp>TOL for f in parts):raise ValueError('Merged panels deviate from a plane')
    angles=[p.slope for p in parts]
    notes.append(f'{len(riding)} riding faces → {len(parts)} planes   •   {min(angles):.3f}–{max(angles):.3f}°')
    if min(angles)<46:notes.append('Shallow slope. Check ground contact.')
    if np.ptp(angles)>.5:notes.append('Slope spread exceeds 0.5°. Check transitions.')
    if len(parts)==1 and len(parts[0].p)!=4:
        notes.append('Polygon outline retained. Parametric reshape unavailable.')
        rows=None
    else:
        rows=order(parts)
        z=np.diff(rows[:,:,2],axis=0)
        if z.max()>.05:notes.append(f'Rising edge of {z.max():.2f} HU detected. Check for a lip.')
        if len(parts)>1:
            changes=np.diff(z/np.linalg.norm(np.diff(rows[:,:,:2],axis=0),axis=2),axis=0)
            if np.max(abs(changes))>.08:notes.append('Abrupt grade change at a panel joint.')
    return parts,rows,notes

def collision(entries,ids):
    parts,rows,notes=analyze(entries,ids)
    result=[]
    for i in ids:
        m=backs(entries[i])
        if m.faces:result.append((m,'mesh'))
    if len(parts)==1:
        result.append((extruded(parts[0]),'mesh'))
    else:
        g=[]
        for pair in zip(rows,rows[1:]):
            p=np.array(pair).reshape(-1,3)[[0,2,3,1]]
            n=normal(p)
            if n[2]<=.01:raise ValueError('Invalid panel winding')
            g.append(-n[:2]/n[2])
        g=np.asarray(g)
        t=np.diff(rows.mean(axis=1)[:,:2],axis=0)
        lengths=np.linalg.norm(t,axis=1)
        if lengths.min()<.001:raise ValueError('Collapsed panel centerline')
        t/=lengths[:,None]
        turns=np.degrees(np.arccos(np.clip((t[1:]*t[:-1]).sum(axis=1),-1,1)))
        if turns.max()>15.01:
            j=int(np.argmax(turns))
            notes.append(f'Joint {j+1} turns {turns[j]:.1f}°. Check high lines or add divisions.')
        k=(np.diff(g,axis=0)*(t[1:]+t[:-1])).sum(axis=1)
        if (k<-.0001).any() and (k>.0001).any():raise ValueError('Split the bank at the bend reversal first')
        if (k<-.0001).any():
            notes.append('Outside bend • experimental. Check mid and high lines.')
            result.extend(banks.outside_clips(rows,g[-1]))
            notes.append('Planar exit cover extends 20-32 HU')
        else:
            for i,grad in enumerate(g):
                pair=rows[i:i+2].copy()
                step=pair[1]-pair[0]
                lengths=np.linalg.norm(step,axis=1)
                if lengths.min()<48:raise ValueError('Short edge below 48 HU. Reduce divisions first.')
                extension=42*step/lengths[:,None]
                if i:pair[0]-=extension
                if i+1<len(g):pair[1]+=extension
                result.append((slab(pair,grad),'convex_multi'))
    return result,notes

def add_clips(v,clips):
    for m,phys in clips:
        v.attach(v.new_mesh(m,options={'physicsType':phys,'bakelighting':False}))

def extract(v,ids):
    dst=VMap.from_template(banks.CS,'empty')
    for ident in ids:
        src=v.node(ident)
        if src.get('children',[]):raise ValueError('Choose individual world meshes')
        visual=dst.clone(src)
        visual.set('physicsType','string','none')
        dst.attach(visual)
    return dst

def anchored(bank,anchor):
    offset,rotation=anchor
    dst=VMap.from_template(banks.CS,'empty')
    for mesh,physics in banks.meshes(bank):
        p=np.asarray(mesh.positions)@rotation.T+offset
        if abs(p).max()>16380:raise ValueError('Edited bank exceeds Hammer world bounds')
        mesh.positions=[tuple(row) for row in p]
        dst.attach(dst.new_mesh(mesh,options=dict(physicsType=physics,bakelighting=physics=='none')))
    return dst

def attach_reference(v,path):
    from cs2map.dmx import Element
    node=Element('CMapPrefab','')
    v._node_common(node)
    v._transform(node,(0.,0.,0.),(0.,0.,0.),(1.,1.,1.))
    for k,t,x in [('targetMapPath','string',path),('targetName','string',''),('fixupEntityNames','bool',True),
                  ('useTargetNameAsPrefix','bool',False),('loadIfNested','bool',True),('visexclude','bool',False),
                  ('loadAtRuntime','bool',False),('variableOverrideNames','string_array',[]),
                  ('variableOverrideValues','string_array',[]),('editorOnly','bool',False),('force_hidden','bool',False)]:
        node.set(k,t,x)
    v.attach(node)
def selection_sets(v):
    root=v.doc.root.get('rootSelectionSet')
    sets={}
    todo=list(root.get('children',[])) if root else []
    seen=set()
    while todo:
        group=todo.pop()
        if id(group) in seen:continue
        seen.add(id(group))
        todo.extend(group.get('children',[]))
        data=group.get('selectionSetData')
        if not data or data.type!='CObjectSelectionSetDataElement':continue
        title=group.get('selectionSetName','').strip()
        members=[n.get('nodeID') for n in data.get('selectedObjects',[]) if hasattr(n,'get')]
        if title and members:sets.setdefault(title,[]).extend(members)
    return sets

def add_set(v,title,nodes):
    from cs2map.dmx import Element
    root=v.doc.root.get('rootSelectionSet')
    if root is None:return
    titles={name.lower() for name in selection_sets(v)}
    name=title
    i=1
    while name.lower() in titles:
        i+=1
        name=f'{title} {i}'
    group=Element('CMapSelectionSet','')
    data=Element('CObjectSelectionSetDataElement','objectSelectionSetData')
    data.set('selectedObjects','element_array',nodes)
    group.set('children','element_array',[])
    group.set('selectionSetName','string',name)
    group.set('selectionSetData','element',data)
    root['children']=[*root.get('children',[]),group]
    return name
