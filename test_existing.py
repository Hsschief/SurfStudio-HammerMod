# SPDX-License-Identifier: GPL-3.0-only
import unittest, tempfile
from pathlib import Path
import numpy as np
import banks, bridge, ramps
from banks import Bank,PRESETS,make,VMap,Mesh,GRID
from cs2map.mesh import wedge,box

class Existing(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.maps=Path(tmp.name)/'maps'
        self.out=self.maps/'prefabs/surfstudio'
        self.src=make(Bank())
        self.ids=list(ramps.scan(self.src)[0])
    def test_profiles(self):
        for name,b in PRESETS.items():
            v=make(b)
            entries=ramps.scan(v)[0]
            ids=list(entries)
            parts,rows,_=ramps.analyze(entries,ids)
            model,center,rot=ramps.fit(rows,parts[0].material)
            self.assertAlmostEqual(model.angle,b.angle,places=3)
            copy=bridge.export(v,ids,self.out,name,'combined')
            new=VMap.load(copy)
            self.assertEqual(len(list(v.iter_nodes())),len(list(new.iter_nodes())))
            for a,c in zip(v.iter_nodes(),new.iter_nodes()):
                self.assertEqual(a['physicsType'],c['physicsType'])
            def uv(d):
                md=next(d.iter_nodes())['meshData']
                return md['faceVertexData']['streams'][0]['data']
            np.testing.assert_array_equal(np.float32(uv(v)),np.float32(uv(new)))
            self.assertEqual(len(ramps.selection_sets(new)['SurfStudio']),1)
    def test_context_copy_and_watch(self):
        other=self.src.new_entity('info_player_terrorist',origin=(500.,400.,0.))
        self.src.attach(other)
        n=self.src.node(self.ids[0])
        n['physicsType']='default'
        original=self.src.to_bytes()
        entries=ramps.scan(self.src)[0]
        old=bridge.old_clips(self.src,entries,self.ids)
        self.assertEqual(len(old),2)
        path=bridge.full_copy(self.src,self.ids,self.maps,'scene',old)
        self.assertEqual(original,self.src.to_bytes())
        link=bridge.Link.open(path)
        self.assertIsNone(link.update())
        v=VMap.load(path)
        self.assertEqual(ramps.selection_sets(v)['SurfStudio linked ramp'],self.ids)
        self.assertEqual(v.node(other['nodeID'])['origin'],other['origin'])
        self.assertTrue(all(v.node(i)['editorOnly'] for i in old))
        obj=v.node(self.ids[0])
        self.assertEqual(obj['physicsType'],'none')
        obj['origin']=tuple(np.array(obj['origin'])+[100,0,32])
        path.write_bytes(v.to_bytes())
        self.assertIn('Updated',link.update())
        sub=VMap.load(bridge.sidecar(path))
        f=next(ramps.faces(list(sub.iter_nodes())[-1]))
        self.assertAlmostEqual(f.p[:,0].min(),100,places=3)
        self.assertAlmostEqual(f.p[:,2].mean(),32,places=3)
        with self.assertRaises(ValueError):bridge.full_copy(self.src,self.ids,self.maps,'bad',self.ids)
    def test_external_changes(self):
        p=bridge.export(self.src,self.ids,self.out,'copy','linked')
        link=bridge.Link.open(p)
        child=bridge.sidecar(p)
        child.write_bytes(b'edited elsewhere')
        with self.assertRaises(ValueError):link.update(True)
        self.assertEqual(child.read_bytes(),b'edited elsewhere')
    def test_bad_visual(self):
        p=bridge.export(self.src,self.ids,self.out,'test','linked')
        link=bridge.Link.open(p)
        child=bridge.sidecar(p)
        before=child.read_bytes()
        v=VMap.load(p)
        next(v.iter_nodes())['physicsType']='default'
        p.write_bytes(v.to_bytes())
        with self.assertRaises(ValueError):link.update()
        self.assertEqual(before,child.read_bytes())
    def test_rotated_and_scaled(self):
        n=self.src.node(self.ids[0])
        n['angles']=(0.,27.,0.)
        n['scales']=(1.5,1.,1.)
        e=ramps.scan(self.src)[0]
        parts,rows,_=ramps.analyze(e,self.ids)
        b,origin,rot=ramps.fit(rows,GRID)
        self.assertAlmostEqual(b.length,2304,places=3)
        edited=ramps.anchored(b,(origin,rot))
        e=ramps.scan(edited)[0]
        self.assertTrue(np.allclose(rows,ramps.analyze(e,list(e))[1],atol=.001))
    def test_wedge(self):
        v=VMap.from_template(banks.CS,'empty')
        v.attach(v.new_mesh(wedge((0,0,0),(512,192,256),'+y',GRID)))
        e=ramps.scan(v)[0]
        clips,notes=ramps.collision(e,list(e))
        self.assertEqual(len(clips),2)
        self.assertEqual(len(clips[-1][0].faces),6)
        self.assertGreater(len(bridge.clip_bytes(clips)),1000)
    def test_split_and_gap(self):
        def entry(x,z=0):
            m=Mesh()
            m.face([(x,0,z),(x+500,0,z),(x+500,192,256+z),(x,192,256+z)])
            return list(ramps.faces(self.src.new_mesh(m)))
        e={1:entry(0),2:entry(500)}
        self.assertEqual(len(ramps.collision(e,[1,2])[0]),1)
        for x,z in [(501,0),(500,1)]:
            e[2]=entry(x,z)
            with self.assertRaisesRegex(ValueError,'Near seam'):ramps.collision(e,[1,2])
    def test_set_roundtrip(self):
        ramps.add_set(self.src,'SurfStudio',[self.src.node(self.ids[0])])
        path=self.maps/'inspect.vmap'
        self.maps.mkdir()
        path.write_bytes(self.src.to_bytes())
        self.assertEqual(ramps.selection_sets(VMap.load(path))['SurfStudio'],self.ids)
    def test_versioning(self):
        a,b=[bridge.export(self.src,self.ids,self.out,'ss_bank','only') for _ in range(2)]
        self.assertNotEqual(a,b)
        with self.assertRaises(ValueError):bridge.export(self.src,self.ids,self.out,'../test','only')

if __name__=='__main__':unittest.main()
