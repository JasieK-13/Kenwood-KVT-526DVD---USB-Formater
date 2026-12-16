"""Validated local preferences for the Kenwood converter."""
import json
import math
import os
from pathlib import Path
import tempfile
from trim_range import normalize_record

DEFAULTS={'profile':'MPEG-2','chapter':'15 minutes','test':True,'colour':'Cyan',
          'scanlines':True,'brightness':1.0,'movie':'','usb':None,'height':700}

def settings_path():
    return Path(os.environ.get('LOCALAPPDATA') or Path.home()/'.config')/'KenwoodConverter'/'settings.json'

def normalize(raw):
    result=DEFAULTS.copy()
    if not isinstance(raw,dict):return result
    for key,allowed in [('profile',('MPEG-2','MPEG-1')),('chapter',('5 minutes','15 minutes','30 minutes','Whole movie (split if needed)')),('colour',('Cyan','Red','Green','Amber'))]:
        if raw.get(key) in allowed:result[key]=raw[key]
    for key in ('test','scanlines'):
        if type(raw.get(key)) is bool:result[key]=raw[key]
    value=raw.get('brightness')
    if type(value) in (float,int) and abs(value)<=1e10 and math.isfinite(value):result['brightness']=max(.35,min(1.,value))
    value=raw.get('height')
    if type(value) is int:result['height']=max(420,min(1750,value))
    value=raw.get('movie')
    if isinstance(value,str) and len(value)<32768 and '\x00' not in value:result['movie']=value
    usb=raw.get('usb')
    if isinstance(usb,list) and len(usb)==3:
        label,fs,serial=usb
        if isinstance(label,str) and fs in ('FAT','FAT16','FAT32') and type(serial) is int and 0<serial<=0xffffffff:
            result['usb']=[label,fs,serial]
    trim=normalize_record(raw.get('trim'))
    if trim is not None:result['trim']=trim
    return result

def load(path):
    try:return normalize(json.loads(Path(path).read_text(encoding='utf-8')))
    except (OSError,ValueError,UnicodeError):return DEFAULTS.copy()

def save(path,values):
    path=Path(path); temp=None
    try:
        path.parent.mkdir(parents=True,exist_ok=True)
        with tempfile.NamedTemporaryFile(mode='w',encoding='utf-8',dir=path.parent,prefix='settings-',suffix='.tmp',delete=False) as f:
            temp=Path(f.name)
            json.dump(normalize(values),f,ensure_ascii=False,indent=2)
            f.flush();os.fsync(f.fileno())
        os.replace(temp,path)
        return True
    except (OSError,UnicodeError):return False
    finally:
        if temp is not None:
            try:temp.unlink(missing_ok=True)
            except OSError:pass

def drive_identity(drive):
    return normalize({'usb':list(drive[1:4])})['usb']

def selected_index(drives,remembered):
    if remembered is not None:
        matches=[i for i,d in enumerate(drives) if drive_identity(d)==remembered]
        return matches[0] if len(matches)==1 else -1
    return 0 if len(drives)==1 else -1

def centered_geometry(work_area,preferred_height):
    left,top,right,bottom=work_area
    aw=max(1,right-left); ah=max(1,bottom-top)
    height=max(1,min(preferred_height,ah-min(20,ah-1),int((aw-min(20,aw-1))*700/784)))
    width=max(1,round(height*784/700))
    return width,height,left+(aw-width)//2,top+(ah-height)//2

def primary_work_area(root):
    if os.name=='nt':
        try:
            import ctypes
            from ctypes import wintypes
            rect=wintypes.RECT()
            if ctypes.windll.user32.SystemParametersInfoW(0x0030,0,ctypes.byref(rect),0):
                return rect.left,rect.top,rect.right,rect.bottom
        except (OSError,AttributeError):pass
    return 0,0,root.winfo_screenwidth(),root.winfo_screenheight()


def normalize_playback(data):
    result={'volume':18,'normal':False,'repeat':False,'frepeat':False}
    if not isinstance(data,dict):return result
    vol=data.get('volume')
    if type(vol) is int:result['volume']=max(0,min(35,vol))
    for k in ('normal','repeat','frepeat'):
        if type(data.get(k)) is bool:result[k]=data[k]
    key=normalize({'usb':data.get('usb')})['usb']
    if key is not None:
        result['usb']=key
        for k in ('folder','name','sha256'):
            value=data.get(k)
            if isinstance(value,str) and len(value)<1024:result[k]=value
        pos=data.get('position')
        if type(pos) in (int,float) and 0<=pos<=86400*365:result['position']=pos
    return result

def load_playback(path):
    try:return normalize_playback(json.loads(Path(path).read_text(encoding='utf-8')))
    except (OSError,ValueError,UnicodeError):return normalize_playback({})

def save_playback(path,data):
    path=Path(path);temp=None
    try:
        path.parent.mkdir(parents=True,exist_ok=True)
        with tempfile.NamedTemporaryFile(mode='w',encoding='utf-8',dir=path.parent,prefix='playback-',suffix='.tmp',delete=False) as f:
            temp=Path(f.name);json.dump(normalize_playback(data),f);f.flush();os.fsync(f.fileno())
        os.replace(temp,path);return True
    except OSError:return False
    finally:
        if temp is not None:
            try:temp.unlink(missing_ok=True)
            except OSError:pass
