"""Player controls inside the existing vector radio. Tk access stays on UI thread."""
import queue
import threading
import time
from pathlib import Path
import tkinter as tk
from PIL import Image,ImageTk
import playback as core
import preferences as prefs

def stamp(n):
    n=max(0,int(n))
    return f'{n//3600}:{n//60%60:02d}:{n%60:02d}'

class Player:
    def __init__(self,radio):
        self.r=radio;self.a=radio.app;self.root=radio.root
        self.view='controls';self.overlay=True;self.folders=[];self.drive=None
        self.fi=0;self.i=0;self.pos=0.;self.duration=0.;self.frame=None;self.photo=None
        self.status='Select a USB drive, then LOAD USB.'
        self.state='idle';self.session=None;self.work=None;self.cancel=None;self.events=queue.Queue()
        self.pending=None;self.repeat=False;self.frepeat=False;self.normal=False;self.scroll=0;self.at_root=True;self.suspended=False
        self.memory_path=self.a.settings_file.with_name('playback.json')
        self.memory=prefs.load_playback(self.memory_path)
        self.volume=self.memory.get('volume',18);self.muted=False
        self.normal=self.memory.get('normal',False);self.repeat=self.memory.get('repeat',False);self.frepeat=self.memory.get('frepeat',False)
        self.last_save=0;self.image_item=None;self.time_item=None
        self.root.after(40,self.poll)
    def current(self):
        if not self.folders:return None
        return self.folders[self.fi]['files'][self.i]
    def path(self):
        return self.folders[self.fi]['path']/self.current()['name']
    def identity(self):
        return prefs.drive_identity(self.drive) if self.drive else None
    def save(self):
        entry=self.current()
        data=dict(self.memory,volume=self.volume,normal=self.normal,repeat=self.repeat,frepeat=self.frepeat)
        if entry and self.drive:
            data.update(usb=self.identity(),folder=self.folders[self.fi]['name'],name=entry['name'],sha256=entry['sha256'],position=self.pos)
        self.memory=prefs.normalize_playback(data)
        prefs.save_playback(self.memory_path,self.memory)
    def redraw(self):
        if self.r.page=='video':self.r.redraw()
    def notify(self,s):
        self.status=s;self.redraw()
    def active(self):
        return self.work is not None or self.session is not None
    def stop(self):
        self.pending=None
        if self.cancel:self.cancel.set()
        if self.session:self.session.stop()
        self.save()
        self.state='stopping' if self.active() else 'paused'
    def close(self):
        self.stop()
        # Never report USB safe to remove while a decoder/verification still has it open.
        deadline=time.monotonic()+2
        for t in (self.work,self.session.thread if self.session else None):
            if t and t.is_alive():t.join(max(0,deadline-time.monotonic()))
        return not ((self.work and self.work.is_alive()) or (self.session and self.session.alive()))
    def leave(self):
        self.stop();self.view='controls'
    def start_work(self,fn,kind):
        self.cancel=threading.Event();cancel=self.cancel
        def run():
            try:self.events.put((kind,fn(cancel)))
            except Exception as e:self.events.put(('error',str(e)))
        self.work=threading.Thread(target=run,daemon=True);self.work.start()
    def check(self,drive):
        self.a.check_player_drive(drive)
    def load(self):
        if self.active() or self.a.busy:
            self.notify('Stop the active operation first.');return
        try:
            idx=self.a.usb.current()
            if idx<0:raise RuntimeError('Select the USB drive on CONVERT first.')
            drive=self.a.dev[idx]
            self.check(drive)
        except Exception as e:self.notify(str(e));return
        self.drive=drive;self.folders=[];self.frame=None;self.fi=self.i=0;self.pos=0;self.duration=0;self.suspended=False
        self.state='scanning';self.notify('Reading converter manifests...')
        def scan(cancel):
            self.check(drive);result=core.catalogue(drive[0],cancel);self.check(drive);return result
        self.start_work(scan,'catalogue')
    def play(self,offset=None):
        if self.a.busy or self.suspended or self.active():return
        e=self.current()
        if not e:self.notify('LOAD USB first.');return
        if self.a.ffmpeg_state!='ready' or not self.a.ffmpeg_paths:self.notify('FFmpeg is not ready.');return
        ff,fp=self.a.ffmpeg_paths;path=self.path();drive=self.drive
        offset=self.pos if offset is None else offset
        offset=max(0,min(float(offset),max(0,e['duration']-.1)))
        self.pos=offset;self.state='checking';self.notify('Checking checksum and MPEG profile...')
        def check(cancel):
            self.check(drive);d=core.verify(fp,path,e,cancel);self.check(drive)
            return (ff,path,offset,e['profile'],d,drive)
        self.start_work(check,'verified')
    def toggle(self):
        if self.state in ('playing','checking','scanning','verifying'):
            self.stop();self.notify('Paused — waiting for decoder to stop' if self.active() else 'Paused')
        elif not self.active():self.play()
    def select(self,f,i):
        if self.suspended or not self.folders or self.a.busy:return
        if self.active():
            self.stop();self.pending=('select',f,i);self.notify('Changing file...');return
        self.fi=f;self.i=i;self.pos=0;self.frame=None;self.duration=self.current()['duration'];self.save()
        self.play(0)
    def step(self,d):
        if not self.folders or self.suspended:return
        f,i=self.fi,self.i+d
        if i>=len(self.folders[f]['files']):f=(f+1)%len(self.folders);i=0
        if i<0:f=(f-1)%len(self.folders);i=len(self.folders[f]['files'])-1
        self.select(f,i)
    def folder_step(self,d):
        if self.folders:self.select((self.fi+d)%len(self.folders),0)
    def suspend(self):
        if self.suspended:
            self.load();return
        self.stop();self.suspended=True;self.pending=None;self.frame=None;self.view='controls'
        self.notify('Stopping USB access...' if self.active() else 'USB suspended — use Windows Safely Remove.')
    def verify_full(self):
        if self.active() or self.a.busy or self.suspended or not self.current():return
        if not self.a.ffmpeg_paths:self.notify('FFmpeg is not ready.');return
        ff,fp=self.a.ffmpeg_paths;e=self.current();path=self.path();drive=self.drive
        self.state='verifying';self.notify('Checking entire chapter for decode errors...')
        def verify(cancel):
            self.check(drive);core.verify(fp,path,e,cancel);core.full_decode(ff,path,cancel);self.check(drive)
            return 'Checksum, stream profile and full audio/video decode passed.'
        self.start_work(verify,'report')
    def show_film(self):
        if self.r.page!='video':self.r.show('video')
        self.view='film';self.overlay=True;self.redraw()
    def controls(self):
        self.view='controls';self.redraw()
    def fnc(self):
        if self.r.page!='video':self.r.show('video')
        if self.view=='film':
            self.overlay=True;self.redraw()
        else:self.show_film()
    def flip_overlay(self):
        self.overlay=not self.overlay;self.redraw()
    def list_view(self):
        self.view='list';self.at_root=True;self.scroll=0;self.redraw()
    def set_root(self):
        self.at_root=True;self.scroll=0;self.redraw()
    def current_list(self):
        self.browse_f=self.fi;self.at_root=False;self.scroll=max(0,self.i-2);self.redraw()
    def browse_folder(self,f):
        if self.active():
            # Browsing must not silently change the playing file's identity.
            self.browse_f=f
        else:self.browse_f=f
        self.at_root=False;self.scroll=0;self.redraw()
    def scroll_list(self,d):
        count=len(self.folders) if self.at_root else len(self.folders[getattr(self,'browse_f',self.fi)]['files'])
        self.scroll=max(0,min(max(0,count-5),self.scroll+d));self.redraw()
    def set_repeat(self,folder=False):
        if folder:self.frepeat=not self.frepeat;self.repeat=False
        else:self.repeat=not self.repeat;self.frepeat=False
        self.save();self.redraw()
    def aspect(self):
        self.normal=not self.normal;self.save()
        if self.state=='playing':
            self.stop();self.pending=('resume',)
        self.redraw()
    def change_volume(self,d):
        self.volume=max(0,min(35,self.volume+d));self.muted=False
        if self.session:self.session.volume=self.volume
        self.save();self.notify('VOLUME '+str(self.volume))
    def mute(self):
        self.muted=not self.muted
        if self.session:self.session.volume=0 if self.muted else self.volume
        self.notify('ATT — Muted' if self.muted else 'Audio restored')
    def poll(self):
        try:
            while True:
                kind,value=self.events.get_nowait()
                cancelled=self.cancel is not None and self.cancel.is_set()
                self.work=None;self.cancel=None
                if cancelled:
                    self.state='paused'
                    if self.suspended:self.notify('USB suspended — use Windows Safely Remove.')
                elif kind=='error':
                    self.state='paused';self.notify(value)
                elif kind=='catalogue':
                    self.folders=value;self.fi=self.i=0;self.pos=0;self.state='idle';self.browse_f=0
                    if not value:self.notify('No verified outputs. Convert with v2.2.0 first.')
                    else:
                        old=self.memory
                        if self.identity()==old.get('usb'):
                            for f,folder in enumerate(value):
                                for i,e in enumerate(folder['files']):
                                    if folder['name']==old.get('folder') and e['name']==old.get('name') and e['sha256']==old.get('sha256'):
                                        self.fi=f;self.i=i;self.pos=min(old.get('position',0),max(0,e['duration']-.1))
                        self.play()
                elif kind=='verified':
                    ff,path,offset,profile,d,drive=value
                    self.duration=d;self.session=core.Session(ff,path,offset,profile,self.normal,0 if self.muted else self.volume,lambda:self.check(drive))
                    self.state='playing';self.session.start();self.notify('Verified output — PLAY')
                elif kind=='report':
                    self.state='paused';self.notify(value)
        except queue.Empty:pass
        if self.session:
            s=self.session
            try:
                self.pos,self.frame=s.frames.get_nowait()
                self.paint()
            except queue.Empty:pass
            try:
                while True:
                    kind,value=s.events.get_nowait()
                    if kind=='error':
                        self.pending=None;self.state='paused';self.notify(value)
                    elif kind=='end' and self.state=='playing':
                        self.pos=0
                        if self.repeat:self.pending=('resume',)
                        elif self.frepeat and self.i==len(self.folders[self.fi]['files'])-1:self.pending=('select',self.fi,0)
                        else:
                            f,i=self.fi,self.i+1
                            if i>=len(self.folders[f]['files']):f=(f+1)%len(self.folders);i=0
                            self.pending=('select',f,i)
                    elif kind=='stopped':
                        self.session=None;self.state='paused'
                        if self.suspended:self.notify('USB suspended — use Windows Safely Remove.')
                        elif not self.pending and self.status.startswith('Paused'):self.notify('Paused')
                        self.save()
            except queue.Empty:pass
        if not self.active() and self.pending:
            action=self.pending;self.pending=None
            if action[0]=='select':self.select(*action[1:])
            else:self.play()
        if self.r.page=='video' and self.time_item:
            try:self.r.c.itemconfigure(self.time_item,text='P '+stamp(self.pos))
            except tk.TclError:pass
        if self.state=='playing' and time.monotonic()-self.last_save>5:
            self.save();self.last_save=time.monotonic()
        self.root.after(40,self.poll)
    def button(self,x,y,w,h,label,cb,enabled=True):
        r=self.r;r.rect(x,y,w,h,'#1a2327',r.accent if enabled else '#485154')
        r.text(x+w/2,y+h/2,label,12,'#e8eeee' if enabled else '#81898b',False,'center')
        if enabled:r.hit(x,y,w,h,cb,label)
    def image(self,x,y,w,h):
        r=self.r;r.rect(x,y,w,h,'#020304','#6b7478')
        self.image_box=(x,y,w,h)
        self.image_item=r.c.create_image(*r.coords([x+w/2,y+h/2]),tags=('art',))
        self.paint()
        if self.frame is None:r.text(x+w/2,y+h/2,'No video',13,'#c3ccce',False,'center')
    def paint(self):
        if self.r.page!='video' or not self.image_item or self.frame is None:return
        r=self.r
        if not r.c.type(self.image_item):return
        x,y,w,h=self.image_box
        # Windows colour-key transparency must apply to the outer casing only.
        # RGB triplets equal to the magenta key are replaced in the frame.
        img=Image.frombytes('RGB',(core.WIDTH,core.HEIGHT),self.frame)
        from PIL import ImageChops
        red,green,blue=img.split()
        mask=ImageChops.multiply(ImageChops.multiply(red.point(lambda x:255 if x==255 else 0),green.point(lambda x:255 if x==0 else 0)),blue.point(lambda x:255 if x==255 else 0))
        img.paste((255,0,254),mask=mask)
        img=img.resize((max(1,round(w*r.scale)),max(1,round(h*r.scale))),Image.Resampling.NEAREST)
        self.photo=ImageTk.PhotoImage(img,master=r.root)
        r.c.itemconfigure(self.image_item,image=self.photo)
    def draw(self):
        r=self.r
        if self.view=='film':return
        self.image_item=self.time_item=None
        e=self.current();count=f'{self.i+1:04d} / {len(self.folders[self.fi]["files"]):04d}' if e else 'No Device'
        r.rect(63,91,570,27,'#252e32','#677175')
        r.text(72,97,count,14)
        r.text(348,104,self.state.upper(),13,'#d5e9ea',True,'center')
        self.time_item=r.text(624,104,'P '+stamp(self.pos),14,'#e5eeee',False,'e','Consolas')
        if self.view=='list':
            self.draw_list();return
        self.image(63,126,178,101)
        r.hit(63,126,178,101,self.show_film,'view video')
        for y,label,value in [(126,'FOLDER',self.folders[self.fi]['name'] if e else '—'),(152,'FILE',e['name'] if e else '—'),(178,'FORMAT',e['profile']+' / PAL' if e else '—'),(204,'TIME',stamp(self.duration or (e['duration'] if e else 0)))]:
            r.rect(250,y,77,23,'#30393d','#586468')
            r.text(288,y+12,label,10,'#c8d7da',False,'center')
            r.rect(330,y,303,23,'#06090a')
            r.text(336,y+5,value[:39],12)
        active=bool(e) and not self.suspended
        for x,label,cb,ok in [(63,'USB ON' if self.suspended else 'LOAD USB',self.load,not self.active() and not self.a.busy),(159,'USB OFF',self.suspend,bool(self.drive)),(255,'FOLDER -',lambda:self.folder_step(-1),active),(351,'FOLDER +',lambda:self.folder_step(1),active),(447,'PREV',lambda:self.step(-1),active),(543,'NEXT',lambda:self.step(1),active)]:
            self.button(x,235,90,27,label,cb,ok)
        for x,label,cb,ok in [(63,'PAUSE' if self.state=='playing' else 'PLAY',self.toggle,active),(159,'FLIST',self.list_view,bool(self.folders)),(255,'REP ON' if self.repeat else 'REP',self.set_repeat,active),(351,'F-REP ON' if self.frepeat else 'F-REP',lambda:self.set_repeat(True),active),(447,'VERIFY',self.verify_full,active and not self.active()),(543,'VIEW',self.show_film,active)]:
            self.button(x,268,90,30,label,cb,ok)
        r.text(65,308,self.status,12,'#d5e4e5',wrap=564)
        r.text(65,355,'480 x 234 LCD  |  '+('NORMAL' if self.normal else 'FULL')+'  |  Verified MPG only',11,'#9fb9bd')
    def draw_list(self):
        r=self.r
        if not self.folders:
            self.button(63,330,570,32,'CTRL',self.controls);return
        f=getattr(self,'browse_f',self.fi)
        rows=[v['name'] for v in self.folders] if self.at_root else [e['name'] for e in self.folders[f]['files']]
        for j,name in enumerate(rows[self.scroll:self.scroll+5]):
            idx=j+self.scroll
            self.button(63,127+j*36,463,31,('DIR  ' if self.at_root else f'{idx+1:03d}  ')+name[:45],
                (lambda k=idx:self.browse_folder(k)) if self.at_root else (lambda k=idx:self.choose_file(f,k)))
        for j,(lab,fn) in enumerate([('ROOT',self.set_root),('UP',lambda:self.scroll_list(-1)),('DOWN',lambda:self.scroll_list(1)),('TOP',lambda:self.scroll_list(-999)),('CUR',self.current_list)]):
            self.button(535,127+j*36,98,31,lab,fn)
        self.button(63,319,275,31,'CTRL',self.controls);self.button(346,319,287,31,'VIEW',self.show_film)
    def choose_file(self,f,i):
        self.select(f,i);self.show_film()
    def draw_film(self):
        r=self.r;self.image_item=self.time_item=None
        self.image(50,40,676,382)
        r.hit(50,40,175,382,lambda:self.step(-1),'previous file')
        r.hit(225,40,325,382,self.flip_overlay,'hide/show controls')
        r.hit(550,40,176,382,lambda:self.step(1),'next file')
        if not self.overlay:return
        r.rect(50,40,676,29,'#101719')
        r.text(60,47,'USB',14);r.text(390,55,'Mode: Normal' if self.normal else 'Mode: Full',13,'#eeeeee',False,'center')
        r.text(715,55,'VIDEO / PAL',12,'#eeeeee',False,'e')
        self.button(61,322,105,29,'SCRN',self.aspect);self.button(610,322,105,29,'FLIST',self.list_view)
        self.button(61,356,100,29,'PREV',lambda:self.step(-1));self.button(168,356,100,29,'NEXT',lambda:self.step(1))
        self.button(610,356,105,29,'PAUSE' if self.state=='playing' else 'PLAY',self.toggle)
        r.rect(50,391,676,31,'#080e10','#566367')
        r.text(60,398,'USB',14)
        e=self.current()
        r.text(190,398,f'{self.i+1:04d}/{len(self.folders[self.fi]["files"]):04d}' if e else 'No Device',13)
        self.time_item=r.text(480,407,'P '+stamp(self.pos),14,'#eeeeee',False,'e','Consolas')
        self.button(610,392,105,28,'CTRL',self.controls)
