# SPDX-License-Identifier: GPL-3.0-only
import unittest,tempfile
from dataclasses import replace
import banks
from banks import *

class Geometry(unittest.TestCase):
    def test_library(self):
        for key,b in PRESETS.items():
            rows,g,spans=b.geometry()
            self.assertTrue(np.all(np.diff(rows[:,:,2],axis=0)<=1e-6))
            self.assertAlmostEqual(rows[0,:,2].mean()-rows[-1,:,2].mean(),b.drop,places=5)
            for i,d in enumerate(g):
                panel=rows[i:i+2].reshape(-1,3)-rows[i,0]
                self.assertLess(max(abs(panel[:,2]-panel[:,:2]@d)),1e-5)
            nodes=list(make(b).iter_nodes())
            self.assertEqual(nodes[0]['physicsType'],'none')
            self.assertTrue(all(n['physicsType'] in ('mesh','convex_multi') for n in nodes[1:]))
    def test_angles(self):
        for turn in ('Right','Left'):
            for high in ('Right','Left'):
                for angle in (46,53.13,65,75):
                    b=Bank('Curve',angle=angle,turn=turn,high=high,drop=230)
                    rows,g,s=b.geometry()
                    self.assertTrue(np.allclose(np.linalg.norm(g,axis=1)**2,math.tan(math.radians(angle))**2+(230/s.sum())**2))
                    self.assertTrue(make(b).to_bytes())
    def test_invalid(self):
        for b in [Bank(run=0),Bank(angle=float('nan')),Bank('Curve',steps=0),Bank('Spiral',drop=0),Bank(material='../bad.vmat'),Bank(drop=9999)]:
            self.assertRaises(ValueError,b.geometry)
    def test_export(self):
        with tempfile.TemporaryDirectory() as tmp:
            orig=banks.ROOT
            banks.ROOT=Path(tmp)
            self.addCleanup(setattr,banks,'ROOT',orig)
            first=save(Bank(),Path(tmp),'test')
            raw=first.read_bytes()
            second=save(Bank(drop=10),Path(tmp),'test')
            self.assertNotEqual(first,second)
            rows,skip=inspect_file(first)
            self.assertEqual(skip,0)
            self.assertAlmostEqual(rows[0][2],53.13,places=3)
            self.assertEqual(first.read_bytes(),raw)
            self.assertRaises(ValueError,save,Bank(),Path(tmp),'../escape')
    def test_editor(self):
        from editor import Editor
        app=Editor()
        app.withdraw()
        try:
            for b in PRESETS.values():
                app.load(b)
                for mode in [True,False]:
                    app.clips.set(mode)
                    app.redraw()
                    self.assertTrue(app.cv.find_all())
                    self.assertIn('HU path',app.stats['text'])
            app.fields['angle'].set('invalid')
            app.redraw()
            self.assertEqual(app.export['state'],'disabled')
        finally: app.destroy()
if __name__=='__main__':unittest.main()
