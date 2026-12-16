"""Trim page: source metadata only, no original-video playback in USB player."""
import tkinter as tk
from tkinter import ttk
import threading
from pathlib import Path
import trim_range as tr

class Trim:
    def __init__(self,radio):
        self.r=radio;self.a=radio.app;self.root=radio.root
        self.duration=None;self.identity=None;self.serial=0;self.loading=False;self.sync=False
        self.record=self.a.settings.get('trim')
        if not tr.matches(self.record,self.a.path.get()):self.record=None
        self.start=tk.StringVar(value='00:00:00');self.end=tk.StringVar(value='')
        self.start_slider=tk.DoubleVar(value=0);self.end_slider=tk.DoubleVar(value=1)
        self.note=tk.StringVar(value='Select a source movie on CONVERT.')
        self.range_text=tk.StringVar(value='No source loaded')
        self.controls=[]
    def build(self):
        r=self.r;c=r.c
        self.in_entry=r.add(ttk.Entry(c,textvariable=self.start,style='Radio.TEntry',font=r.font),146,185,158,28,'trim')
        self.out_entry=r.add(ttk.Entry(c,textvariable=self.end,style='Radio.TEntry',font=r.font),464,185,158,28,'trim')
        self.in_scale=r.add(ttk.Scale(c,from_=0,to=1,variable=self.start_slider,command=lambda x:self.slide('in',x)),146,223,476,22,'trim')
        self.out_scale=r.add(ttk.Scale(c,from_=0,to=1,variable=self.end_slider,command=lambda x:self.slide('out',x)),146,253,476,22,'trim')
        self.controls=[self.in_entry,self.out_entry,self.in_scale,self.out_scale]
        for item in (self.in_entry,self.out_entry):
            item.bind('<Return>',lambda e:self.update_from_text())
            item.bind('<FocusOut>',lambda e:self.update_from_text(quiet=True))
        self.controls.append(r.button('FULL MOVIE',self.full,63,286,125,29,'trim'))
        self.controls.append(r.button('APPLY RANGE',self.apply,198,286,230,29,'trim'))
        r.button('BACK',lambda:r.show('usb'),438,286,95,29,'trim')
        r.button('RELOAD',lambda:self.load(force=True),543,286,90,29,'trim')
        r.add(ttk.Label(c,textvariable=self.range_text,style='Radio.TLabel',anchor='center'),63,149,570,25,'trim')
        self.note_label=r.add(ttk.Label(c,textvariable=self.note,style='Radio.TLabel',anchor='w',wraplength=550),63,322,570,49,'trim')
        self.set_enabled()
    def set_enabled(self):
        state='normal' if self.duration is not None and not self.a.busy and not self.loading else 'disabled'
        for item in self.controls:item.configure(state=state)
    def path_changed(self,*_):
        self.serial+=1;self.loading=False;self.duration=None;self.identity=None;self.record=None
        self.start.set('00:00:00');self.end.set('');self.range_text.set('No source loaded')
        self.note.set('Source changed. Reload TRIM to choose a new range.')
        self.set_enabled()
        if self.r.page=='trim':self.load()
    def load(self,force=False):
        if self.a.busy:
            self.note.set('Trim editing is disabled during conversion.');return
        if self.loading and not force:return
        if self.a.ffmpeg_state!='ready' or not self.a.ffmpeg_paths:
            self.note.set('Wait for FFmpeg detection or install it on CONVERT.');return
        try:identity=tr.fingerprint(self.a.path.get())
        except (OSError,ValueError,RuntimeError):
            self.note.set('Select an existing source movie on CONVERT.');return
        if not force and self.duration is not None and identity==self.identity:return
        self.serial+=1;serial=self.serial;self.duration=None;self.identity=None;self.loading=True;self.set_enabled()
        self.note.set('Reading source duration...')
        fp=self.a.ffmpeg_paths[1];path=identity['path']
        def work():
            try:
                d=self.a.trim_duration(fp,path)
                if tr.fingerprint(path)!=identity:raise ValueError('Movie changed while reading.')
                self.a.q.put(('trim_result',(serial,identity,d,None)))
            except Exception as e:self.a.q.put(('trim_result',(serial,identity,None,str(e))))
        threading.Thread(target=work,daemon=True).start()
    def result(self,value):
        serial,identity,d,error=value
        if serial!=self.serial:return
        self.loading=False
        if error:
            self.note.set(error);self.set_enabled();return
        self.duration=d;self.identity=identity
        self.in_scale.configure(to=d);self.out_scale.configure(to=d)
        lo,hi=0,d
        if self.record and tr.matches(self.record,identity['path']):
            try:tr.selection(d,self.record['start'],self.record['end']);lo,hi=self.record['start'],min(d,self.record['end'])
            except ValueError:self.record=None
        else:self.record=None
        self.set_range(lo,hi)
        self.note.set('Drag the IN/OUT sliders or enter exact times, then APPLY RANGE.')
        self.set_enabled()
        if self.r.page=='trim':self.r.redraw()
    def set_range(self,lo,hi):
        self.sync=True
        try:
            self.start_slider.set(lo);self.end_slider.set(hi)
            self.start.set(tr.format_time(lo));self.end.set(tr.format_time(hi))
        finally:self.sync=False
        self.range_text.set('KEEP  '+tr.format_time(lo)+'  -  '+tr.format_time(hi)+'    |    '+tr.format_time(hi-lo))
        if self.r.page=='trim':
            # Only redraw the range bar, not the physical artwork, on a slider drag.
            self.r.c.delete('trim_bar');self.draw_bar()
    def slide(self,which,value):
        if self.sync or self.duration is None or self.a.busy:return
        x=float(value);lo=self.start_slider.get();hi=self.end_slider.get()
        minimum=min(.2,self.duration)
        if which=='in':lo=max(0,min(x,hi-minimum))
        else:hi=min(self.duration,max(x,lo+minimum))
        self.set_range(lo,hi)
    def update_from_text(self,quiet=False):
        if self.duration is None or self.a.busy:return False
        try:
            lo=tr.parse_time(self.start.get());hi=tr.parse_time(self.end.get())
            _,length=tr.selection(self.duration,lo,hi)
            self.set_range(lo,lo+length);return True
        except ValueError as e:
            if not quiet:self.note.set(str(e))
            return False
    def full(self):
        if self.duration is None or self.a.busy:return
        self.set_range(0,self.duration)
        self.note.set('Full movie selected. Press APPLY RANGE to remove trimming.')
    def apply(self):
        if self.a.busy or self.duration is None:return
        if not self.update_from_text():return
        try:
            if tr.fingerprint(self.a.path.get())!=self.identity:raise ValueError('Source changed. Reload TRIM.')
            lo=self.start_slider.get();hi=self.end_slider.get()
            if lo==0 and abs(hi-self.duration)<.001:self.record=None
            else:self.record=tr.normalize_record(dict(self.identity,start=lo,end=hi))
            self.a.save_settings()
            self.a.status.set('Range applied: '+self.summary())
            self.r.show('usb')
        except (OSError,ValueError,RuntimeError) as e:self.note.set(str(e))
    def summary(self):
        if self.record:return tr.format_time(self.record['start'])+' - '+tr.format_time(self.record['end'])
        return 'Full movie'
    def draw_bar(self):
        r=self.r
        if self.duration is None:return
        x,y,w,h=63,123,570,18
        lo=self.start_slider.get()/self.duration;hi=self.end_slider.get()/self.duration
        for a,b,color in [(0,1,'#343a3e'),(lo,hi,r.accent)]:
            item=r.rect(x+w*a,y,w*(b-a),h,color)
            r.c.addtag_withtag('trim_bar',item)
        for a in (lo,hi):
            item=r.rect(x+w*a-2,y-3,4,h+6,'#e5eeee')
            r.c.addtag_withtag('trim_bar',item)
    def draw(self):
        r=self.r
        name=Path(self.a.path.get()).name if self.a.path.get() else 'No source selected'
        r.text(63,92,name[:55],15,'#e9eeee',True)
        r.text(632,94,tr.format_time(self.duration) if self.duration is not None else '--:--:--',13,'#c6d8da',False,'ne')
        r.rect(63,123,570,18,'#343a3e','#737b7e');self.draw_bar()
        r.text(63,192,'START / IN',13);r.text(378,192,'END / OUT',13)
        r.text(63,227,'IN handle',12);r.text(63,257,'OUT handle',12)
        self.note_label.configure(wraplength=max(1,round(550*r.scale)))
