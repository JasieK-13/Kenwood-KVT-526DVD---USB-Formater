import os, sys, re, math, json, shutil, subprocess, tempfile, threading, queue, ctypes, unicodedata, uuid
from pathlib import Path
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
from version import VERSION
import preferences as prefs
import playback as playback_core
import trim_range as trim_range

BASE = Path(sys.executable if getattr(sys, 'frozen', False) else __file__).resolve().parent
CAP = 1_800_000_000
RESERVE = 32 * 1024**2
AUDIO = 128
CREATE = getattr(subprocess, 'CREATE_NO_WINDOW', 0)

def binary_candidates():
    folders = [BASE, BASE/'ffmpeg'/'bin', Path(getattr(sys,'_MEIPASS',str(BASE)))]
    paths = [os.environ.get('PATH','')]
    if os.name == 'nt':
        import winreg
        for env, suffix in [('LOCALAPPDATA', 'Microsoft/WinGet/Links'), ('ProgramFiles', 'WinGet/Links')]:
            if os.environ.get(env):
                folders.append(Path(os.environ[env])/suffix)
        for hive,key in [(winreg.HKEY_LOCAL_MACHINE, r'SYSTEM\CurrentControlSet\Control\Session Manager\Environment'),
                         (winreg.HKEY_CURRENT_USER, r'Environment')]:
            try:
                with winreg.OpenKey(hive,key) as handle:
                    value,_=winreg.QueryValueEx(handle,'Path')
                    paths.append(os.path.expandvars(value))
            except OSError:
                pass
    search_path=os.pathsep.join(paths)
    suffix='.exe' if os.name=='nt' else ''
    seen=set()
    for folder in folders+[Path(p.strip('"')) for p in search_path.split(os.pathsep) if p.strip('"') and os.path.isabs(p.strip('"'))]:
        pair=(str(folder/('ffmpeg'+suffix)),str(folder/('ffprobe'+suffix)))
        if pair not in seen and all(Path(p).is_file() for p in pair):
            seen.add(pair)
            yield pair
    ff,fp=shutil.which('ffmpeg',path=search_path),shutil.which('ffprobe',path=search_path)
    if ff and fp and (ff,fp) not in seen and all(os.path.isabs(p) for p in (ff,fp)):
        yield ff,fp

def binaries():
    for ff,fp in binary_candidates():
        try:
            for exe,name in [(ff,'ffmpeg'),(fp,'ffprobe')]:
                p=subprocess.run([exe,'-version'],capture_output=True,text=True,encoding='utf-8',
                                 errors='replace',timeout=5,creationflags=CREATE)
                if p.returncode or not p.stdout.lower().startswith(name+' version'):
                    break
            else:
                return ff,fp
        except (OSError,subprocess.SubprocessError):
            continue
    raise RuntimeError('FFmpeg and FFprobe were not found or could not run. Click Install FFmpeg, or place both executables beside the app, then click Refresh.')

def probe(exe, path, timeout=None):
    p = subprocess.run([exe,'-v','error','-show_format','-show_streams','-of','json',str(path)],capture_output=True,text=True,encoding='utf-8',errors='replace',creationflags=CREATE,timeout=timeout)
    if p.returncode: raise RuntimeError('Cannot read video: '+p.stderr[-1200:])
    return json.loads(p.stdout)

def source_info(data):
    streams=data.get('streams',[])
    video=next((s for s in streams if s.get('codec_type')=='video' and not s.get('disposition',{}).get('attached_pic')),None)
    if not video: raise RuntimeError('No playable video stream found.')
    audio=next((s for s in streams if s.get('codec_type')=='audio' and s.get('disposition',{}).get('default')),None) or next((s for s in streams if s.get('codec_type')=='audio'),None)
    duration=float(data.get('format',{}).get('duration') or video.get('duration') or 0)
    if not math.isfinite(duration) or duration<=0: raise RuntimeError('Video duration is unavailable; cannot safely size the output.')
    return duration,video,audio

def make_plan(duration, free, mode, chapter_minutes):
    if not math.isfinite(duration) or duration<=0 or chapter_minutes<0 or mode not in ('MPEG-1','MPEG-2'):
        raise ValueError('Invalid conversion plan.')
    maxrate=1800 if mode=='MPEG-2' else 1350
    budget=free-RESERVE
    if budget<=0: raise RuntimeError('Not enough free space on the USB.')
    rate=min(maxrate, math.floor((budget*8/duration/1000/1.12-AUDIO)/10)*10)
    if rate<350: raise RuntimeError('Not enough space for this movie at a usable quality. Free up space or use a larger stick.')
    maxseconds=math.floor(CAP*8/((rate+AUDIO)*1000*1.12))
    if chapter_minutes: maxseconds=min(maxseconds,chapter_minutes*60)
    n=math.ceil(duration/maxseconds)
    if n>250: raise RuntimeError('Too many chapters. Select longer chapters or a shorter video.')
    parts=[(i*maxseconds,min(maxseconds,duration-i*maxseconds)) for i in range(n)]
    estimate=math.ceil(duration*(rate+AUDIO)*1000/8*1.12)
    return rate,parts,estimate

def command(ffmpeg,source,out,video,audio,start,duration,rate,mode):
    m2=mode=='MPEG-2'; w,h=(720,576) if m2 else (352,288)
    sw,sh=(1024,576) if m2 else (384,288)
    vf=f"scale=w='max(2,trunc(iw*sar/2)*2)':h=ih,setsar=1,scale={sw}:{sh}:force_original_aspect_ratio=decrease:force_divisible_by=2,pad={sw}:{sh}:(ow-iw)/2:(oh-ih)/2:black,scale={w}:{h},setsar={'64/45' if m2 else '12/11'},fps=25,format=yuv420p"
    args=[ffmpeg,'-hide_banner','-loglevel','error','-nostdin','-xerror','-n','-progress','pipe:1','-nostats','-ss',f'{start:.6f}','-i',str(source)]
    if audio is None: args+=['-f','lavfi','-i','anullsrc=r=48000:cl=stereo']
    args+=['-map',f"0:{video['index']}",'-map',f"0:{audio['index']}" if audio else '1:a:0','-t',f'{duration:.6f}','-map_metadata','-1','-map_chapters','-1','-sn','-dn','-vf',vf,'-c:v','mpeg2video' if m2 else 'mpeg1video']
    if m2: args+=['-profile:v','main','-level:v','main']
    args+=['-b:v',f'{rate}k','-maxrate',f'{min(rate+50,1850 if m2 else 1400)}k','-bufsize','1835k' if m2 else '327k','-g','12','-bf','0','-aspect','16:9' if m2 else '4:3','-c:a','libmp3lame' if m2 else 'mp2','-b:a',f'{AUDIO}k','-ar','48000','-ac','2','-f','vob' if m2 else 'mpeg',str(out)]
    return args

def validate(ffprobe,path,mode,expected):
    data=probe(ffprobe,path); duration,v,a=source_info(data); m2=mode=='MPEG-2'
    if (v.get('codec_name'),v.get('width'),v.get('height')) != (('mpeg2video',720,576) if m2 else ('mpeg1video',352,288)): raise RuntimeError('Output video validation failed.')
    if not a or a.get('codec_name')!=('mp3' if m2 else 'mp2') or a.get('sample_rate')!='48000' or a.get('channels')!=2: raise RuntimeError('Output audio validation failed.')
    if a.get('bit_rate') and abs(int(a['bit_rate'])-128000)>2000: raise RuntimeError('Output audio bitrate validation failed.')
    if m2 and (v.get('profile')!='Main' or v.get('level')!=8): raise RuntimeError('MPEG-2 profile/level validation failed.')
    if v.get('pix_fmt')!='yuv420p' or (v.get('avg_frame_rate')!='25/1' and v.get('r_frame_rate')!='25/1'): raise RuntimeError('Output pixel format/frame rate validation failed.')
    if abs(duration-expected)>max(2,expected*.01): raise RuntimeError(f'Output duration mismatch ({duration:.1f} vs {expected:.1f} s).')
    if path.stat().st_size>CAP: raise RuntimeError('Output exceeded conservative file-size limit. Choose shorter chapters.')
    return data

def drive_info(root):
    if os.name!='nt': return None
    k=ctypes.windll.kernel32
    if k.GetDriveTypeW(root)!=2: return None
    label=ctypes.create_unicode_buffer(261); fs=ctypes.create_unicode_buffer(261); serial=ctypes.c_uint32()
    if not k.GetVolumeInformationW(root,label,261,ctypes.byref(serial),None,None,fs,261): return None
    try: free=shutil.disk_usage(root).free
    except OSError: return None
    return (root, label.value or 'USB', fs.value.upper(), serial.value, free)

def drives():
    if os.name!='nt': return []
    return [d for c in 'DEFGHIJKLMNOPQRSTUVWXYZ' if (d:=drive_info(c+':\\'))]

def check_drive(original):
    d=drive_info(original[0])
    if not d or d[:4]!=original[:4]: raise RuntimeError('USB was removed or changed. Reconnect and start again.')
    if d[2] not in ('FAT','FAT16','FAT32'): raise RuntimeError('USB must already be formatted FAT16/FAT32. The app never formats drives.')
    return d

def safe_name(name):
    s=unicodedata.normalize('NFKD',name).encode('ascii','ignore').decode()
    s=re.sub(r'[^A-Za-z0-9 _-]','_',s).strip(' ._')[:65].rstrip(' .') or 'Movie'
    if re.fullmatch(r'(?i:CON|PRN|AUX|NUL|COM[1-9]|LPT[1-9])',s): s='Movie_'+s
    return s

def run_encode(args, seconds, report, cancel):
    with tempfile.TemporaryFile(mode='w+b') as err:
        p=subprocess.Popen(args,stdout=subprocess.PIPE,stderr=err,text=True,encoding='utf-8',errors='replace',creationflags=CREATE)
        done=threading.Event()
        def monitor():
            while not done.wait(.2):
                if cancel.is_set():
                    try: p.terminate()
                    except OSError: pass
                    return
        watcher=threading.Thread(target=monitor,daemon=True); watcher.start()
        try:
            for line in p.stdout:
                if cancel.is_set(): raise RuntimeError('Cancelled.')
                if line.startswith('out_time_us='):
                    try: report(max(0,min(1,int(line.split('=')[1])/1e6/seconds)))
                    except ValueError: pass
            code=p.wait()
            if cancel.is_set(): raise RuntimeError('Cancelled.')
            if code!=0:
                err.seek(0); raise RuntimeError('FFmpeg conversion failed: '+err.read().decode('utf-8','replace')[-1800:])
        finally:
            done.set()
            if p.poll() is None: p.kill()
            p.wait(); p.stdout.close(); watcher.join()

def copy_new(src,dest,drive,cancel):
    d=check_drive(drive)
    if d[4]<src.stat().st_size+RESERVE: raise RuntimeError('USB has run out of free space.')
    tmp=dest.parent/('KW_'+uuid.uuid4().hex[:12]+'.tmp')
    try:
        with src.open('rb') as r,tmp.open('xb') as w:
            while True:
                if cancel.is_set(): raise RuntimeError('Cancelled.')
                chunk=r.read(1024*1024)
                if not chunk: break
                w.write(chunk)
            w.flush(); os.fsync(w.fileno())
        check_drive(drive)
        if cancel.is_set(): raise RuntimeError('Cancelled.')
        if tmp.stat().st_size!=src.stat().st_size: raise RuntimeError('USB copy size mismatch.')
        if dest.exists(): raise RuntimeError('Destination already exists; refusing to overwrite.')
        tmp.rename(dest)
    finally:
        if tmp.exists():
            try:
                check_drive(drive); tmp.unlink()
            except (OSError,RuntimeError): pass

HELP_TEXT = {
    'movie': 'Choose a video saved on your computer, such as MP4, MKV, AVI or MOV. The app converts it into a format intended for the Kenwood. Your original file is not changed.',
    'usb': 'Choose the USB stick you want to watch the movie from. It should have one FAT32 partition. Available space is shown beside the drive; the app adjusts the video quality to fit. Refresh if you plug in a new stick. Existing files are not erased.',
    'profile': 'MPEG-2 (recommended): higher-resolution PAL video at 720 × 576. Start with this option. MPEG-1: lower-resolution PAL video at 352 × 288; try it if MPEG-2 does not play properly on your radio. Both profiles convert the sound automatically.',
    'chapters': 'Splits a movie into numbered video files. On the Kenwood, previous/next can skip between these files because in-video fast-forward and rewind are not documented for USB. Choose 5 minutes for easier navigation, 15 minutes for a balance, 30 minutes for fewer files, or Whole movie for as few files as possible (large files may still be split).',
    'test': 'When ticked, only the first 60 seconds (or the entire video if shorter) are converted and copied into a separate test folder. Check picture and sound on your Kenwood before converting a long movie. Untick this option to convert the full video.',
    'ffmpeg': 'FFmpeg is the tool that converts the video and sound. The app checks for both FFmpeg and FFprobe automatically. If they are ready, the Install FFmpeg button is greyed out and the status beside it says Already installed. Otherwise click Install FFmpeg and follow the Windows prompts. The app checks again when installation finishes. You can also click Refresh to recheck.'
}


class HelpTip:
    """A delayed, hover-only tooltip; never opens a modal dialog."""
    def __init__(self, widget, heading, message):
        self.widget = widget
        self.heading = heading
        self.message = message
        self.pending = None
        self.popup = None
        widget.bind('<Enter>', self.schedule, add='+')
        widget.bind('<Leave>', self.hide, add='+')
        widget.bind('<ButtonPress>', self.hide, add='+')
        widget.bind('<Unmap>', self.hide, add='+')
        widget.bind('<Destroy>', self.hide, add='+')
        widget.bind('<Escape>', self.hide, add='+')

    def schedule(self, event=None):
        self.hide()
        self.pending = self.widget.after(400, self.show)

    def show(self):
        if self.pending is not None:
            self.widget.after_cancel(self.pending)
            self.pending = None
        if self.popup is not None or not self.widget.winfo_exists():
            return
        top = tk.Toplevel(self.widget)
        self.popup = top
        top.withdraw()
        top.overrideredirect(True)
        top.transient(self.widget.winfo_toplevel())
        top.configure(background='#00bed0')
        body = tk.Frame(top, background='#10191d', padx=12, pady=9)
        body.pack(padx=1, pady=1)
        tk.Label(body, text=self.heading, background='#10191d', foreground='#d9f8fa',
                 font=('Segoe UI', 10, 'bold'), anchor='w').pack(fill='x')
        tk.Label(body, text=self.message, background='#10191d', foreground='#e5eeee',
                 font=('Segoe UI', 10), justify='left', anchor='w', wraplength=340).pack(fill='x', pady=(4,0))
        top.update_idletasks()
        x = self.widget.winfo_rootx()
        y = self.widget.winfo_rooty() + self.widget.winfo_height() + 7
        # Keep the tip inside the virtual desktop, including secondary displays.
        left, upper = self.widget.winfo_vrootx(), self.widget.winfo_vrooty()
        right = left + self.widget.winfo_vrootwidth()
        bottom = upper + self.widget.winfo_vrootheight()
        width, height = top.winfo_reqwidth(), top.winfo_reqheight()
        x = max(left, min(x, right - width - 6))
        if y + height > bottom:
            y = self.widget.winfo_rooty() - height - 7
        y = max(upper, min(y, bottom - height - 6))
        top.geometry(f'{x:+d}{y:+d}')
        top.deiconify()
        top.lift()

    def hide(self, event=None):
        if self.pending is not None:
            try:
                self.widget.after_cancel(self.pending)
            except tk.TclError:
                pass
            self.pending = None
        if self.popup is not None:
            try:
                self.popup.destroy()
            except tk.TclError:
                pass
            self.popup = None


class App:
    def __init__(self,root,auto_check=True,settings_file=None):
        self.root=root; root.title(f'Kenwood USB Movie Converter v{VERSION} | KVT-526DVD'); root.configure(background='#151719')
        self.settings_file=Path(settings_file) if settings_file is not None else prefs.settings_path()
        self.settings=prefs.load(self.settings_file); self.save_pending=None
        self.remembered_usb=self.settings['usb']
        self.startup_geometry=prefs.centered_geometry(prefs.primary_work_area(root),self.settings['height'])
        width,height,x,y=self.startup_geometry
        root.minsize(min(470,width),min(420,height))
        root.geometry(f'{width}x{height}{x:+d}{y:+d}')
        self.q=queue.Queue(); self.cancel=threading.Event(); self.busy=False; self.dev=[]; self.help_tips={}
        self.ffmpeg_state='checking'; self.ffmpeg_paths=None; self.ffmpeg_checking=False; self.installer=None
        movie=self.settings['movie']
        try:movie=movie if movie and Path(movie).is_file() else ''
        except (OSError,ValueError):movie=''
        self.path=tk.StringVar(value=movie); self.mode=tk.StringVar(value=self.settings['profile']); self.chapter=tk.StringVar(value=self.settings['chapter']); self.test=tk.BooleanVar(value=self.settings['test']); self.status=tk.StringVar(value='Choose a movie and USB stick. Start with a 60-second test.'); self.progress=tk.DoubleVar()
        from radio_ui import RadioView
        self.radio=RadioView(self,VERSION)
        self.refresh(); self.toggle()
        for var in (self.path,self.mode,self.chapter,self.test):
            var.trace_add('write',self.schedule_save)
        self.path.trace_add('write',self.radio.trim.path_changed)
        self.usb.bind('<<ComboboxSelected>>',self.usb_selected,add='+')
        root.after(150,self.poll); root.protocol('WM_DELETE_WINDOW',self.close); root.bind('<Alt-F4>',self.close_shortcut)
        if auto_check:
            self.check_ffmpeg()
            root.after(10000,self.recheck_missing_ffmpeg)
    def help_icon(self,parent,heading,key):
        icon=ttk.Label(parent,text='ⓘ',style='HelpIcon.TLabel',cursor='question_arrow',takefocus=False)
        tip=HelpTip(icon,heading,HELP_TEXT[key])
        self.help_tips[key]=tip
        return icon
    def help_label(self,parent,heading,key,row):
        label_row=ttk.Frame(parent)
        label_row.grid(row=row,column=0,sticky='ew',pady=6)
        label_row.columnconfigure(0,weight=1)
        ttk.Label(label_row,text=heading).grid(row=0,column=0,sticky='w',padx=(0,10))
        self.help_icon(label_row,heading,key).grid(row=0,column=1,sticky='e')
    def set_ffmpeg_state(self,state,paths=None):
        self.ffmpeg_state=state
        self.ffmpeg_paths=paths if state=='ready' else None
        self.toggle()
        if state=='ready' and self.radio.page=='trim':self.radio.trim.load()
    def check_ffmpeg(self):
        if self.busy or self.ffmpeg_checking or self.installer is not None:
            return
        self.ffmpeg_checking=True
        self.set_ffmpeg_state('checking')
        def detect():
            try:
                paths=binaries()
            except Exception:
                paths=None
            self.q.put(('ffmpeg_result',paths))
        threading.Thread(target=detect,daemon=True).start()
    def refresh_all(self):
        self.refresh()
        self.check_ffmpeg()
    def recheck_missing_ffmpeg(self):
        if self.ffmpeg_state=='missing':
            self.check_ffmpeg()
        self.root.after(10000,self.recheck_missing_ffmpeg)
    def install_ffmpeg(self):
        if self.busy or self.ffmpeg_state!='missing' or self.installer is not None:
            return
        winget=shutil.which('winget')
        if not winget:
            messagebox.showinfo('FFmpeg','Install FFmpeg from https://ffmpeg.org/download.html and place ffmpeg.exe and ffprobe.exe beside this app. Then click Refresh.'); return
        if not messagebox.askyesno('Install dependency','Open Windows Package Manager to install Gyan.FFmpeg? Review its prompts. The app will recheck when installation finishes.'): return
        try:
            self.installer=subprocess.Popen([winget,'install','--id','Gyan.FFmpeg','--exact','--source','winget'],creationflags=getattr(subprocess,'CREATE_NEW_CONSOLE',0))
            self.set_ffmpeg_state('installing')
        except OSError as e: messagebox.showerror('Installation could not start',str(e))
    def choose(self):
        p=filedialog.askopenfilename(parent=self.root,title='Select a local movie',filetypes=[('All files','*.*')])
        if p: self.path.set(p)
    def refresh(self):
        self.dev=drives(); self.usb['values']=[f'{d[0]}  {d[1]}  |  {d[2]}  |  {d[4]/1e9:.2f} GB free' for d in self.dev]; self.usb.set('')
        idx=prefs.selected_index(self.dev,self.remembered_usb)
        if idx>=0:self.usb.current(idx)
    def usb_selected(self,event=None):
        idx=self.usb.current()
        if 0<=idx<len(self.dev):self.remembered_usb=prefs.drive_identity(self.dev[idx])
        self.schedule_save()
    def schedule_save(self,*_):
        if self.save_pending is not None:self.root.after_cancel(self.save_pending)
        self.save_pending=self.root.after(350,self.save_settings)
    def save_settings(self):
        if self.save_pending is not None:self.root.after_cancel(self.save_pending)
        self.save_pending=None
        idx=self.usb.current()
        if 0<=idx<len(self.dev):
            identity=prefs.drive_identity(self.dev[idx])
            if identity is not None:self.remembered_usb=identity
        height=self.settings['height']
        if self.root.winfo_height()>1:height=round(min(self.root.winfo_width()*700/784,self.root.winfo_height()))
        self.settings=prefs.normalize({'profile':self.mode.get(),'chapter':self.chapter.get(),
            'test':self.test.get(),'movie':self.path.get(),'usb':self.remembered_usb,
            'colour':self.radio.colour_var.get(),'scanlines':self.radio.scan_var.get(),
            'brightness':self.radio.brightness,'height':height,'trim':self.radio.trim.record})
        prefs.save(self.settings_file,self.settings)
    def trim_duration(self,ffprobe,path):
        return source_info(probe(ffprobe,path,timeout=30))[0]
    def check_player_drive(self,drive):
        return check_drive(drive)
    def start(self):
        if self.radio.player.active():
            messagebox.showinfo('Playback active','Stop playback or verification before converting.',parent=self.root); return
        try:
            source=Path(self.path.get()); idx=self.usb.current()
            if not source.is_file(): raise RuntimeError('Choose an existing movie file.')
            if idx<0: raise RuntimeError('Choose a removable USB drive. Some USB drives report as fixed disks and are intentionally not offered.')
            drive=check_drive(self.dev[idx])
            if self.ffmpeg_state!='ready' or not self.ffmpeg_paths:
                raise RuntimeError('FFmpeg is not ready. Install it or click Refresh to recheck.')
            if not all(Path(p).is_file() for p in self.ffmpeg_paths):
                self.check_ffmpeg()
                raise RuntimeError('FFmpeg files changed. Wait for the automatic check to finish.')
            selected=self.radio.trim.record
            if selected and not trim_range.matches(selected,source):raise RuntimeError('Source changed since trimming. Reopen TRIM and apply a new range.')
            ff,fp=self.ffmpeg_paths; mode=self.mode.get(); test=self.test.get(); chapters={'15 minutes':15,'5 minutes':5,'30 minutes':30,'Whole movie (split if needed)':0}[self.chapter.get()]
        except Exception as e: messagebox.showerror('Cannot start',str(e)); return
        if not messagebox.askyesno('Confirm USB',f'Copy new converted files to {drive[0]} ({drive[1]})?\nRange: {self.radio.trim.summary()}'+ ('\nTest: first 60 seconds of this range.' if test else '')+'\nNo existing files will be erased.',parent=self.root): return
        self.busy=True; self.cancel.clear(); self.progress.set(0); self.status.set('Reading source video...'); self.toggle(); threading.Thread(target=self.worker,args=(source,drive,ff,fp,mode,test,chapters,selected),daemon=True).start()
    def toggle(self):
        for w in (self.entry,self.browse,self.refreshbtn,self.testbox): w.configure(state='disabled' if self.busy else 'normal')
        labels={'checking':'Checking...', 'ready':'Already installed', 'missing':'Not installed', 'installing':'Installing...'}
        self.ffmpeg_note.configure(text=labels[self.ffmpeg_state])
        self.install.configure(state='normal' if not self.busy and self.ffmpeg_state=='missing' else 'disabled')
        self.go.configure(state='normal' if not self.busy and self.ffmpeg_state=='ready' else 'disabled')
        for w in (self.usb,self.profile,self.ch): w.configure(state='disabled' if self.busy else 'readonly')
        self.stop.configure(state='normal' if self.busy else 'disabled')
        self.radio.trim.set_enabled()
    def worker(self,source,drive,ff,fp,mode,test,chapters,selected=None):
        completed=0; records=[]
        try:
            source_duration,v,a=source_info(probe(fp,source))
            source_start,duration=trim_range.resolve(source,source_duration,selected,test)
            rate,parts,est=make_plan(duration,check_drive(drive)[4],mode,chapters)
            self.q.put(('status',f'{len(parts)} file(s), {rate} kbps video, budget estimate {est/1e9:.2f} GB.'))
            base=safe_name(source.stem)+(' TRIM' if selected else '')+(' TEST' if test else '')
            root=Path(drive[0]); folder=root/base; i=2
            while folder.exists(): folder=root/f'{base} ({i})'; i+=1
            check_drive(drive); folder.mkdir()
            with tempfile.TemporaryDirectory(prefix='Kenwood_') as td:
                for i,(start,seconds) in enumerate(parts,1):
                    if self.cancel.is_set(): raise RuntimeError('Cancelled.')
                    check_drive(drive); temp=Path(td)/'movie.mpg'
                    if shutil.disk_usage(td).free<seconds*(rate+AUDIO)*1000/8*1.2+RESERVE: raise RuntimeError('Not enough temporary space on PC.')
                    self.q.put(('status',f'Encoding part {i}/{len(parts)} at {rate} kbps...'))
                    run_encode(command(ff,source,temp,v,a,source_start+start,seconds,rate,mode),seconds,lambda x:self.q.put(('progress',100*(start+x*seconds)/duration)),self.cancel)
                    validate(fp,temp,mode,seconds)
                    self.q.put(('status',f'Copying verified part {i}/{len(parts)} to USB...'))
                    name=f'{i:03d} {base}.mpg' if len(parts)>1 else base+'.mpg'
                    entry=playback_core.record(temp,mode,seconds,self.cancel); entry['name']=name
                    copy_new(temp,folder/name,drive,self.cancel); completed+=1; records.append(entry); temp.unlink()
                # Publish the manifest only after all chapters have been copied successfully.
                manifest=Path(td)/playback_core.MANIFEST
                playback_core.write_manifest(manifest,records,VERSION)
                copy_new(manifest,folder/playback_core.MANIFEST,drive,self.cancel)
            self.q.put(('done',f'Copied {completed} file(s) to {folder}. Eject the USB safely in Windows.'))
        except Exception as e: self.q.put(('error',f'{e}\n{completed} completed file(s) were kept. Any created folder may remain.'))
    def poll(self):
        if self.installer is not None and self.installer.poll() is not None:
            self.installer=None
            self.check_ffmpeg()
        try:
            while True:
                kind,value=self.q.get_nowait()
                if kind=='ffmpeg_result':
                    self.ffmpeg_checking=False
                    self.set_ffmpeg_state('ready' if value else 'missing',value)
                elif kind=='trim_result': self.radio.trim.result(value)
                elif kind=='progress': self.progress.set(value)
                elif kind=='status': self.status.set(value)
                else:
                    self.busy=False; self.toggle(); self.status.set(value); self.refresh()
                    if kind=='done': self.progress.set(100); messagebox.showinfo('Finished',value)
                    else: messagebox.showerror('Conversion stopped',value)
        except queue.Empty: pass
        self.root.after(150,self.poll)
    def close_shortcut(self,event=None):
        self.close()
        return 'break'
    def close(self):
        if self.busy: messagebox.showinfo('Conversion running','Cancel first and wait for cleanup before closing.',parent=self.root); return
        if not self.radio.player.close():
            messagebox.showinfo('USB player','Stopping playback. Try closing again once it has stopped.',parent=self.root); return
        self.save_settings()
        self.root.destroy()

def smoke_test(root,settings_file):
    """Exercise the real window; exceptions must fail CI without a modal."""
    prefs.save(settings_file,{'profile':'MPEG-1','chapter':'30 minutes','test':False,
                             'colour':'Red','scanlines':False,'brightness':.6,'height':560})
    app=App(root,auto_check=False,settings_file=settings_file)
    root.update_idletasks()
    assert app.mode.get()=='MPEG-1' and app.chapter.get()=='30 minutes' and not app.test.get()
    assert app.radio.accent=='#e5393c' and not app.radio.stripes and app.radio.brightness==.6
    width,height,x,y=app.startup_geometry
    assert (root.winfo_width(),root.winfo_height())==(width,height)
    assert abs(root.winfo_x()-x)<=2 and abs(root.winfo_y()-y)<=2
    app.mode.set('MPEG-2');app.chapter.set('15 minutes');app.test.set(True);app.radio.reset_appearance()
    app.save_settings()
    assert prefs.load(settings_file)['profile']=='MPEG-2'
    assert prefs.load(settings_file)['colour']=='Cyan'
    print('Centered startup and preference restoration verified',flush=True)
    root.geometry('784x700+40+40')
    root.update()
    app.radio.redraw()
    root.update_idletasks()
    assert app.install.instate(['disabled']) and app.go.instate(['disabled'])
    app.set_ffmpeg_state('missing')
    assert app.install.instate(['!disabled']) and app.go.instate(['disabled'])
    app.set_ffmpeg_state('installing')
    assert app.install.instate(['disabled']) and app.go.instate(['disabled'])
    app.set_ffmpeg_state('ready',binaries())
    assert app.install.instate(['disabled']) and app.go.instate(['!disabled'])
    assert app.install.cget('text')=='Install FFmpeg'
    assert app.ffmpeg_note.cget('text')=='Already installed'
    app.busy=True; app.toggle()
    assert app.install.instate(['disabled']) and app.go.instate(['disabled'])
    app.busy=False; app.toggle()
    assert app.install.instate(['disabled']) and app.go.instate(['!disabled'])
    assert f'v{VERSION}' in root.title()
    assert root.overrideredirect()
    if os.name=='nt':
        assert str(root.wm_attributes('-transparentcolor')).lower()=='#ff00ff'
        assert app.radio.c.cget('background')=='#ff00ff'
    print('Window and dependency state verified',flush=True)
    assert set(app.help_tips)==set(HELP_TEXT)
    for key,tip in app.help_tips.items():
        assert tip.message==HELP_TEXT[key]
        assert isinstance(tip.widget,ttk.Label)
        assert tip.widget.cget('style')=='HelpIcon.TLabel'
        assert not tip.widget.bind('<FocusIn>')
        tip.schedule()
        assert tip.pending is not None
        tip.hide()
        assert tip.pending is None
    root.deiconify()
    root.geometry('784x700')
    root.update()
    app.radio.redraw()
    root.update()
    assert len({w.winfo_rootx() for w in (app.entry,app.usb,app.profile,app.ch)})==1
    assert len({app.help_tips[k].widget.winfo_rootx() for k in ('movie','usb','profile','chapters','test')})==1
    install_width=app.install.winfo_width()
    note_width=app.ffmpeg_note.winfo_width()
    for state,label in [('checking','Checking...'),('missing','Not installed'),('installing','Installing...'),('ready','Already installed')]:
        app.set_ffmpeg_state(state)
        root.update_idletasks()
        assert app.ffmpeg_note.cget('text')==label
        assert app.install.cget('text')=='Install FFmpeg'
        assert app.install.winfo_width()==install_width
        assert app.ffmpeg_note.winfo_width()==note_width
    # Real view navigation and geometry, including a non-proportional window.
    for size in ('784x700','620x650','1000x720'):
        root.geometry(size+'+40+40'); root.update_idletasks(); app.radio.redraw(); root.update_idletasks()
        for page in ('video','trim','setup','help','usb'):
            app.radio.show(page); root.update()
            assert app.radio.page==page
            assert abs(784*app.radio.scale/(700*app.radio.scale)-784/700)<1e-9
            for item,widget,x,y,w,h,owner in app.radio.windows:
                assert app.radio.c.itemcget(item,'state')==('normal' if owner==page else 'hidden')
                if owner==page:
                    assert x+w<=644 and y+h<=381
    app.radio.show('trim')
    trim=app.radio.trim
    # Synthetic duration verifies the actual editor without relying on a USB or source file.
    trim.duration=180; trim.in_scale.configure(to=180); trim.out_scale.configure(to=180); trim.set_range(30,120); trim.set_enabled()
    trim.start.set('00:00:45'); trim.end.set('00:02:00'); assert trim.update_from_text()
    assert trim.start_slider.get()==45 and trim.end_slider.get()==120
    trim.full(); assert trim.start_slider.get()==0 and trim.end_slider.get()==180
    app.radio.show('video'); app.radio.player.show_film(); root.update_idletasks()
    assert app.radio.player.image_item is not None
    app.radio.player.flip_overlay(); assert not app.radio.player.overlay
    app.radio.player.fnc(); assert app.radio.player.overlay
    app.radio.player.controls(); app.radio.player.list_view(); root.update_idletasks()
    app.radio.show('usb'); root.update_idletasks()
    import sounddevice
    assert sounddevice.get_portaudio_version()[0]>0
    print('Panel layout, playback controls and audio library verified',flush=True)
    app.radio.colour_var.set('Red'); app.radio.change_colour()
    assert app.radio.accent=='#e5393c'
    app.radio.reset_appearance()
    assert app.radio.accent=='#00bed0'
    app.radio.chapter_step(-1); assert app.chapter.get()=='5 minutes'
    app.radio.chapter_step(1); assert app.chapter.get()=='15 minutes'
    app.mode.set('MPEG-1'); app.radio.auto_profile(); assert app.mode.get()=='MPEG-2'
    root.update()
    tip=app.help_tips['profile']
    tip.widget.event_generate('<Enter>')
    assert tip.pending is not None
    tip.show()
    assert tip.popup is not None and tip.popup.winfo_exists()
    tip.widget.event_generate('<ButtonPress-1>')
    assert tip.popup is None and tip.pending is None
    tip.widget.event_generate('<Enter>')
    tip.show()
    tip.widget.event_generate('<Leave>')
    assert tip.popup is None and tip.pending is None
    print('Tooltip and appearance verified',flush=True)
    # Exercise actual hit regions and ensure closing is blocked during writes.
    from types import SimpleNamespace
    def pointer(x,y,dx=0,dy=0):
        px,py=app.radio.coords([x,y])
        return SimpleNamespace(x=round(px),y=round(py),
                               x_root=root.winfo_rootx()+round(px)+dx,
                               y_root=root.winfo_rooty()+round(py)+dy)
    assert app.radio.pointer_region(pointer(100,15))[0]=='move'
    assert app.radio.pointer_region(pointer(776,690))[0]=='resize'
    assert app.radio.pointer_region(pointer(448,525))[0]=='button'
    moves=[]
    original_move=app.radio.move_window
    app.radio.move_window=lambda x,y:moves.append((x,y))
    try:
        app.radio.click(pointer(100,15))
        app.radio.drag_motion(pointer(100,15,30,20))
        assert moves==[(root.winfo_x()+30,root.winfo_y()+20)], moves
        app.radio.drag_end()
    finally:
        app.radio.move_window=original_move
    assert app.radio.drag is None
    warnings=[]
    original_warning=messagebox.showinfo
    app.busy=True
    try:
        messagebox.showinfo=lambda *args,**kwargs:warnings.append((args,kwargs))
        app.radio.click(pointer(448,525))
        assert len(warnings)==1
        assert root.winfo_exists()
    finally:
        messagebox.showinfo=original_warning
        app.busy=False
    app.radio.click(pointer(448,525))  # real physical power button exits
    # A destroyed Tk application must reject window commands.
    try:
        root.winfo_exists()
    except tk.TclError:
        pass
    else:
        raise AssertionError('OFF OPEN/CLOSE did not destroy the window')

def run_smoke_test():
    import traceback
    log=Path(os.environ.get('KENWOOD_SMOKE_LOG',str(BASE/'smoke-test.log')))
    with log.open('w',encoding='utf-8',buffering=1) as out:
        old_out,old_err=sys.stdout,sys.stderr
        sys.stdout=sys.stderr=out
        root=None
        errors=[]
        try:
            print('Starting GUI smoke test',flush=True)
            root=tk.Tk()
            def callback_error(kind,value,tb):
                errors.append(value)
                traceback.print_exception(kind,value,tb,file=out)
            root.report_callback_exception=callback_error
            with tempfile.TemporaryDirectory(prefix='Kenwood_settings_test_') as td:
                smoke_test(root,Path(td)/'settings.json')
            if errors:raise RuntimeError(f'{len(errors)} Tk callback error(s)')
            print('GUI smoke test passed',flush=True)
            return 0
        except BaseException:
            traceback.print_exc(file=out)
            return 1
        finally:
            if root is not None:
                try:root.destroy()
                except tk.TclError:pass
            sys.stdout,sys.stderr=old_out,old_err

if __name__=='__main__':
    if '--version' in sys.argv:
        if sys.stdout is not None:print(VERSION)
        sys.exit(0)
    if '--smoke-test' in sys.argv:
        sys.exit(run_smoke_test())
    root=tk.Tk()
    App(root); root.mainloop()
