# SPDX-License-Identifier: GPL-3.0-only
import installation
import banks
from banks import *
from existing import Session
import tkinter as tk
from tkinter import ttk, filedialog

BG='#10171e'
CARD='#19232d'
TEXT='#eef3f5'
MUTED='#a4b6c4'
ACCENT='#70ebbf'
WARN='#ffb886'

class Editor(tk.Tk):
    def __init__(self,addon=None):
        super().__init__()
        self.title('SurfStudio-HammerMod 2.1.0 Beta 2   /   CS2 ramp editor')
        self.geometry(f'1100x{min(820,max(680,self.winfo_screenheight()-90))}')
        self.minsize(990,675)
        self.configure(bg=BG)
        self.option_add('*Font','{Segoe UI} 10')
        self.option_add('*TCombobox*Listbox.background',CARD)
        self.option_add('*TCombobox*Listbox.foreground',TEXT)
        style=ttk.Style(self)
        style.theme_use('clam')
        style.configure('TCombobox',fieldbackground=CARD,foreground=TEXT,background=CARD,
                        arrowcolor=ACCENT,bordercolor='#34424e',padding=3)
        style.map('TCombobox',fieldbackground=[('readonly',CARD)],foreground=[('readonly',TEXT)])
        self.yaw,self.pitch=-.65,.68
        self.fields={}
        self.inputs={}
        self.pending=None
        self.link_view=False
        self.reopen=tk.BooleanVar()
        self.clips=tk.BooleanVar()
        self.top=tk.BooleanVar()
        left=tk.Frame(self,bg=BG,padx=16,pady=8)
        left.pack(side='left',fill='y')
        right=tk.Frame(self,bg=BG,padx=14,pady=16)
        right.pack(side='right',fill='both',expand=True)
        def label(box,s,fg=TEXT,size=10):
            return tk.Label(box,text=s,bg=BG,fg=fg,font=('Segoe UI',size,'bold' if size!=10 else 'normal'))
        def button(box,s,cmd,primary=False):
            return tk.Button(box,text=s,command=cmd,bg=ACCENT if primary else CARD,fg=BG if primary else TEXT,
                             relief='flat',cursor='hand2',padx=12,pady=6,activebackground='#a0f2d6')
        label(left,'SurfStudio-HammerMod',ACCENT,15).grid(row=0,column=0,columnspan=2,sticky='w',pady=(0,12))
        self.preset=ttk.Combobox(left,values=[k for k in PRESETS if k!='outside_45']+['outside_45 (test)'],state='readonly',width=14)
        self.preset.grid(row=1,column=0,sticky='ew')
        self.preset.bind('<<ComboboxSelected>>',lambda e:self.load(PRESETS[self.preset.get().split()[0]]))
        button(left,'Load recipe…',self.recipe).grid(row=1,column=1,sticky='ew',padx=(8,0))
        self.preset.set('straight')
        options={'profile':['Straight','Curve','Spiral'],'high':['Right','Left'],'turn':['Left','Right']}
        names={'profile':'Profile','high':'High edge','angle':'Bank angle  °','run':'Horizontal run','length':'Length','drop':'Total drop','turn':'Turn','radius':'Radius','sweep':'Sweep  °','steps':'Divisions','lead':'Entry / exit'}
        for i,(key,title) in enumerate(names.items(),2):
            label(left,title,MUTED).grid(row=i,column=0,sticky='w',pady=2)
            var=self.fields[key]=tk.StringVar()
            inp=ttk.Combobox(left,values=options[key],state='readonly',textvariable=var,width=14) if key in options else self.entry(left,var)
            inp.grid(row=i,column=1,padx=(8,0),pady=2,sticky='ew',ipady=1)
            self.inputs[key]=inp
        for i,(key,title) in enumerate([('material','Surface material'),('name','Prefab filename')]):
            label(left,title,MUTED).grid(row=14+2*i,column=0,columnspan=2,sticky='w',pady=(7,1))
            self.fields[key]=tk.StringVar()
            self.entry(left,self.fields[key]).grid(row=15+2*i,column=0,columnspan=2,sticky='ew',ipady=4)
        self.fields['name'].set('hb_custom')
        addons=sorted(p.name for p in ADDONS.iterdir() if p.is_dir())
        self.addon=tk.StringVar(value=addon or (addons or [''])[0])
        label(left,'Target addon',MUTED).grid(row=18,column=0,sticky='w',pady=9)
        self.addon_box=ttk.Combobox(left,textvariable=self.addon,values=addons,width=14,state='readonly')
        self.addon_box.bind('<<ComboboxSelected>>',self.change_addon)
        self.addon_box.grid(row=18,column=1,sticky='ew',padx=(8,0))
        self.export=button(left,'Create Hammer prefab',self.write,True)
        self.export.grid(row=19,column=0,columnspan=2,sticky='ew',pady=5)
        bar=tk.Frame(right,bg=BG)
        bar.pack(fill='x',pady=(5,12))
        self.mode=button(bar,'Generator',lambda:self.show_link(not self.link_view))
        self.mode.pack(side='left')
        button(bar,'Setup',self.setup).pack(side='left',padx=4)
        button(bar,'About',self.about).pack(side='left')
        button(bar,'Reset view',self.reset).pack(side='right')
        for text,v in [('Keep on top',self.top),('Clips',self.clips)]:
            tk.Checkbutton(bar,text=text,variable=v,bg=BG,fg=TEXT,selectcolor=CARD,activebackground=BG,activeforeground=TEXT,
                command=lambda:(self.attributes('-topmost',self.top.get()),self.redraw())).pack(side='right',padx=6)
        self.cv=tk.Canvas(right,bg=CARD,highlightthickness=0,width=460,height=170)
        self.cv.pack(fill='both',expand=True)
        self.cv.bind('<Button-1>',lambda e:setattr(self,'drag',(e.x,e.y)))
        self.cv.bind('<B1-Motion>',self.orbit)
        self.cv.bind('<Configure>',self.schedule)
        self.stats=label(right,'',ACCENT,11)
        self.stats.pack(anchor='w',pady=(10,4))
        self.note=label(right,'',MUTED)
        self.note.config(justify='left',wraplength=640,anchor='nw',height=3)
        self.note.pack(anchor='w',fill='x')
        self.result=label(right,'',TEXT)
        self.result.config(justify='left',wraplength=515,anchor='nw',height=3)
        self.result.pack(fill='x')
        actions=tk.Frame(right,bg=BG)
        actions.pack(fill='x')
        button(actions,'Edit / clip existing…',lambda:self.session.browse()).pack(side='left')
        self.session=Session(self,actions)
        tk.Checkbutton(right,text='Request Open in Hammer after each rebuild (may switch tabs)',variable=self.reopen,
            bg=BG,fg=MUTED,selectcolor=CARD,activebackground=BG,activeforeground=TEXT).pack(anchor='w')
        self.pose=button(right,'Local coordinates   /   +X entry',self.session.reset_anchor)
        self.pose.pack(fill='x',pady=3)
        tk.Label(right,bg=BG,fg=MUTED,textvariable=self.session.status,wraplength=620,justify='left').pack(anchor='w')
        shortcuts=tk.Frame(right,bg=BG)
        shortcuts.pack(fill='x',pady=4)
        button(shortcuts,'Inspect individual face angles…',self.inspect).pack(side='left')
        button(shortcuts,'Create example',self.session.example).pack(side='left',padx=5)
        button(shortcuts,'Latest saved VMAP',self.session.latest).pack(side='right')
        button(actions,'Export to folder...',lambda:self.write(True)).pack(side='right')
        self.inputs['profile'].bind('<<ComboboxSelected>>',self.profile_changed)
        for v in self.fields.values(): v.trace_add('write',self.schedule)
        self.load(PRESETS['straight'])
    def destroy(self):
        for task in self.tk.splitlist(self.tk.call('after','info')):
            self.after_cancel(task)
        super().destroy()
    def about(self):
        from tkinter import messagebox
        messagebox.showinfo('About SurfStudio-HammerMod',
            'SurfStudio-HammerMod 2.1.0 Beta 2\n© 2026 SurfStudio contributors\n\n'
            'Free software under GNU GPL version 3 only. You may modify and redistribute it under those terms. '
            'Provided without warranty. See LICENSE and the licenses folder alongside the app.\n\n'
            'Independent tool for CS2 Hammer. No affiliation with Valve.',parent=self)
    def setup(self):
        global ADDONS
        if self.session.link:
            self.session.report('Pause the current link before changing installations.',True)
            return
        if any(isinstance(w,tk.Toplevel) for w in self.winfo_children()):
            self.session.report('Close the inspector before changing installations.',True)
            return
        addon=installation.setup(self)
        if addon:
            ADDONS=banks.ADDONS
            self.addon_box.config(values=installation.addons(banks.CS))
            self.addon.set(addon)
            self.change_addon()
    def change_addon(self,event=None):
        if self.session.link:self.session.stop('Addon changed. Resume a link in this addon.')
        self.session.last=None
        self.session.open_btn.config(state='disabled')
        try:installation.remember(banks.CS,self.addon.get())
        except OSError as e:self.session.report(str(e),True)
    def show_link(self,enabled):
        self.link_view=bool(enabled and self.session.link)
        self.pose.config(state='disabled' if self.link_view else 'normal')
        self.mode.config(text='Show generator' if self.link_view else 'Show linked save' if self.session.link else 'Generator',
                         state='normal' if self.session.link else 'disabled')
        for widget in self.export.master.winfo_children():
            if isinstance(widget,(tk.Entry,ttk.Combobox,tk.Button)):
                widget.config(state='disabled' if self.link_view else 'readonly' if isinstance(widget,ttk.Combobox) else 'normal')
        self.redraw()
    def profile_changed(self,event):
        mode=self.fields['profile'].get()
        if mode=='Spiral':
            for k,v in [('sweep',360),('steps',48),('drop',1152)]:self.fields[k].set(v)
        if mode=='Curve':
            for k,v in [('sweep',90),('steps',12),('drop',0)]:self.fields[k].set(v)
        if mode=='Straight':self.fields['drop'].set(0)
        self.preset.set('Custom')
    def entry(self,box,v):
        return tk.Entry(box,textvariable=v,bg=CARD,fg=TEXT,insertbackground=ACCENT,relief='flat',
                        disabledbackground=BG,disabledforeground='#4b5c68',width=16)
    def schedule(self,*args):
        if self.pending: self.after_cancel(self.pending)
        self.pending=self.after(45,self.redraw)
    def load(self,b):
        self.show_link(False)
        self.session.reset_anchor()
        for key,value in asdict(b).items(): self.fields[key].set(value)
        self.reset()
    def recipe(self):
        path=filedialog.askopenfilename(initialdir=ROOT/'recipes',filetypes=[('Ramp recipe','*.json')])
        if path:
            try:
                payload=json.loads(Path(path).read_text())
                pose=payload.pop('_pose',None)
                self.load(Bank(**payload))
                if pose is not None:
                    origin,rotation=[np.asarray(x,dtype=float) for x in pose]
                    if origin.shape!=(3,) or rotation.shape!=(3,3) or not np.isfinite(origin).all() or not np.allclose(rotation.T@rotation,np.eye(3)) or not np.allclose(rotation[2],[0,0,1]) or np.linalg.det(rotation)<0:
                        raise ValueError('Incorrect recipe pose')
                    self.session.anchor=(origin,rotation)
                    self.pose.config(text='Source position retained    /    Reset to local')
            except Exception as e:self.result.config(text=str(e),fg=WARN)
    def reset(self):
        self.pitch,self.yaw=.68,-.65
        self.redraw()
    def orbit(self,e):
        x,y=self.drag
        self.yaw+=(e.x-x)*.009
        self.pitch=min(1.565,max(.04,self.pitch+(e.y-y)*.008))
        self.drag=e.x,e.y
        self.redraw()
    def bank(self):
        values={}
        arc=self.fields['profile'].get()!='Straight'
        for k,default in asdict(Bank()).items():
            active=arc if k in ('sweep','radius','turn','steps','lead') else not arc if k=='length' else True
            if k in self.inputs:
                combo=isinstance(self.inputs[k],ttk.Combobox)
                self.inputs[k].config(state=('readonly' if combo else 'normal') if active else 'disabled')
            if not active:continue
            raw=self.fields[k].get().strip()
            try:values[k]=str(raw) if isinstance(default,str) else int(raw) if k=='steps' else float(raw)
            except ValueError:raise ValueError('Check the '+k+' field')
        return Bank(**values)
    def redraw(self,*args):
        c=self.cv
        c.delete('all')
        if self.link_view:
            self.draw_saved(c)
            return
        try:
            bank=self.bank()
            rows,g,spans=bank.geometry()
            meshes_now=list(meshes(bank))
        except (ValueError,OverflowError) as e:
            self.stats.config(text='Check dimensions',fg=WARN)
            self.note.config(text=str(e))
            self.export.config(state='disabled')
            return
        self.export.config(state='normal')
        w,h=c.winfo_width(),c.winfo_height()
        cy,sy=math.cos(self.yaw),math.sin(self.yaw)
        cp,sp=math.cos(self.pitch),math.sin(self.pitch)
        matrix=np.array([[cy,-sy,0],[-sy*sp,-cy*sp,-cp],[sy*cp,cy*cp,-sp]])
        points=rows.reshape(-1,3)@matrix.T
        center=(points.max(0)+points.min(0))/2
        scale=max(.01,min((w-110)/max(1,np.ptp(points[:,0])),(h-136)/max(1,np.ptp(points[:,1]))))
        def project(p):return (np.array(p)@matrix.T-center)*scale+[w/2,h/2,0]
        for x in range(0,w,28):c.create_line(x,0,x,h,fill='#1e2a36')
        for y in range(0,h,28):c.create_line(0,y,w,y,fill='#1e2a36')
        faces=[]
        for mesh,_ in (meshes_now[2:] if self.clips.get() else meshes_now[:1]):
            coords=project(mesh.positions)
            for face in mesh.faces:
                p=coords[face.verts]
                normal=mesh.normal(face)
                color=('#58c5a4' if self.clips.get() else '#4983a4') if normal[2]>.1 else '#254459'
                faces.append((p[:,2].mean(),p,color))
        for _,p,color in sorted(faces,key=lambda item:-item[0]):
            c.create_polygon(*p[:,:2].flatten(),fill=color,outline='#90bfce')
        for i,caption,color in [(0,'IN',ACCENT),(-1,'OUT',WARN)]:
            p=project(rows[i])
            c.create_line(*p[:,:2].flatten(),width=3,fill=color)
            x,y=p[:,:2].mean(0)
            c.create_text(x,y-15,text=caption,fill=color,font=('Segoe UI',10,'bold'))
        c.create_text(16,18,text='Drag to orbit   /   +X entry',fill=MUTED,anchor='w')
        c.create_text(16,h-18,text='Player clips' if self.clips.get() else 'Visible mesh',fill=MUTED,anchor='w')
        self.stats.config(text=f'{spans.sum():,.1f} HU path     /     {len(g)} planes     /     {np.ptp(rows[0,:,2]):.1f} HU rise',fg=ACCENT)
        self.note.config(fg=MUTED)
        self.note.config(text='Search the Hammer Asset Browser for the saved name. Keep prefab scale at 1. Change dimensions here and export a new version. Custom materials must already exist.')
        if bank.profile!='Straight' and bank.high==bank.turn:
            self.note.config(fg=WARN,text='Experimental outside bank. A high-line kick was measured on the 45 degrees preset. Its exit clip extends 20-32 HU beyond the visible edge. Test your lines in CS2.')
    def draw_saved(self,c):
        visual,clips,stats=self.session.link.preview
        w,h=c.winfo_width(),c.winfo_height()
        cy,sy=math.cos(self.yaw),math.sin(self.yaw)
        cp,sp=math.cos(self.pitch),math.sin(self.pitch)
        matrix=np.array([[cy,-sy,0],[-sy*sp,-cy*sp,-cp],[sy*cp,cy*cp,-sp]])
        points=np.vstack([f.p for f in visual+clips])@matrix.T
        center=(points.max(0)+points.min(0))/2
        scale=max(.001,min((w-64)/max(1,np.ptp(points[:,0])),(h-86)/max(1,np.ptp(points[:,1]))))
        for x in range(0,w,28):c.create_line(x,0,x,h,fill='#1e2a36')
        for y in range(0,h,28):c.create_line(0,y,w,y,fill='#1e2a36')
        polygons=[]
        for f in clips if self.clips.get() else visual:
            p=(f.p@matrix.T-center)*scale+[w/2,h/2,0]
            color=('#58c5a4' if self.clips.get() else '#4983a4') if f.n[2]>.1 else '#254459'
            polygons.append((p[:,2].mean(),p,color))
        for _,p,color in sorted(polygons,key=lambda item:-item[0]):
            c.create_polygon(*p[:,:2].flatten(),fill=color,outline='#90bfce')
        c.create_text(16,18,text=('AWAITING PREFAB' if self.session.link.waiting else 'LINKED SAVE')+'    /    '+self.session.link.path.name,fill=ACCENT,anchor='w')
        c.create_text(16,h-18,text='Player clips' if self.clips.get() else 'Saved visual mesh',fill=MUTED,anchor='w')
        self.stats.config(text=stats,fg=ACCENT)
        self.note.config(text='Edit the visible mesh in Hammer and save. Toggle Clips to check collision. The fields on the left belong to the separate generator.',fg=MUTED)
    def inspect(self):
        path=filedialog.askopenfilename(initialdir=ADDONS/self.addon.get()/'maps',filetypes=[('Hammer map','*.vmap')])
        if not path:return
        try:rows,skipped=inspect_file(path)
        except Exception as e:
            self.result.config(text=str(e),fg=WARN)
            return
        win=tk.Toplevel(self,bg=BG)
        win.title('Slope inspector   /   '+Path(path).name)
        win.geometry('780x440')
        columns=['Mesh ID','Face','Slope (deg)','Warp (HU)','Physics','Material']
        tree=ttk.Treeview(win,columns=columns,show='headings',selectmode='browse')
        for key,width in zip(columns,[70,55,100,90,115,230]):
            tree.heading(key,text=key)
            tree.column(key,width=width,minwidth=40)
        scrollbar=ttk.Scrollbar(win,orient='vertical',command=tree.yview)
        tree.configure(yscrollcommand=scrollbar.set)
        tree.tag_configure('warp',foreground='#b14119')
        for row in rows:
            tree.insert('','end',values=row,tags=('warp',) if row[3]>.02 else ())
        status=tk.Label(win,bg=BG,fg=TEXT,pady=8,text=f'{len(rows)} sloped faces. {skipped} skipped meshes or prefab references. Double-click a slope to use it.')
        status.pack(side='bottom',fill='x')
        scrollbar.pack(side='right',fill='y')
        tree.pack(expand=True,fill='both')
        def pick(event):
            item=tree.identify_row(event.y)
            if not item:return
            angle=float(tree.item(item,'values')[2])
            if not 46<=angle<=75:
                status.config(text='The generator accepts slopes from 46 to 75 degrees.',fg=WARN)
                return
            self.show_link(False)
            self.fields['angle'].set(angle)
            win.destroy()
        tree.bind('<Double-1>',pick)
    def write(self,choose=False):
        if self.link_view:
            self.session.report('Choose Show generator to export a recipe.',True)
            return
        try:
            if choose:
                path=filedialog.askdirectory()
                if not path:return
                folder=Path(path)
            else:
                addon=ADDONS/self.addon.get()
                if not self.addon.get() or not addon.is_dir():raise ValueError('Select an installed addon')
                folder=addon/'maps/prefabs/hammer_banks'
            file=save(self.bank(),folder,self.fields['name'].get().strip(),self.session.anchor)
            self.session.saved(file)
        except Exception as e:self.result.config(text=str(e),fg=WARN)

def main():
    global ADDONS
    import banks
    testing='--self-test' in sys.argv
    addon=installation.setup(testing=testing)
    if not addon:return
    ADDONS=banks.ADDONS
    app=Editor(addon)
    if '--self-test' in sys.argv:
        app.withdraw()
        import tempfile
        with tempfile.TemporaryDirectory() as temp:
            banks.ROOT=Path(temp)
            results=[]
            for name,b in PRESETS.items():
                app.load(b)
                app.update_idletasks()
                path=save(app.bank(),Path(temp),name)
                faces,skip=inspect_file(path)
                assert len(faces)>0 and not skip
                from existing import Source
                import bridge
                panel=Source(app.session,path)
                panel.withdraw()
                assert panel.fit and panel.ids()
                output=bridge.export(panel.doc,panel.ids(),Path(temp)/'maps/prefabs/surfstudio',name,'linked')
                watched=bridge.Link.open(output)
                assert watched.update(True)
                app.session.start(output)
                app.clips.set(True)
                app.redraw()
                assert app.link_view and 'vertical span' in app.stats['text']
                app.session.stop('Test complete')
                panel.edit()
                assert app.session.anchor is not None
                results.append([name,len(faces),app.stats['text'],output.name])
            demo=bridge.example(Path(temp)/'maps')
            doc=VMap.load(demo)
            import ramps
            ids=ramps.selection_sets(doc)['SurfStudio']
            linked=bridge.full_copy(doc,ids,demo.parent,'ss_link_test',[])
            app.session.start(linked)
            before=app.stats['text']
            changed=VMap.load(linked)
            changed.node(ids[0])['scales']=(1.,1.,1.1)
            linked.write_bytes(changed.to_bytes())
            app.session.laststat=None
            app.session.poll()
            app.session.pending=1
            app.session.poll()
            assert before!=app.stats['text'] and 'Updated' in app.session.status.get()
            results.append(['Saved wedge',before,app.stats['text']])
            app.session.stop('Test complete')
            doc.node(ids[0])['physicsType']='none'
            demo.write_bytes(doc.to_bytes())
            before=demo.read_bytes()
            app.session.start(demo,current=True)
            assert app.session.link.waiting and demo.read_bytes()==before
            ramps.attach_reference(doc,'maps/prefabs/surfstudio/'+bridge.sidecar(demo).name)
            demo.write_bytes(doc.to_bytes())
            before=demo.read_bytes()
            results.append(['Direct map',app.session.link.update()])
            assert not app.session.link.waiting and demo.read_bytes()==before
            (ROOT/'self-check.json').write_text(json.dumps(results,indent=2))
        app.destroy()
        return
    app.mainloop()
if __name__=='__main__':main()
