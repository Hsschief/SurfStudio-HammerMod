# SPDX-License-Identifier: GPL-3.0-only
"""The portable tests run without Steam or a game installation."""
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import numpy as np
import banks
import installation
import ramps


class Portable(unittest.TestCase):
    def test_secondary_library(self):
        with tempfile.TemporaryDirectory() as tmp:
            steam = Path(tmp) / 'Steam'
            extra = Path(tmp) / 'Other games'
            (steam / 'steamapps').mkdir(parents=True)
            vdf = steam / 'steamapps/libraryfolders.vdf'
            root = extra / 'steamapps/common' / installation.GAME
            template = root / installation.TEMPLATE
            template.parent.mkdir(parents=True)
            template.touch()
            for key in ['1', 'path']:
                value = str(extra).replace('\\', '\\\\')
                vdf.write_text(f'\t"{key}"  "{value}"', encoding='utf-8-sig')
                self.assertEqual(installation.discover([steam]), root)
            with self.assertRaisesRegex(ValueError, 'Create an addon'):
                installation.configure(root)
            (root / 'content/csgo_addons/test').mkdir(parents=True)
            with patch.object(banks, 'CS'), patch.object(banks, 'ADDONS'):
                installation.configure(root)
                self.assertEqual(banks.ADDONS, root / 'content/csgo_addons')
            config = steam / 'prefs/settings.json'
            installation.remember(root, 'test', config)
            self.assertEqual(installation.read_settings(config), (root, 'test'))
            config.write_text('{')
            self.assertEqual(installation.read_settings(config), (None, ''))

    def test_split_join(self):
        def face(i, x, y, dx, dy):
            p = [(a, b, b*4/3) for a,b in [
                (x,y), (x+dx,y), (x+dx,y+dy), (x,y+dy)]]
            return ramps.Face(i, 0, np.array(p), banks.GRID)
        entries = {1:[face(1,0,0,512,192)], 2:[face(2,512,0,512,96)],
                   3:[face(3,512,96,512,96)]}
        clips, _ = ramps.collision(entries, list(entries))
        self.assertEqual(len(clips), 1)
        self.assertEqual(len(clips[0][0].faces), 6)
        entries[3][0].p[:,2] += 1
        with self.assertRaises(ValueError):
            ramps.collision(entries, list(entries))

    def test_outside_mirror(self):
        for high in ('Left', 'Right'):
            for drop in (0, 150):
                bank = banks.Bank('Curve', high=high, turn=high, drop=drop)
                rows, g, _ = bank.geometry()
                cap = list(banks.meshes(bank))[-1][0]
                top = np.array(cap.positions)[cap.faces[0].verts]
                extension = np.linalg.norm(top[[1,2]]-rows[-1], axis=1)
                low = np.argmin(rows[-1,:,2])
                self.assertAlmostEqual(extension[low], 32, places=3)
                self.assertAlmostEqual(extension[1-low], 20, places=3)
                local = top - rows[-1,0]
                np.testing.assert_allclose(local[:,2], local[:,:2] @ g[-1], atol=.001)

    def test_short_outside(self):
        rows,g,_ = banks.PRESETS['outside_45'].geometry()
        rows[1] = rows[0] + .01*(rows[1]-rows[0])
        with self.assertRaisesRegex(ValueError,'short edge'):
            list(banks.outside_clips(rows,g[-1]))

    def test_setup_flow(self):
        import tkinter as tk
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            template = root / installation.TEMPLATE
            template.parent.mkdir(parents=True)
            template.touch()
            (root/'content/csgo_addons/my_map').mkdir(parents=True)
            app = tk.Tk()
            app.withdraw()
            try:
                def accept():
                    dialog = next(w for w in app.winfo_children() if isinstance(w,tk.Toplevel))
                    next(w for w in dialog.winfo_children() if w.winfo_class() == 'TButton'
                         and w.cget('text') == 'Use this addon').invoke()
                with patch.object(installation,'read_settings',return_value=(None,'')), \
                     patch.dict('os.environ',CS2_ROOT=str(root)), \
                     patch.object(installation,'remember') as remember, \
                     patch.object(banks,'CS'),patch.object(banks,'ADDONS'):
                    app.after(100,accept)
                    app.after(3000,app.destroy)
                    self.assertEqual(installation.setup(app),'my_map')
                    remember.assert_called_once_with(root.resolve(),'my_map')
            finally:
                try:app.destroy()
                except tk.TclError:pass
