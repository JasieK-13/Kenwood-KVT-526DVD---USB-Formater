"""Strict playback catalogue and FFmpeg decoding of converter-produced MPG files.

Manifests document provenance, not a cryptographic signature or proof of
physical receiver compatibility. No original source file is played.
"""
import hashlib
import json
import math
import os
from pathlib import Path
import re
import subprocess
import threading
import queue
from array import array

CAP=1_800_000_000
MANIFEST='KENWOOD_PLAYBACK.json'
CREATE=getattr(subprocess,'CREATE_NO_WINDOW',0)
WIDTH,HEIGHT,FPS=480,234,25

def sha256(path,cancel=None):
    h=hashlib.sha256()
    with Path(path).open('rb') as f:
        while True:
            if cancel is not None and cancel.is_set():raise RuntimeError('Cancelled.')
            chunk=f.read(1024*1024)
            if not chunk:break
            h.update(chunk)
    return h.hexdigest()

def record(path,mode,seconds,cancel=None):
    path=Path(path)
    return {'name':path.name,'size':path.stat().st_size,'sha256':sha256(path,cancel),
            'profile':mode,'duration':round(seconds,6)}

def write_manifest(path,entries,version):
    with Path(path).open('x',encoding='utf-8') as f:
        json.dump({'schema':1,'converter':'Kenwood USB Movie Converter','version':version,'files':entries},f,indent=2)
        f.flush();os.fsync(f.fileno())

def parse_manifest(folder):
    folder=Path(folder)
    file=folder/MANIFEST
    if file.stat().st_size>1024*1024:raise ValueError('Manifest too large.')
    data=json.loads(file.read_text(encoding='utf-8'))
    if not isinstance(data,dict) or data.get('schema')!=1 or data.get('converter')!='Kenwood USB Movie Converter':
        raise ValueError('Not a converter manifest.')
    files=data.get('files')
    if not isinstance(files,list) or not 1<=len(files)<=250:raise ValueError('Invalid chapter list.')
    seen=set()
    for e in files:
        if not isinstance(e,dict):raise ValueError('Invalid chapter.')
        n=e.get('name')
        if not isinstance(n,str) or not n.lower().endswith('.mpg') or Path(n).name!=n or any(k in n for k in ('/', '\\', ':','\x00')) or n.casefold() in seen:
            raise ValueError('Invalid or duplicate filename.')
        seen.add(n.casefold())
        if e.get('profile') not in ('MPEG-1','MPEG-2') or type(e.get('size')) is not int or not 0<e['size']<=CAP:raise ValueError('Invalid profile or size.')
        if not isinstance(e.get('sha256'),str) or not re.fullmatch('[0-9a-f]{64}',e['sha256']):raise ValueError('Invalid checksum.')
        d=e.get('duration')
        if type(d) not in (int,float) or not 0<d<=86400*365:raise ValueError('Invalid duration.')
        path=folder/n
        if path.is_symlink() or path.resolve().parent!=folder.resolve():raise ValueError('File outside movie folder.')
    return files

def catalogue(root,cancel=None):
    root=Path(root)
    result=[]
    for folder in sorted(root.iterdir(),key=lambda f:f.name.casefold()):
        if cancel is not None and cancel.is_set():raise RuntimeError('Cancelled.')
        if not folder.is_dir() or folder.is_symlink() or folder.resolve().parent!=root.resolve():continue
        try:
            entries=parse_manifest(folder)
            result.append({'name':folder.name,'path':folder,'files':entries})
        except (OSError,ValueError,TypeError,KeyError):continue
    return result

def probe_file(ffprobe,path):
    p=subprocess.run([ffprobe,'-v','error','-f','mpeg','-show_format','-show_streams','-of','json',str(path)],
                     capture_output=True,timeout=30,creationflags=CREATE)
    if p.returncode:raise RuntimeError('MPEG stream could not be read.')
    return json.loads(p.stdout)

def inspect(data,e):
    streams=data.get('streams',[])
    vv=[s for s in streams if s.get('codec_type')=='video']
    aa=[s for s in streams if s.get('codec_type')=='audio']
    if len(vv)!=1 or len(aa)!=1 or any(s.get('codec_type') not in ('video','audio','data') for s in streams):
        raise RuntimeError('Expected exactly one video and one audio track.')
    v,a=vv[0],aa[0]; m=e['profile']=='MPEG-2'
    if (v.get('codec_name'),v.get('width'),v.get('height'))!= (('mpeg2video',720,576) if m else ('mpeg1video',352,288)):
        raise RuntimeError('Video codec or resolution does not match converter profile.')
    if m and (v.get('profile')!='Main' or v.get('level')!=8):raise RuntimeError('Unexpected MPEG-2 profile or level.')
    if v.get('pix_fmt')!='yuv420p' or '25/1' not in (v.get('r_frame_rate'),v.get('avg_frame_rate')):raise RuntimeError('Unexpected pixel format or frame rate.')
    if (a.get('codec_name'),a.get('sample_rate'),a.get('channels'))!=('mp3' if m else 'mp2','48000',2):raise RuntimeError('Unexpected audio format.')
    if a.get('bit_rate') and abs(int(a['bit_rate'])-128000)>2000:raise RuntimeError('Unexpected audio bitrate.')
    if v.get('bit_rate') and int(v['bit_rate'])>2000000:raise RuntimeError('Reported video bitrate exceeds 2 Mbps.')
    fmt=data.get('format',{})
    if 'mpeg' not in str(fmt.get('format_name','')).split(','):raise RuntimeError('Not an MPEG program stream.')
    d=float(fmt.get('duration') or v.get('duration') or 0)
    if not math.isfinite(d) or d<=0 or abs(d-e['duration'])>max(2,e['duration']*.01):raise RuntimeError('Duration does not match conversion record.')
    return d

def verify(ffprobe,path,e,cancel=None):
    path=Path(path)
    if path.is_symlink() or path.stat().st_size!=e['size']:raise RuntimeError('File missing or size changed.')
    if sha256(path,cancel)!=e['sha256']:raise RuntimeError('File checksum changed.')
    if cancel is not None and cancel.is_set():raise RuntimeError('Cancelled.')
    return inspect(probe_file(ffprobe,path),e)

def decode_command(ffmpeg,path,offset,profile,normal=False):
    # Decode original converted stream directly. 480x234 is LCD pixel count;
    # its pixels are non-square, so Full uses the complete display.
    vf='scale=480:234:flags=bilinear,setsar=1,format=rgb24'
    if normal:vf='scale=360:234:flags=bilinear,pad=480:234:60:0:black,setsar=1,format=rgb24'
    return [ffmpeg,'-nostdin','-hide_banner','-loglevel','quiet','-xerror','-re','-ss',f'{offset:.3f}',
            '-f','mpeg','-i',str(path),'-map','0:v:0','-an','-vf',vf,'-pix_fmt','rgb24','-f','rawvideo','pipe:1',
            '-map','0:a:0','-vn','-ac','2','-ar','48000','-acodec','pcm_s16le','-f','s16le','pipe:2']

def read_exact(stream,size):
    data=bytearray()
    while len(data)<size:
        part=stream.read(size-len(data))
        if not part:break
        data.extend(part)
    return bytes(data)

class Session:
    """Bounded streaming decoder. Two pipe readers avoid audio/video deadlocks."""
    def __init__(self,ffmpeg,path,offset,profile,normal,volume,check):
        self.args=decode_command(ffmpeg,path,offset,profile,normal)
        self.offset=offset;self.volume=volume;self.check=check
        self.cancel=threading.Event();self.frames=queue.Queue(maxsize=1);self.events=queue.Queue()
        self.process=None;self.audio_error=None;self.thread=threading.Thread(target=self.run,daemon=True)
    def start(self):self.thread.start()
    def stop(self):
        self.cancel.set()
        p=self.process
        if p is not None and p.poll() is None:
            try:p.terminate()
            except OSError:pass
    def alive(self):return self.thread.is_alive()
    def audio(self,p):
        try:
            import sounddevice as sd
            with sd.RawOutputStream(samplerate=48000,channels=2,dtype='int16',blocksize=960) as out:
                while not self.cancel.is_set():
                    data=read_exact(p.stderr,3840)
                    if not data:break
                    data=data[:len(data)//4*4]
                    if not data:break
                    gain=max(0,min(1,self.volume/35))
                    if gain!=1:
                        samples=array('h');samples.frombytes(data)
                        for i,s in enumerate(samples):samples[i]=int(s*gain)
                        data=samples.tobytes()
                    out.write(data)
        except Exception as exc:
            if not self.cancel.is_set():self.audio_error='Audio output failed: '+str(exc)
            self.stop()
    def run(self):
        p=None; sound=None
        try:
            self.check()
            if self.cancel.is_set():return
            p=subprocess.Popen(self.args,stdout=subprocess.PIPE,stderr=subprocess.PIPE,creationflags=CREATE)
            self.process=p
            if self.cancel.is_set():self.stop()
            sound=threading.Thread(target=self.audio,args=(p,),daemon=True);sound.start()
            frame_count=0
            while not self.cancel.is_set():
                raw=read_exact(p.stdout,WIDTH*HEIGHT*3)
                if len(raw)!=WIDTH*HEIGHT*3:break
                frame_count+=1
                if frame_count%25==1:self.check()
                frame=(self.offset+frame_count/FPS,raw)
                try:self.frames.get_nowait()
                except queue.Empty:pass
                try:self.frames.put_nowait(frame)
                except queue.Full:pass
            if not self.cancel.is_set():
                code=p.wait(timeout=10)
                if code or not frame_count:raise RuntimeError('MPEG decoding failed or produced no frames.')
                if sound:sound.join(timeout=5)
                if sound and sound.is_alive():raise RuntimeError('Audio output did not finish.')
                if not self.audio_error:self.events.put(('end',None))
        except Exception as exc:
            if not self.cancel.is_set():self.events.put(('error',str(exc)))
        finally:
            if self.audio_error:self.events.put(('error',self.audio_error))
            self.stop()
            if p is not None:
                try:p.wait(timeout=3)
                except subprocess.TimeoutExpired:p.kill();p.wait()
            if sound:sound.join(timeout=3)
            if p is not None:
                p.stdout.close();p.stderr.close()
            self.events.put(('stopped',None))

def full_decode(ffmpeg,path,cancel):
    """Optional exhaustive decode check; no output files are created."""
    with __import__('tempfile').TemporaryFile() as err:
        p=subprocess.Popen([ffmpeg,'-nostdin','-v','error','-xerror','-f','mpeg','-i',str(path),
            '-map','0:v:0','-map','0:a:0','-f','null','-'],stdout=subprocess.DEVNULL,stderr=err,creationflags=CREATE)
        try:
            while p.poll() is None:
                if cancel.wait(.1):raise RuntimeError('Cancelled.')
            if p.returncode:
                err.seek(0);raise RuntimeError('Decode check failed: '+err.read(1000).decode('utf-8','replace'))
        finally:
            if p.poll() is None:
                p.kill();p.wait()
