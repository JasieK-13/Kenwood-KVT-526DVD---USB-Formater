"""Non-destructive, single contiguous source range selection."""
import math
import re
from pathlib import Path

def parse_time(text):
    text=text.strip()
    if not re.fullmatch(r'\d+(?::\d{1,2}){0,2}(?:\.\d{1,3})?',text):
        raise ValueError('Use seconds, MM:SS or HH:MM:SS.mmm.')
    parts=text.split(':')
    if len(parts)>1 and any(float(x)>=60 for x in parts[1:]):
        raise ValueError('Minutes and seconds after a colon must be below 60.')
    total=0.
    for part in parts:total=total*60+float(part)
    if not math.isfinite(total):raise ValueError('Invalid time.')
    return total

def format_time(seconds):
    ms=max(0,round(seconds*1000))
    h,ms=divmod(ms,3600000);m,ms=divmod(ms,60000);s,ms=divmod(ms,1000)
    return f'{h:02d}:{m:02d}:{s:02d}'+(f'.{ms:03d}' if ms else '')

def fingerprint(path):
    p=Path(path).resolve(strict=True)
    if not p.is_file():raise ValueError('Choose an existing movie file.')
    st=p.stat()
    return {'path':str(p),'size':st.st_size,'mtime_ns':st.st_mtime_ns}

def normalize_record(raw):
    if not isinstance(raw,dict):return None
    try:
        path=raw['path'];size=raw['size'];mtime=raw['mtime_ns'];start=raw['start'];end=raw['end']
        if not isinstance(path,str) or not path or len(path)>32767 or '\x00' in path:return None
        if type(size) is not int or size<0 or type(mtime) is not int:return None
        if any(type(x) not in (float,int) or not 0<=x<=1e9 for x in (start,end)) or end-start<.2-1e-8:return None
        return dict(path=path,size=size,mtime_ns=mtime,start=float(start),end=float(end))
    except (KeyError,TypeError,ValueError):return None

def matches(record,path):
    if record is None:return False
    try:return all(record[k]==v for k,v in fingerprint(path).items())
    except (OSError,ValueError,RuntimeError):return False

def selection(duration,start=0,end=None,test=False):
    """Return absolute source start and effective duration; test starts at IN."""
    if not math.isfinite(duration) or duration<=0:raise ValueError('Invalid source duration.')
    if end is None:end=duration
    if not all(math.isfinite(x) for x in (start,end)) or start<0 or end>duration+.00051:
        raise ValueError('Trim points are outside the source duration.')
    end=min(end,duration)
    if end<=start or (end-start<.2-1e-8 and (start!=0 or end<duration)):
        raise ValueError('End must be after start (minimum trimmed clip: 0.2 seconds).')
    length=end-start
    return start,min(length,60) if test else length

def resolve(path,duration,record,test=False):
    if record is None:return selection(duration,test=test)
    if not matches(record,path):raise ValueError('Source changed since trimming. Reopen TRIM and select the range again.')
    return selection(duration,record['start'],record['end'],test)
