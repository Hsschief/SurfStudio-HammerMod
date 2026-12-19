# SPDX-License-Identifier: GPL-3.0-only
"""Integration for inspecting and clipping saved VMAP meshes."""
import queue, threading, time
import tkinter as tk
from tkinter import ttk, filedialog, simpledialog
from pathlib import Path
import numpy as np
import banks, bridge, ramps
BG='#10171e'
CARD='#19232d'
TEXT='#eef3f5'
MUTED='#a4b6c4'
ACCENT='#70ebbf'
WARN='#ffb886'

def button(frame,title,cmd,primary=False):
    return tk.Button(frame,text=title,command=cmd,bg=ACCENT if primary else CARD,
        fg=BG if primary else TEXT,relief='flat',cursor='hand2',padx=10,pady=6)

class Session:
    def __init__(self,app,bar):
        self.app=app
        self.last=None
        self.link=None
        self.anchor=None
        self.pending=0
        self.status=tk.StringVar(value='Open a saved mesh or a prefab source to edit an existing ramp.')
        self.messages=queue.Queue()
        self.watch_btn=button(bar,'Resume link…',self.resume)
        self.watch_btn.pack(side='left',padx=4)
        self.open_btn=button(bar,'Open in Hammer',self.open,True)
        self.open_btn.pack(side='left')
        self.open_btn.config(state='disabled')
        app.after(500,self.poll)
    def addon(self):
        s=self.app.addon.get()
        if not s or not (banks.ADDONS/s).is_dir():raise ValueError('Select a Workshop Tools addon')
        return banks.ADDONS/s
    def target(self):
        return self.addon()/'maps/prefabs/surfstudio'
    def saved(self,path):
        self.last=path
        self.open_btn.config(state='normal')
        self.report('Saved '+str(path))
    def report(self,text,bad=False):
        self.app.result.config(text=text,fg=WARN if bad else ACCENT)
    def open(self):
        if not self.last:return
        self.request_open(self.last)
    def request_open(self,path):
        self.report('Requesting '+path.name+' in the active Workshop Tools addon…')
        addon=self.app.addon.get()
        def worker():
            try:self.messages.put((bridge.open_in_hammer(path,addon),False))
            except Exception as exc:self.messages.put((str(exc)+'  Open the file manually in Hammer.',True))
        threading.Thread(target=worker,daemon=True).start()
    def resume(self):
        if self.link:
            self.stop('Clip updates paused. Resume the link to rebuild from the latest save.')
            return
        try:
            name=filedialog.askopenfilename(title='Select the linked visual VMAP, not the clips',initialdir=self.addon()/'maps',filetypes=[('Linked map or ramp','*.vmap')])
            if name:
                path=Path(name).resolve()
                if not path.is_relative_to((self.addon()/'maps').resolve()):
                    raise ValueError('Choose a linked file in the selected addon.')
                self.start(path,True)
        except Exception as e:self.report(str(e),True)
    def stop(self,msg):
        self.link=None
        self.app.show_link(False)
        self.app.reopen.set(False)
        self.watch_btn.config(text='Resume link…')
        self.status.set(msg)
    def start(self,path,force=False,current=False):
        link=bridge.Link.current(path) if current else bridge.Link.open(path)
        if force and not link.direct:link.update(True)
        self.link=link
        self.app.show_link(True)
        self.clipstat=bridge.sidecar(path).stat().st_mtime_ns
        self.laststat=path.stat().st_mtime_ns
        if bridge.digest(path)!=link.previous:self.laststat=None
        self.pending=0
        if link.direct:
            self.last=path
            self.open_btn.config(state='normal')
            self.report('Watching your saved map. Check for overlapping old collision before compiling.')
        else:self.saved(path)
        self.watch_btn.config(text='Pause link')
        if link.waiting:
            self.status.set('Waiting for '+bridge.sidecar(path).name+' in '+path.name)
            self.report('No ramp collision yet. Place '+bridge.sidecar(path).name+' once at (0, 0, 0), rotation 0, scale 1 in Hammer and save. Restore visual physics if cancelling.',True)
        else:self.status.set('Watching '+path.name+'   •   Edit the visible mesh in Hammer and save.')
    def poll(self):
        try:
            while not self.messages.empty():self.report(*self.messages.get())
            if self.link:
                path=self.link.path
                if bridge.sidecar(path).stat().st_mtime_ns!=self.clipstat:
                    if bridge.digest(bridge.sidecar(path))!=self.link.generated:
                        raise ValueError('Clip prefab edited externally. Inspect it before resuming.')
                    self.clipstat=bridge.sidecar(path).stat().st_mtime_ns
                stamp=path.stat().st_mtime_ns
                if self.laststat!=stamp:
                    self.laststat=stamp
                    self.pending=time.monotonic()+.6
                elif self.pending and time.monotonic()>=self.pending:
                    self.pending=0
                    text=self.link.update()
                    if text:
                        self.clipstat=bridge.sidecar(path).stat().st_mtime_ns
                        self.status.set('Watching '+path.name+'   •   '+time.strftime('%H:%M:%S')+'   •   '+text)
                        self.app.redraw()
                        self.report('Clips updated. If stale, save all changes before reloading in Hammer (Ctrl+Shift+F12).')
                        if self.app.reopen.get():
                            self.request_open(path)
        except Exception as exc:
            self.stop('Watch stopped. Last good clip file retained.')
            self.report(str(exc),True)
        self.app.after(300,self.poll)
    def browse(self,path=None):
        try:
            if path is None:
                path=filedialog.askopenfilename(initialdir=self.addon()/'maps',filetypes=[('Hammer map','*.vmap')])
            if path:Source(self,Path(path))
        except Exception as e:self.report(str(e),True)
    def example(self):
        try:
            path=bridge.example(self.addon()/'maps')
            self.saved(path)
            self.browse(path)
        except Exception as e:self.report(str(e),True)
    def latest(self):
        try:
            maps=self.addon()/'maps'
            candidates=(f for f in maps.rglob('*.vmap') if not f.stem.endswith('_clips') and 'autosave' not in f.name.lower())
            path=max(candidates,key=lambda f:f.stat().st_mtime_ns,default=None)
            if not path:raise ValueError('No saved maps in this addon')
            self.browse(path)
        except Exception as exc:self.report(str(exc),True)
    def reset_anchor(self):
        self.anchor=None
        self.app.pose.config(text='Local coordinates   /   +X entry')

class Source(tk.Toplevel):
    def __init__(self,session,path):
        doc=ramps.VMap.load(path)
        entries,refs,skip=ramps.scan(doc)
        super().__init__(session.app,bg=BG)
        self.title('SurfStudio   /   '+path.name)
        self.geometry('1040x670')
        self.minsize(870,580)
        self.transient(session.app)
        self.session,self.doc,self.entries,self.path=session,doc,entries,path
        self.stamp=path.stat().st_mtime_ns
        self.refs={}
        self.fit=None
        def label(text,color=TEXT):
            l=tk.Label(self,text=text,bg=BG,fg=color,anchor='w',justify='left',wraplength=930)
            l.pack(fill='x',padx=16,pady=5)
            return l
        label('EXISTING RAMPS    /    '+path.name,ACCENT)
        label('In Hammer, select the visible meshes, press Ctrl+R, name the set SurfStudio and save. Or Ctrl-click meshes below. Double-click a prefab to open its source.',MUTED)
        self.sets=ramps.selection_sets(doc)
        self.choose=ttk.Combobox(self,state='readonly',values=list(self.sets))
        self.choose.set('Hammer selection sets' if self.sets else 'No saved Hammer object sets')
        self.choose.pack(fill='x',padx=16,pady=5)
        self.choose.bind('<<ComboboxSelected>>',self.from_set)
        host=tk.Frame(self,bg=CARD)
        host.pack(fill='both',expand=True,padx=16,pady=6)
        cols=['Mesh ID','Riding faces','Inclination','Max warp','Physics','Material / prefab']
        self.tree=t=ttk.Treeview(host,columns=cols,show='headings',selectmode='extended',height=8)
        for k,w in zip(cols,[80,98,140,86,90,325]):
            t.heading(k,text=k)
            t.column(k,width=w,minwidth=50)
        scroll=ttk.Scrollbar(host,command=t.yview)
        scroll.pack(side='right',fill='y')
        t.config(yscrollcommand=scroll.set)
        t.pack(fill='both',expand=True)
        t.tag_configure('warn',foreground='#a03d18')
        for i,fs in entries.items():
            top=[f for f in fs if f.ride]
            warp=max(f.warp for f in top)
            angles=[f.slope for f in top]
            t.insert('','end',iid=str(i),values=(i,len(top),f'{min(angles):.2f}–{max(angles):.2f}°',f'{warp:.4f}',doc.node(i).get('physicsType','default'),Path(top[0].material).stem),tags=('warn',) if warp>.02 else ())
        for j,ref in enumerate(dict.fromkeys(refs)):
            if ref.endswith('_clips.vmap'):continue
            self.refs['r'+str(j)]=ref
            t.insert('','end',iid='r'+str(j),values=('Prefab','','','','',ref))
        self.details=label(f'{len(entries)} candidate meshes. {len(skip)} skipped. '+', '.join(skip[:2]),MUTED)
        self.details.config(height=3)
        label('Link current map reads all saved sets named SurfStudio, SurfStudio 1, SurfStudio 2, etc. Use one set per bank. Set visible mesh physics to None, save, then place one generated prefab per map.',MUTED)
        line=tk.Frame(self,bg=BG)
        line.pack(fill='x',padx=16,pady=5)
        self.name=tk.StringVar(value='ss_'+bridge.re.sub('[^a-z0-9_]','_',path.stem.lower().removeprefix('ss_')[:34])+'_edit')
        tk.Label(line,bg=BG,fg=MUTED,text='Output name').pack(side='left')
        tk.Entry(line,textvariable=self.name,bg=CARD,fg=TEXT,insertbackground=TEXT,relief='flat',width=30).pack(side='left',padx=8,ipady=5)
        button(line,'Reload source',self.reload).pack(side='right')
        self.reshape=button(line,'Reshape in editor',self.edit)
        self.reshape.pack(side='right',padx=6)
        row=tk.Frame(self,bg=BG)
        row.pack(fill='x',padx=16,pady=6)
        button(row,'Link current map',self.current,True).pack(side='left',padx=(0,6))
        self.outputs=[]
        for title,mode in [('Link ramp','linked'),('Link map copy','level'),('Save clipped copy','combined'),('Clips only','only')]:
            b=button(row,title,lambda m=mode:self.write(m))
            b.pack(side='left',padx=(0,6))
            self.outputs.append(b)
        self.launch=tk.BooleanVar(value=False)
        tk.Checkbutton(row,text='Open result in Hammer',variable=self.launch,bg=BG,fg=TEXT,selectcolor=CARD,activebackground=BG,activeforeground=TEXT).pack(side='right')
        label('Linked copy watches one saved visual VMAP and updates a separate clip prefab. Keep its transform at identity. Clips only requires disabling visual collision yourself.',MUTED)
        t.bind('<<TreeviewSelect>>',self.inspect)
        t.bind('<Double-1>',self.reference)
        default=next((s for s in self.sets if s.casefold()=='surfstudio'),None)
        if default:
            self.choose.set(default)
            self.from_set()
        elif entries:t.selection_set(str(next(iter(entries))))
        self.inspect()
    def from_set(self,event=None):
        nodes=self.sets[self.choose.get()]
        ids=[str(x) for x in dict.fromkeys(nodes) if x in self.entries]
        self.tree.selection_set(*ids)
        if ids:self.tree.see(ids[0])
        self.inspect()
        if len(ids)!=len(nodes):
            self.details.config(text='Selection contains non-ramp objects. Only compatible visible meshes are shown. Confirm the highlighted IDs.',fg=WARN)
    def ids(self):return [int(s) for s in self.tree.selection() if s.isdigit()]
    def reference(self,event):
        ref=self.refs.get(self.tree.identify_row(event.y))
        if not ref:return
        try:
            folder=next(x for x in self.path.parents if x.name.lower()=='maps').parent
            src=(folder/ref).resolve()
            if not src.is_relative_to(folder.resolve()) or src.suffix.lower()!='.vmap':raise ValueError('Open the source VMAP directly')
            self.session.browse(src)
        except Exception as e:self.details.config(text='Open the referenced prefab directly. '+str(e),fg=WARN)
    def inspect(self,event=None):
        ids=self.ids()
        self.fit=None
        self.reshape.config(state='disabled')
        for b in self.outputs:b.config(state='disabled')
        if not ids:
            self.details.config(text='Double-click a prefab to inspect its source.' if self.refs else 'No supported faces. Open a world mesh or freeze its transforms first.',fg=WARN)
            return
        try:
            clips,notes=ramps.collision(self.entries,ids)
            parts,rows,_=ramps.analyze(self.entries,ids)
            if rows is not None:
                try:
                    self.fit=ramps.fit(rows,parts[0].material)
                    self.reshape.config(state='normal')
                except ValueError as e:notes.append(str(e))
            self.details.config(text=f'{len(clips)} clip meshes   /   '+'   •   '.join(notes),fg=ACCENT if len(notes)==1 else WARN)
            for b in self.outputs:b.config(state='normal')
        except Exception as e:self.details.config(text=str(e),fg=WARN)
    def reload(self):
        self.destroy()
        self.session.browse(self.path)
    def edit(self):
        bank,offset,rotation=self.fit
        app=self.session.app
        app.load(bank)
        app.preset.set('Imported')
        app.fields['name'].set(self.name.get())
        self.session.anchor=(offset,rotation)
        app.pose.config(text='Source position   /   '+str(tuple(round(float(x),1) for x in offset))+'   •   Reset to local')
        self.session.report('Rebuilding a new shell from '+self.path.name+'. Entry center and heading retained. The source is unchanged.')
        self.destroy()
    def current(self):
        try:
            if self.path.resolve().parent!=(self.session.addon()/'maps').resolve():
                raise ValueError('Select a map in the current addon’s maps folder.')
            self.session.start(self.path,current=True)
            self.destroy()
        except Exception as e:self.details.config(text=str(e),fg=WARN)

    def write(self,mode):
        try:
            if self.stamp!=self.path.stat().st_mtime_ns:raise ValueError('Source changed. Reload it first.')
            if mode=='level':
                addon=self.session.addon()
                if not self.path.resolve().is_relative_to((addon/'maps').resolve()):
                    raise ValueError('Select the same target addon as the source map first.')
                old=bridge.old_clips(self.doc,self.entries,self.ids())
                disable=[]
                if old:
                    text=simpledialog.askstring('Review existing clips',
                        'These world clip IDs overlap the ramp bounds. Some may be unrelated.\n'+
                        ', '.join(map(str,old))+'\nEnter IDs to make editor-only in the COPY, separated by commas.\nLeave blank to keep them. Avoid duplicate collision.',parent=self)
                    if text is None:return
                    disable=[int(x) for x in text.split(',') if x.strip()]
                p=bridge.full_copy(self.doc,self.ids(),addon/'maps',self.name.get().strip(),disable)
            else:
                p=bridge.export(self.doc,self.ids(),self.session.target(),self.name.get().strip(),mode)
            if mode in ('level','linked'):self.session.start(p)
            else:self.session.saved(p)
            if self.launch.get():self.session.open()
            self.destroy()
        except Exception as e:self.details.config(text=str(e),fg=WARN)
