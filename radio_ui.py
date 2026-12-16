"""Hand-drawn KVT-526DVD desktop interface. No images or web runtime.

The existing App owns conversion, drive validation, installation and worker
threads. This view uses its real Tk variables and callbacks, not a simulation.
All physical artwork uses a 784 x 700 logical coordinate system.
"""
import math
import sys
import ctypes
import tkinter as tk
from tkinter import ttk, font, messagebox
from datetime import datetime
from player_ui import Player
from trim_ui import Trim

W,H=784,700
TRANSPARENT_KEY='#ff00ff'
FALLBACK_BG='#151719'

def configure_window(root):
    """Remove window chrome; key out only the unpainted outer canvas."""
    root.overrideredirect(True)
    if sys.platform=='win32':
        try:
            root.wm_attributes('-transparentcolor',TRANSPARENT_KEY)
            root.configure(background=TRANSPARENT_KEY)
            return TRANSPARENT_KEY
        except tk.TclError:
            pass
    root.configure(background=FALLBACK_BG)
    return FALLBACK_BG

PALETTE={'Cyan':'#00bed0','Red':'#e5393c','Green':'#55ba65','Amber':'#e0a23e'}
PAGES=('usb','trim','video','setup','help')
TITLES={'usb':'USB Converter','trim':'Trim Source Video','video':'USB Player','setup':'Display SETUP','help':'Information'}
CHAPTERS=['5 minutes','15 minutes','30 minutes','Whole movie (split if needed)']

def fit(width,height):
    scale=max(.01,min(width/W,height/H))
    return scale,(width-W*scale)/2,(height-H*scale)/2

def mix(a,b,t):
    t=max(0,min(1,t))
    return '#'+''.join(f'{round(int(a[i:i+2],16)*(1-t)+int(b[i:i+2],16)*t):02x}' for i in (1,3,5))

class RadioView:
    def __init__(self,app,version):
        self.app=app; self.root=app.root; self.version=version
        self.page='usb'; self.accent=PALETTE[app.settings['colour']]; self.stripes=app.settings['scanlines']; self.brightness=app.settings['brightness']
        self.scale=1; self.ox=self.oy=0; self.pending=None; self.windows=[]; self.nav=[]
        self.drag=None
        self.background=configure_window(self.root)
        self.c=tk.Canvas(self.root,bg=self.background,highlightthickness=0,bd=0)
        self.c.bind('<ButtonPress-1>',self.click)
        self.c.bind('<B1-Motion>',self.drag_motion)
        self.c.bind('<ButtonRelease-1>',self.drag_end)
        self.c.bind('<Motion>',self.hover)
        self.c.pack(fill='both',expand=True)
        self.font=font.Font(root=self.root,family='Arial',size=-14)
        self.smallfont=font.Font(root=self.root,family='Arial',size=-12)
        self.infofont=font.Font(root=self.root,family='Segoe UI Symbol',size=-15)
        self.style=ttk.Style(self.root); self.style.theme_use('clam')
        self.style.configure('Radio.TEntry',font=self.font)
        self.style.configure('Radio.TCombobox',font=self.font)
        self.style.configure('Radio.TButton',font=self.smallfont,padding=0,relief='raised')
        self.style.configure('Radio.TCheckbutton',font=self.smallfont,padding=0)
        self.style.configure('Radio.TLabel',font=self.smallfont,padding=0)
        self.style.configure('HelpIcon.TLabel',font=self.infofont,padding=0,borderwidth=0,relief='flat')
        self.style.configure('Radio.Horizontal.TProgressbar',thickness=12)
        self.c.option_add('*TCombobox*Listbox.font',self.font)
        self.c.option_add('*TCombobox*Listbox.background','#10191c')
        self.c.option_add('*TCombobox*Listbox.foreground','#eeeeee')
        self.set_style()
        self.player=Player(self)
        self.trim=Trim(self)
        self.build()
        self.trim.build()
        self.c.bind('<Configure>',self.resize)
        app.progress.trace_add('write',self.update_percent)
        app.mode.trace_add('write',self.update_specs)
        app.chapter.trace_add('write',self.update_specs)
        self.root.after(1000,self.tick)

    def set_style(self):
        a=self.accent; s=self.style
        for name in ('Radio.TEntry','Radio.TCombobox'):
            s.configure(name,foreground='#eef3f4',fieldbackground='#11191c',background='#263236',
                        bordercolor=a,lightcolor='#385259',darkcolor='#080b0d',arrowcolor='#d4e1e3',
                        insertcolor='#ffffff',selectbackground='#28555f',selectforeground='#ffffff')
            s.map(name,fieldbackground=[('disabled','#222728'),('readonly','#11191c')],
                  foreground=[('disabled','#899092'),('readonly','#eef3f4')],
                  selectbackground=[('readonly','#11191c')],selectforeground=[('readonly','#eef3f4')])
        s.configure('Radio.TButton',background='#20272a',foreground='#f0f2f3',bordercolor=a,
                    lightcolor='#465b60',darkcolor='#080a0b',focuscolor='#90a5a8')
        s.map('Radio.TButton',background=[('disabled','#15191a'),('pressed','#090d0f'),('active','#36484c')],
              foreground=[('disabled','#81898b')],bordercolor=[('disabled','#485154'),('active',a)])
        for name in ('Radio.TLabel','Radio.TCheckbutton','HelpIcon.TLabel'):
            s.configure(name,background='#091619',foreground='#dce7e8')
        s.map('Radio.TCheckbutton',background=[('active','#091619')],foreground=[('disabled','#81898b')])
        s.configure('Radio.TCheckbutton',indicatorcolor='#172a2e',indicatorbackground='#172a2e')
        s.map('Radio.TCheckbutton',indicatorcolor=[('selected',a),('!selected','#172a2e')])
        s.configure('Radio.Horizontal.TProgressbar',background=a,troughcolor='#030505',
                    bordercolor='#657174',lightcolor=a,darkcolor=a)

    def add(self,widget,x,y,w,h,page='usb'):
        item=self.c.create_window(0,0,window=widget,anchor='nw',tags=('widget',),state='hidden')
        self.windows.append((item,widget,x,y,w,h,page))
        return widget

    def button(self,text,command,x,y,w,h,page='usb'):
        return self.add(ttk.Button(self.c,text=text,command=command,style='Radio.TButton'),x,y,w,h,page)

    def build(self):
        a=self.app; c=self.c
        for y,label,key in [(91,'Movie file','movie'),(124,'USB drive','usb'),(157,'Video profile','profile'),(190,'Chapter length','chapters'),(223,'Test mode','test')]:
            self.add(a.help_icon(c,label,key),172,y+5,19,19)
        a.entry=self.add(ttk.Entry(c,textvariable=a.path,style='Radio.TEntry',font=self.font),198,91,350,27)
        a.browse=self.button('Browse...',a.choose,556,91,78,27)
        a.usb=self.add(ttk.Combobox(c,state='readonly',style='Radio.TCombobox',font=self.font),198,124,350,27)
        a.refreshbtn=self.button('Refresh',a.refresh_all,556,124,78,27)
        a.profile=self.add(ttk.Combobox(c,textvariable=a.mode,state='readonly',values=['MPEG-2','MPEG-1'],style='Radio.TCombobox',font=self.font),198,157,350,27)
        a.ch=self.add(ttk.Combobox(c,textvariable=a.chapter,state='readonly',values=['15 minutes','5 minutes','30 minutes','Whole movie (split if needed)'],style='Radio.TCombobox',font=self.font),198,190,350,27)
        a.testbox=self.add(ttk.Checkbutton(c,text='Copy first 60 seconds only',variable=a.test,style='Radio.TCheckbutton'),198,223,310,24)
        self.add(ttk.Progressbar(c,variable=a.progress,maximum=100,style='Radio.Horizontal.TProgressbar'),63,257,570,14)
        self.status_label=self.add(ttk.Label(c,textvariable=a.status,style='Radio.TLabel',anchor='w',wraplength=510),63,273,516,36)
        a.go=self.button('CONVERT TO USB',a.start,63,313,475,30)
        a.stop=self.button('STOP',a.cancel.set,546,313,87,30)
        a.install=self.button('Install FFmpeg',a.install_ffmpeg,63,350,120,25)
        self.add(a.help_icon(c,'Install FFmpeg','ffmpeg'),190,353,19,19)
        a.ffmpeg_note=self.add(ttk.Label(c,text='Checking...',style='Radio.TLabel',anchor='w'),217,350,154,25)
        self.button('TRIM',lambda:self.show('trim'),378,350,75,25)
        self.button('PREVIEW USB',lambda:self.show('video'),460,350,105,25)
        self.colour_var=tk.StringVar(value=a.settings['colour'])
        colour=self.add(ttk.Combobox(c,textvariable=self.colour_var,values=list(PALETTE),state='readonly',font=self.font,style='Radio.TCombobox'),405,100,205,29,'setup')
        colour.bind('<<ComboboxSelected>>',lambda e:self.change_colour())
        self.scan_var=tk.BooleanVar(value=a.settings['scanlines'])
        self.add(ttk.Checkbutton(c,text='Enabled',variable=self.scan_var,command=self.change_scan,style='Radio.TCheckbutton'),405,150,205,28,'setup')
        self.button('RESET APPEARANCE',self.reset_appearance,405,267,205,30,'setup')
        self.button('Refresh FFmpeg / USB',a.refresh_all,405,313,205,30,'setup')

    def resize(self,event=None):
        if self.pending is not None:
            self.root.after_cancel(self.pending)
        self.pending=self.root.after(25,self.redraw)

    def coords(self,points):
        return [v*self.scale+(self.ox if i%2==0 else self.oy) for i,v in enumerate(points)]

    def rect(self,x,y,w,h,fill,outline='',width=1):
        return self.c.create_rectangle(*self.coords([x,y,x+w,y+h]),fill=fill,outline=outline,width=max(1,width*self.scale),tags=('art',))

    def poly(self,points,fill,outline='',width=1):
        return self.c.create_polygon(*self.coords([v for p in points for v in p]),fill=fill,outline=outline,width=max(1,width*self.scale),tags=('art',))

    def line(self,points,fill,width=1):
        return self.c.create_line(*self.coords([v for p in points for v in p]),fill=fill,width=max(1,width*self.scale),tags=('art',))

    def oval(self,x,y,w,h,fill,outline='',width=1):
        return self.c.create_oval(*self.coords([x,y,x+w,y+h]),fill=fill,outline=outline,width=max(1,width*self.scale),tags=('art',))

    def text(self,x,y,txt,size=14,fill='#e9eeee',bold=False,anchor='nw',family='Arial',wrap=0):
        kw={'width':max(1,round(wrap*self.scale))} if wrap else {}
        return self.c.create_text(*self.coords([x,y]),text=txt,fill=fill,font=(family,-max(7,round(size*self.scale)),'bold' if bold else 'normal'),anchor=anchor,tags=('art',),**kw)

    def gradient(self,x,y,w,h,stops,vertical=True):
        # Narrow vector bands, not a bitmap; no external artwork.
        extent=h if vertical else w
        n=max(1,math.ceil(extent*self.scale/2))
        for i in range(n):
            t=(i+.5)/n
            for (lo,ca),(hi,cb) in zip(stops,stops[1:]):
                if t<=hi:
                    col=mix(ca,cb,(t-lo)/(hi-lo)); break
            if vertical:
                self.rect(x,y+h*i/n,w,h/n+.4,col)
            else:
                self.rect(x+w*i/n,y,w/n+.4,h,col)

    def hit(self,x,y,w,h,command,tag):
        # Transparent canvas rectangles don't receive interior hits. An
        # invisible-looking outline and tag on underlying artwork isn't enough;
        # bind a real widget-free region via the canvas click dispatcher.
        self.nav.append((x,y,w,h,command,tag))

    def pointer_region(self,event):
        x=(event.x-self.ox)/self.scale; y=(event.y-self.oy)/self.scale
        if 23<=x<=760 and 1<=y<=31:
            return 'move',None
        if 769<=x<=783 and 680<=y<=699:
            return 'resize',None
        for a,b,w,h,callback,tag in reversed(self.nav):
            if a<=x<=a+w and b<=y<=b+h:
                return 'button',callback
        return None,None

    def click(self,event):
        kind,callback=self.pointer_region(event)
        if kind in ('move','resize'):
            self.drag=(kind,event.x_root,event.y_root,self.root.winfo_x(),
                       self.root.winfo_y(),self.root.winfo_width(),self.root.winfo_height())
            for tip in self.app.help_tips.values():tip.hide()
            return 'break'
        if callback is not None:
            callback()
            return 'break'

    def move_window(self,x,y):
        # Win32 coordinates may be negative on monitors left/above the primary.
        if sys.platform=='win32':
            from ctypes import wintypes
            user32=ctypes.windll.user32
            get_ancestor=user32.GetAncestor
            get_ancestor.argtypes=[wintypes.HWND,wintypes.UINT]
            get_ancestor.restype=wintypes.HWND
            hwnd=get_ancestor(self.root.winfo_id(),2)  # GA_ROOT
            set_pos=user32.SetWindowPos
            set_pos.argtypes=[wintypes.HWND,wintypes.HWND,ctypes.c_int,ctypes.c_int,ctypes.c_int,ctypes.c_int,wintypes.UINT]
            set_pos.restype=wintypes.BOOL
            if hwnd and set_pos(hwnd,None,x,y,0,0,0x0001|0x0004|0x0010):
                return
        self.root.geometry(f'+{x}+{y}')

    def drag_motion(self,event):
        if self.drag is None:return
        kind,sx,sy,x,y,w,h=self.drag
        dx=event.x_root-sx;dy=event.y_root-sy
        if kind=='move':
            self.move_window(x+dx,y+dy)
        else:
            # Resize the complete radio, never stretch the screen or fascia.
            delta=(dx*W+dy*H)/(W*W+H*H)
            scale=max(420/H,min(2.5,min(w/W,h/H)+delta))
            self.root.geometry(f'{round(W*scale)}x{round(H*scale)}')
        return 'break'

    def drag_end(self,event=None):
        if self.drag is not None and self.drag[0]=='resize':self.app.schedule_save()
        self.drag=None

    def hover(self,event):
        kind,_=self.pointer_region(event)
        cursor={'move':'fleur','resize':'bottom_right_corner','button':'hand2'}.get(kind,'')
        try:self.c.configure(cursor=cursor)
        except tk.TclError:self.c.configure(cursor='')

    def hardware(self):
        a=self.accent
        self.poly([(12,460),(772,460),(783,472),(783,690),(773,699),(10,699),(1,690),(1,474)],'#0a0a0c','#252629',2)
        self.poly([(10,476),(774,476),(774,688),(10,688)],'#111214','#272729',2)
        self.rect(16,480,751,196,'#08090a')
        bridge=[(0,'#17191b'),(.08,'#55595e'),(.17,'#777b80'),(.35,'#484c51'),(.75,'#17191c'),(1,'#08090a')]
        support=[(0,'#222528'),(.12,'#42464a'),(.24,'#363a3e'),(.78,'#34383c'),(1,'#1c1e20')]
        # Low-profile end supports: matte rectangular mouldings, not tubes.
        self.gradient(24,482,54,65,bridge)
        self.gradient(24,548,58,54,support,False)
        self.line([(24,493),(24,596),(29,603),(78,603)],'#121416',2)
        self.line([(79,482),(79,550)],'#08090a',3)
        self.gradient(722,484,36,64,bridge)
        self.gradient(724,549,34,54,support,False)
        self.line([(722,482),(722,548),(725,552),(725,600),(730,604),(756,604)],'#141618',2)
        self.line([(752,552),(752,598)],'#45494c')
        self.gradient(82,482,631,67,bridge)
        self.poly([(303,474),(710,474),(710,544),(397,544),(322,486)],'#303438','#17191c',2)
        self.line([(309,480),(393,547),(706,547)],'#090a0b',4)
        self.line([(323,485),(397,543),(709,543)],'#686c70')
        self.rect(114,500,13,12,'#73787c','#a1a4a7')
        self.poly([(115,502),(121,506),(115,510)],'#b6b9bd')
        self.poly([(126,502),(120,506),(126,510)],'#b6b9bd')
        self.text(130,497,'DOLBY',13,'#b6b9bd',True)
        self.text(132,512,'DIGITAL',8,'#a6aaae')
        self.text(190,496,'dts',16,'#b6b9bd',True)
        self.text(189,512,'2.0 Channel',8,'#a6aaae')
        self.rect(244,500,43,16,'#3b3f43','#a0a4a7')
        self.text(265,508,'DivX',12,'#b6b9bd',True,'center')
        self.text(394,495,'OFF\nOPEN\n/CLOSE',8,'#b1b4b7')
        for x,t in [(465,'SCRN'),(520,'TEL'),(635,'V.OFF')]: self.text(x,495,t,8,'#b1b4b7')
        for x,lab,cb in [(444,'',self.app.close),(497,'S',lambda:self.show('setup')),(550,'F',self.player.fnc)]:
            self.rect(x,488,11,22,a,'#182023')
            self.poly([(x-4,511),(x+11,511),(x+15,517),(x+15,541),(x-7,541),(x-7,517)],'#08090b','#171a1d')
            if lab:self.text(x+4,526,lab,10,a,True,'center')
            else:self.rect(x+2,519,4,10,a)
            self.hit(x-7,485,25,58,cb,lab or 'power off')
        self.hit(389,491,43,39,self.app.close,'power off label')
        for x,lab,cb in [(594,'SRC',lambda:self.show('usb')),(636,'NAV',self.player.show_film)]:
            self.poly([(x,541),(x,517),(x+8,508),(x+31,508),(x+31,541)],'#08090b','#34383c')
            self.text(x+16,526,lab,10,a,True,'center')
            self.hit(x,507,34,36,cb,lab)
        # Recessed curved loading slot and integrated lower panel.
        self.rect(116,556,592,54,'#262a2d','#191c1e')
        self.poly([(166,560),(693,560),(693,582),(690,587),(680,589),(430,594),(180,589),(166,583)],'#020303','#727679',1.5)
        self.line([(170,585),(300,590),(430,592),(560,590),(689,585)],'#9c9fa2')
        self.rect(168,570,5,6,'#e53a44')
        self.text(47,573,'DVD',18,'#82868a',True);self.text(53,590,'VIDEO',7,'#82868a')
        self.poly([(34,613),(107,613),(115,604),(708,604),(718,614),(747,614),(747,651),(732,662),(697,662),(681,670),(48,670),(34,652)],'#2c3034','#181a1c',2)
        self.line([(44,662),(154,662),(165,668),(675,668),(691,659),(730,659)],'#42464a')
        self.text(55,615,'ATT / TI',8,'#94989c');self.text(707,614,'EJECT',8,'#94989c')
        for x in (74,722):
            self.oval(x-10,629,20,20,'#555b60','#17191b')
            self.oval(x-7,632,14,14,'#a8afb1')
            self.oval(x-3,636,6,6,'#dc454b')
        self.oval(144,635,8,8,'#0b0c0d','#686b6d')
        self.text(237,612,'VOLUME',9,'#9a9ea2',False,'center')
        self.rect(168,621,138,37,'#08090a','#44484b',2)
        self.rect(350,624,341,30,'#090a0b','#1a1c1d',2)
        def hw(x,y,w,h):
            self.gradient(x,y,w,h,[(0,'#333638'),(.14,'#090a0b'),(.8,'#08090a'),(1,'#27292b')])
            self.rect(x,y,w,h,'','#72767a')
        hw(175,628,60,25);hw(240,628,60,25)
        red='#f0474e'
        self.poly([(194,638),(203,638),(199,643)],red);self.poly([(267,642),(276,642),(271,637)],red)
        for x,w,lab,cb in [(367,45,'AUTO',self.auto_profile),(428,49,'AM-',lambda:self.chapter_step(-1)),(481,48,'+FM',lambda:self.chapter_step(1))]:
            hw(x,629,w,19);self.text(x+w/2,639,lab,10,red,True,'center');self.hit(x,625,w,27,cb,lab)
        hw(550,629,10,20);hw(570,629,50,19);hw(623,629,50,19)
        self.rect(584,635,1.7,8,red);self.poly([(593,635),(587,639),(593,643)],red);self.poly([(601,635),(595,639),(601,643)],red)
        self.poly([(639,635),(645,639),(639,643)],red);self.poly([(647,635),(653,639),(647,643)],red);self.rect(655,635,1.7,8,red)
        self.hit(174,627,63,28,lambda:self.player.change_volume(-1) if self.page=='video' else self.adjust_brightness(-.1),'brightness down')
        self.hit(239,627,63,28,lambda:self.player.change_volume(1) if self.page=='video' else self.adjust_brightness(.1),'brightness up')
        self.hit(567,625,55,27,lambda:self.player.step(-1) if self.page=='video' else self.move(-1),'previous')
        self.hit(622,625,53,27,lambda:self.player.step(1) if self.page=='video' else self.move(1),'next')
        self.hit(62,627,24,24,lambda:self.player.mute() if self.page=='video' else self.dim(),'dim')
        self.hit(709,626,27,27,self.eject_info,'eject info')
        # Matte monitor moulding and recessed screen.
        self.poly([(35,1),(744,1),(755,4),(760,16),(760,460),(752,470),(23,470),(23,19),(27,7)],'#292d31','#1b1e21',2)
        self.line([(25,19),(25,462),(754,462)],'#3a3e42')
        self.poly([(42,32),(724,32),(735,44),(735,430),(724,441),(46,441),(39,432),(39,43)],'#43464a','#2b2e30',2)
        self.rect(44,36,687,394,'#080a0b','#181b1d',3)
        self.poly([(45,429),(730,429),(730,438),(48,438),(44,435)],'#5b5e61')
        self.text(71,2,'KENWOOD',21,'#f0f1f2',True)
        self.line([(71,25),(173,25)],'#dedfe0')
        self.text(735,18,'MONITOR WITH DVD RECEIVER   KVT-526DVD',9,'#bfc1c4',False,'ne')

    def screen(self):
        a=mix('#050708',self.accent,self.brightness)
        if self.page=='video' and self.player.view=='film':
            self.clock_item=None;self.player.draw_film();return
        self.rect(50,40,676,382,'#030607')
        if self.stripes:
            for y in range(44,382,7):
                self.rect(50,y,594,1,mix('#061416',a,.25))
                self.rect(50,y+1,594,1,mix('#061416',a,.12))
        else:self.rect(50,40,594,342,'#091619')
        self.line([(50,41),(726,41)],a,2);self.line([(50,78),(726,78)],a,2);self.line([(50,81),(644,81)],a)
        self.text(56,44,TITLES[self.page],29,'#f1f3f3')
        self.rect(644,43,82,34,'#030404')
        self.clock_item=self.text(685,60,datetime.now().strftime('%H:%M'),23,'#f4f4f4',False,'center','Consolas')
        for i,(key,label) in enumerate(zip(PAGES,('CONVERT','TRIM','PLAYER','SETUP','INFO'))):
            x=644;y=81+i*60
            self.gradient(x,y,82,60,[(0,'#25292b'),(.42,'#090b0c'),(1,'#010202')])
            self.line([(x,y+59),(x+82,y+59)],'#474b4d')
            col=a if self.page==key else '#b3c4cb'
            cx=x+41;cy=y+22
            if key=='usb':
                self.line([(cx,cy+13),(cx,cy-13),(cx-4,cy-8)],col,2)
                self.line([(cx,cy-13),(cx+4,cy-8)],col,2)
                self.line([(cx,cy+4),(cx-8,cy-3),(cx-8,cy-7)],col,2)
                self.line([(cx,cy+9),(cx+8,cy+1),(cx+8,cy-7)],col,2)
                self.oval(cx-10,cy-11,4,4,col);self.rect(cx+6,cy-11,4,4,col);self.oval(cx-2,cy+11,4,4,col)
            elif key=='trim':
                self.oval(cx-12,cy-9,10,10,'',col,1.5);self.oval(cx-12,cy+1,10,10,'',col,1.5)
                self.line([(cx-3,cy-3),(cx+13,cy+10)],col,2);self.line([(cx-3,cy+4),(cx+13,cy-10)],col,2)
            elif key=='video':
                self.rect(cx-14,cy-11,28,21,'',col,1.5);self.poly([(cx-4,cy-6),(cx+6,cy),(cx-4,cy+6)],col)
                self.line([(cx,cy+10),(cx,cy+14)],col);self.line([(cx-7,cy+14),(cx+7,cy+14)],col)
            elif key=='setup':
                for dy,dx in [(-9,-5),(0,6),(9,-7)]:
                    self.line([(cx-13,cy+dy),(cx+13,cy+dy)],col,1.5)
                    self.rect(cx+dx-3,cy+dy-3,6,6,'#151d20',col)
            else:
                self.oval(cx-12,cy-12,24,24,'',col,1.5);self.line([(cx,cy-1),(cx,cy+7)],col,2);self.oval(cx-1,cy-7,2,2,col)
            self.text(cx,y+45,label,10,col,False,'center')
            if self.page==key:self.poly([(x+8,y+53),(x+75,y+53),(x+72,y+56),(x+6,y+56)],'#da2528')
            self.hit(x,y,82,60,lambda k=key:self.show(k),key)
        self.rect(50,381,676,41,'#060606')
        for y in range(383,421,7):self.line([(50,y),(726,y)],'#252525')
        footer={'usb':'USB  PAL  |  '+self.trim.summary(),'trim':'SOURCE RANGE / IN - OUT','video':'USB PLAYBACK / VERIFIED MPG','setup':'DISPLAY SETTINGS','help':'USER INFORMATION'}[self.page]
        self.text(388,401,footer,11,'#d6dadd',False,'center')
        for x,d in [(56,-1),(651,1)]:
            self.rect(x,385,69,34,'#151b1d',a,1.5)
            pts=[(x+9,394),(x+25,394),(x+17,406)] if d<0 else [(x+9,406),(x+25,406),(x+17,394)]
            self.poly(pts,'#eeeeee')
            self.oval(x+36,392,20,20,'#121719','#aeb5b9',2);self.oval(x+42,398,8,8,'#555d63','#939b9f')
            self.hit(x,385,69,34,lambda n=d:self.move(n),'arrow')

    def draw_page(self):
        if self.page=='usb':
            for y,label in [(91,'Movie file'),(124,'USB drive'),(157,'Video profile'),(190,'Chapter length'),(223,'Test mode')]:
                self.text(63,y+5,label,14)
            self.percent_item=self.text(632,288,f'{self.app.progress.get():.0f}%',12,'#d0dddd',False,'e','Consolas')
            self.text(632,362,'v'+self.version,11,'#cbd4d5',False,'e')
        elif self.page=='trim':
            self.trim.draw()
        elif self.page=='video':
            self.player.draw()
        elif self.page=='setup':
            for y,lab in [(106,'Illumination colour'),(156,'Scanline effect'),(206,'Software version'),(236,'Receiver'),(273,'Restore appearance'),(319,'Dependency check')]:
                self.text(68,y,lab,15)
            self.text(610,206,'v'+self.version,15,'#e8eeee',True,'ne')
            self.text(610,236,'KVT-526DVD',15,'#e8eeee',True,'ne')
            for y in (140,190,229,259,308,351):self.line([(64,y),(633,y)],'#4b6466')
        else:
            self.text(66,95,'Kenwood USB Movie Converter',21,'#e9eeee',True)
            self.text(66,128,'Select a local video and a single-partition FAT32 USB stick. Start with MPEG-2 and use the 60-second test before converting a long movie.',15,wrap=550)
            self.text(66,196,'MPEG-1',15,'#e9eeee',True);self.text(630,196,'Compatibility fallback',14,'#e9eeee',False,'ne')
            self.line([(63,221),(633,221)],'#4b6466')
            self.text(66,232,'Chapter splitting',15,'#e9eeee',True);self.text(630,232,'Easier navigation',14,'#e9eeee',False,'ne')
            self.line([(63,257),(633,257)],'#4b6466')
            self.text(66,270,'Original files are preserved. No drive formatting or firmware changes. Watch video only when safely parked. Drag the top casing to move; use OFF OPEN/CLOSE to exit. Subtitles are not retained.',14,wrap=550)
            self.text(66,355,'Independent project — not affiliated with Kenwood.',11,'#b8c7ca')

    def redraw(self):
        if self.pending is not None:
            self.root.after_cancel(self.pending)
        self.pending=None
        self.scale,self.ox,self.oy=fit(self.c.winfo_width(),self.c.winfo_height())
        for f,n in [(self.font,14),(self.smallfont,12),(self.infofont,15)]:
            f.configure(size=-max(8,round(n*self.scale)))
        self.status_label.configure(wraplength=max(1,round(510*self.scale)))
        self.c.delete('art');self.nav=[];self.percent_item=None;self.player.image_item=None;self.player.time_item=None
        self.hardware();self.screen();self.draw_page()
        self.c.tag_lower('art')
        for item,widget,x,y,w,h,page in self.windows:
            self.c.coords(item,*self.coords([x,y]))
            self.c.itemconfigure(item,width=max(1,round(w*self.scale)),height=max(1,round(h*self.scale)),state='normal' if page==self.page else 'hidden')
        # Pointer bindings are installed once, including drag and resize.

    def update_percent(self,*_):
        if getattr(self,'percent_item',None):
            self.c.itemconfigure(self.percent_item,text=f'{self.app.progress.get():.0f}%')

    def update_specs(self,*_):
        if self.page=='video':self.redraw()

    def tick(self):
        if getattr(self,'clock_item',None):self.c.itemconfigure(self.clock_item,text=datetime.now().strftime('%H:%M'))
        self.root.after(1000,self.tick)

    def show(self,page):
        if page not in PAGES:return
        for tip in self.app.help_tips.values():tip.hide()
        if self.page=='video' and page!='video':self.player.leave()
        self.page=page;self.redraw()
        if page=='trim':self.trim.load()

    def move(self,d):
        self.show(PAGES[(PAGES.index(self.page)+d)%len(PAGES)])

    def change_colour(self):
        self.accent=PALETTE.get(self.colour_var.get(),PALETTE['Cyan']);self.set_style();self.redraw();self.app.schedule_save()

    def change_scan(self):
        self.stripes=self.scan_var.get();self.redraw();self.app.schedule_save()

    def reset_appearance(self):
        self.colour_var.set('Cyan');self.scan_var.set(True);self.stripes=True;self.brightness=1
        self.change_colour()

    def auto_profile(self):
        if not self.app.busy:self.app.mode.set('MPEG-2');self.show('usb')

    def chapter_step(self,d):
        if self.page=='video':self.player.folder_step(d);return
        if self.app.busy:return
        i=CHAPTERS.index(self.app.chapter.get())
        self.app.chapter.set(CHAPTERS[max(0,min(len(CHAPTERS)-1,i+d))]);self.show('usb')

    def adjust_brightness(self,d):
        self.brightness=max(.35,min(1,self.brightness+d));self.redraw();self.app.schedule_save()

    def dim(self):
        self.brightness=.35 if self.brightness>.5 else 1;self.redraw();self.app.schedule_save()

    def eject_info(self):
        if self.page=='video' and not self.app.busy:self.player.suspend();return
        if self.app.busy:
            messagebox.showinfo('Conversion running','Finish or cancel conversion before removing the USB.',parent=self.root)
        else:
            messagebox.showinfo('USB removal','Use Windows Safely Remove Hardware to eject the USB stick. This button does not eject or format drives.',parent=self.root)
