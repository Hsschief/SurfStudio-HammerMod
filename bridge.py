# SPDX-License-Identifier: GPL-3.0-only
"""Local file exchange for stock Hammer. No clipboard, key hooks or process access."""
from pathlib import Path
import hashlib, os, re, socket, struct, tempfile, time
from dataclasses import dataclass
import banks
from ramps import add_set,VMap,extract,scan,collision,add_clips,attach_reference

def digest(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()

def fresh(folder,name):
    if name in {'con','prn','nul','aux'} or re.fullmatch('(lpt|com)[1-9]',name) or not re.fullmatch('[a-z][a-z0-9_]{0,57}',name):raise ValueError('Enter a short lowercase filename')
    folder.mkdir(exist_ok=True,parents=True)
    for i in range(1,1000):
        path=folder/(name+('' if i==1 else f'_v{i}')+'.vmap')
        if not path.exists() and not sidecar(path).exists() and not path.with_suffix(".surf.json").exists():return path
    raise ValueError('Choose a different filename')

def sidecar(path):
    if path.parent.name=='maps':
        return path.parent/'prefabs/surfstudio'/('map_'+path.stem+'_clips.vmap')
    return path.with_name(path.stem+'_clips.vmap')

def write_new(path,data):
    with path.open('xb') as f:f.write(data)

def clip_bytes(clips,marker=None):
    doc=VMap.from_template(banks.CS,'empty')
    add_clips(doc,clips)
    if marker and not add_set(doc,marker,list(doc.iter_nodes())):raise ValueError("Missing selection set root")
    return doc.to_bytes()

def export(v,ids,folder,name,mode):
    entries=scan(v,set(ids))[0]
    clips,notes=collision(entries,ids)
    path=fresh(folder,name)
    if mode=='only':data=clip_bytes(clips)
    else:
        dst=extract(v,ids)
        add_set(dst,"SurfStudio",list(dst.iter_nodes()))
        if mode=='linked':
            child=sidecar(path)
            attach_reference(dst,'maps/prefabs/surfstudio/'+child.name)
            data=dst.to_bytes()
            write_new(child,clip_bytes(clips))
        elif mode=='combined':
            add_clips(dst,clips)
            data=dst.to_bytes()
        else:raise ValueError('Unknown output type')
    write_new(path,data)
    return path

def check_prefab(p,v,allow_missing=False):
    child=sidecar(p)
    expected='maps/prefabs/surfstudio/'+child.name.lower()
    refs=[n for n in v.iter_nodes() if n.type=='CMapPrefab' and n['targetMapPath'].replace(chr(92),'/').lower()==expected]
    if not refs and allow_missing:return False
    if len(refs)!=1:
        raise ValueError(f'Expected one instance of {child.name}. Found {len(refs)}. Check prefab placement.')
    ref=refs[0]
    if any(ref[k]!=default for k,default in (('origin',(0.,0.,0.)),('angles',(0.,0.,0.)),('scales',(1.,1.,1.)))):
        raise ValueError('Reset the clip prefab transform in Hammer')
    if ref.get('editorOnly') or not any(n is ref for n in v.world['children']):
        raise ValueError('Place the clip prefab at the world root and enable it for compilation.')
    return True


def direct_marker(p):
    return 'SurfStudio direct '+p.stem.lower()


def current_ramps(v):
    from ramps import selection_sets
    groups={name:ids for name,ids in selection_sets(v).items()
            if re.fullmatch(r'SurfStudio(?: +[a-z0-9_-]+)?',name,re.I)}
    if not groups:
        raise ValueError('In Hammer, make an object set named SurfStudio or SurfStudio 1 for each bank and save.')
    ids=[i for group in groups.values() for i in group]
    if len(ids)!=len(set(ids)):raise ValueError('A mesh belongs to multiple SurfStudio sets. Use one set per bank.')
    entries=scan(v,set(ids))[0]
    clips=[]
    for name,members in groups.items():
        if any(i not in entries for i in members):
            raise ValueError(f'{name} includes unsupported objects. Select only visible ramp meshes.')
        if any(v.node(i).get('physicsType')!='none' or v.node(i).get('editorOnly') for i in members):
            raise ValueError(f'Set Physics Type to None on the visible meshes in {name}, enable them for compilation and save.')
        try:clips.extend(collision(entries,members)[0])
        except ValueError as e:raise ValueError(f'{name} — {e}') from e
    return entries,clips,len(groups)


def validate_link(p,v):
    check_prefab(p,v)
    meshes=[n for n in v.iter_nodes() if n.type=='CMapMesh']
    if p.parent.name=='maps':
        import json
        refs=json.loads(p.with_suffix('.surf.json').read_text())['visuals']
        meshes=[n for n in meshes if str(n.get('referenceID')) in refs]
        entries,_,skip=scan(v,{n['nodeID'] for n in meshes})
        if len(meshes)!=len(refs) or any(n['nodeID'] not in entries for n in meshes):
            raise ValueError('A tracked mesh was replaced or became unsupported. Select the ramp again.')
        entries={n['nodeID']:entries[n['nodeID']] for n in meshes}
        skip=[]
    else:entries,_,skip=scan(v)
    if skip or not entries or len(entries)!=len(meshes) or any(n.get('physicsType')!='none' for n in meshes):
        raise ValueError('Linked copy needs only ramp meshes with physics set to None. Keep extra detail in the parent map.')
    return entries

@dataclass
class Link:
    path: Path
    previous:str
    generated:str
    preview:object=None
    direct:bool=False
    waiting:bool=False

    @classmethod
    def current(cls,p):
        from ramps import selection_sets
        if p.parent.name!='maps' or not re.fullmatch(r'[a-z0-9_]+[.]vmap',p.name):
            raise ValueError('Choose a lowercase VMAP directly under the addon maps folder.')
        if p.with_suffix('.surf.json').exists():
            raise ValueError('This map already uses a tracking file. Use Resume link.')
        child=sidecar(p)
        if child.is_symlink() or not child.resolve().is_relative_to(p.parent.resolve()):
            raise ValueError('The generated prefab must stay inside this addon.')
        stamp=digest(p)
        doc=VMap.load(p)
        placed=check_prefab(p,doc,True)
        entries,clips,count=current_ramps(doc)
        marker=direct_marker(p)
        if child.exists():
            original=digest(child)
            existing=VMap.load(child)
            nodes=list(existing.iter_nodes())
            if marker not in selection_sets(existing) or not nodes or any(
                    n.type!='CMapMesh' or n['meshData']['materials']!=[banks.CLIP] for n in nodes):
                raise ValueError('Clip filename already used by another asset. No changes made.')
            link=cls(p,stamp,original,snapshot(entries,nodes),True,not placed)
            if digest(p)!=stamp:raise ValueError('Map changed while loading. Retry.')
            if placed:link.update(True)
            return link
        data=clip_bytes(clips,marker)
        from cs2map import dmx
        preview=snapshot(entries,list(VMap(dmx.loads(data)).iter_nodes()))
        if digest(p)!=stamp:raise ValueError('Map changed while loading. Retry.')
        child.parent.mkdir(exist_ok=True,parents=True)
        write_new(child,data)
        return cls(p,stamp,hashlib.sha256(data).hexdigest(),preview,True,not placed)

    @classmethod
    def open(cls,p):
        child=sidecar(p)
        if not (p.parent.name=='maps' or (p.parent.name=='surfstudio' and p.parent.parent.name=='prefabs')) or child.is_symlink():
            raise ValueError('Only use the generated pair in maps/prefabs/surfstudio')
        if p.parent.name=='maps' and not p.with_suffix('.surf.json').exists():
            if not child.exists():raise ValueError('Choose Edit / clip existing, then Link current map first.')
            return cls.current(p)
        stamp=digest(p)
        entries=validate_link(p,VMap.load(p))
        old=list(VMap.load(child).iter_nodes())
        if not old or any(n.type!='CMapMesh' or n['meshData']['materials']!=[banks.CLIP] for n in old):
            raise ValueError('Sidecar contains non-clip content. Create another linked copy.')
        if digest(p)!=stamp:raise ValueError('Map changed while loading. Please retry.')
        return cls(p,stamp,digest(child),snapshot(entries,old))
    def update(self,force=False):
        src=self.path
        child=sidecar(src)
        stamp=digest(src)
        if not force and stamp==self.previous:return None
        doc=VMap.load(src)
        if self.direct:
            if not check_prefab(src,doc,self.waiting):
                self.previous=stamp
                return None
            entries,clips,count=current_ramps(doc)
            notes=[f'{count} linked bank(s)']
            data=clip_bytes(clips,direct_marker(src))
        else:
            entries=validate_link(src,doc)
            clips,notes=collision(entries,list(entries))
            data=clip_bytes(clips)
        from cs2map import dmx
        parsed=list(VMap(dmx.loads(data)).iter_nodes())
        preview=snapshot(entries,parsed)
        if stamp!=digest(src) or digest(child)!=self.generated:
            raise ValueError('Files changed during the edit. Watch paused to preserve your edits.')
        backup=child.parent/'surf_backups'/(child.name+'.'+self.generated[:12]+'.bak')
        backup.parent.mkdir(exist_ok=True)
        if not backup.exists():write_new(backup,child.read_bytes())
        with tempfile.NamedTemporaryFile(dir=child.parent,delete=False,suffix='.tmp') as f:
            tmp=Path(f.name)
            f.write(data)
        try:
            if digest(child)!=self.generated:raise ValueError('Clip file changed. Watch paused.')
            os.replace(tmp,child)
        finally:tmp.unlink(missing_ok=True)
        self.preview=preview
        self.waiting=False
        self.previous=stamp
        self.generated=hashlib.sha256(data).hexdigest()
        return f'Updated {len(clips)} clip meshes • '+notes[0]

def snapshot(entries,nodes):
    """Use actual visual polygons and serialized clips, even for irregular banks."""
    import ramps
    import numpy as np
    visuals=[f for fs in entries.values() for f in fs]
    clips=[f for n in nodes for f in ramps.faces(n)]
    tops=[f for f in visuals if f.ride]
    angles=[f.slope for f in tops]
    points=np.vstack([f.p for f in tops])
    if not clips or not all(f.clip for f in clips):
        raise ValueError('Generated file failed clip verification')
    label='face' if len(tops)==1 else 'faces'
    return visuals,clips,(f'{len(tops)} riding {label}   /   {min(angles):.3f}–{max(angles):.3f}°   /   '
                         f'{np.ptp(points[:,2]):.2f} HU vertical span')


def open_in_hammer(path,addon):
    # Only an addon-relative map path can be sent. A busy VConsole stays connected.
    rel=path.resolve().relative_to((banks.ADDONS/addon).resolve()).as_posix()
    if not path.is_file() or not re.fullmatch(r'maps/[a-zA-Z0-9_/.-]+\.vmap',rel):
        raise ValueError('Choose a VMAP in the active addon with a simple filename')
    payload=('open_asset '+rel).encode('ascii')+bytes(1)
    with socket.create_connection(('127.0.0.1',29000),timeout=1) as conn:
        conn.sendall(b'CMND'+struct.pack('>IHH',0x00D40000,12+len(payload),0)+payload)
        conn.settimeout(.25)
        end=time.monotonic()+4
        buf=b''
        while time.monotonic()<end:
            try:chunk=conn.recv(65536)
            except socket.timeout:continue
            if not chunk:break
            buf=(buf+chunk)[-200000:]
            text=buf.lower().replace(b'\\',b'/')
            if b'completed loading file:' in text and rel.lower().encode() in text.split(b'completed loading file:')[-1]:
                return 'Hammer loaded '+path.name
    return 'Load not confirmed. Check the active addon, open dialogs or VConsole. File saved at '+str(path)
def bounds(fs):
    import numpy as np
    points=np.vstack([f.p for f in fs])
    return points.min(axis=0),points.max(axis=0)

def old_clips(v,entries,ids):
    from ramps import faces
    import numpy as np
    lo,hi=bounds([f for i in ids for f in entries[i]])
    result=[]
    for n in v.world['children']:
        if n.type!='CMapMesh' or n.get('editorOnly') or n.get('physicsType')=='none': continue
        if not n['meshData']['materials'] or not all(Path(x).stem in ('toolsplayerclip','toolsclip') for x in n['meshData']['materials']):continue
        try:a,b=bounds(list(faces(n)))
        except (ValueError,StopIteration,KeyError,IndexError): continue
        if np.all(b>=lo-.1) and np.all(a<=hi+.1):result.append(n['nodeID'])
    return result

def example(folder):
    from cs2map.mesh import wedge,box
    doc=VMap.from_template(banks.CS,'empty')
    bank=doc.attach(doc.new_mesh(wedge((0,-128,0),(1536,128,1024/3),'-y',banks.GRID)))
    doc.attach(doc.new_mesh(box((-256,-256,-128),(-32,256,-64),banks.GRID)))
    add_set(doc,'SurfStudio',[bank])
    output=fresh(folder,'ss_example')
    write_new(output,doc.to_bytes())
    return output


def full_copy(v,ids,folder,name,disable):
    """Produce a separate level. Replaced clips are retained as editor-only objects."""
    import json
    from cs2map import dmx
    dest=VMap(dmx.loads(dmx.dumps(v.doc)))
    entries=scan(dest,set(ids))[0]
    clips,_=collision(entries,ids)
    possible=set(old_clips(dest,entries,ids))
    if not set(disable)<=possible:raise ValueError('Only listed clip meshes can be retired')
    for i in disable:
        n=dest.node(i)
        n.set('editorOnly','bool',True)
        n.set('force_hidden','bool',True)
        n.set('physicsType','string','none')
    references=[]
    for i in ids:
        node=dest.node(i)
        node.set('physicsType','string','none')
        references.append(str(node['referenceID']))
    if len(set(references))!=len(ids):raise ValueError('Ambiguous mesh references')
    add_set(dest,'SurfStudio linked ramp',[dest.node(i) for i in ids])
    path=fresh(folder,name)
    child=sidecar(path)
    child.parent.mkdir(parents=True,exist_ok=True)
    attach_reference(dest,'maps/prefabs/surfstudio/'+child.name)
    # Preserve prefix resources from the original level, including models,
    # scripts and nested prefabs that are outside the mesh serializer.
    for header in dest.doc.prefix:
        if 'map_asset_references' in header:
            old=list(header['map_asset_references'].value)
            collected=dest.asset_references()
            header['map_asset_references'].value=sorted(set(old+collected+['maps/prefabs/surfstudio/'+child.name]))
            break
    data=dmx.dumps(dest.doc)
    dmx.loads(data)
    write_new(child,clip_bytes(clips))
    write_new(path.with_suffix('.surf.json'),json.dumps({'visuals':references,'disabled':list(disable)},indent=2).encode())
    write_new(path,data)
    return path
