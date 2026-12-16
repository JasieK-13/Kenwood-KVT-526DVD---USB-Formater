import tempfile
import unittest
from pathlib import Path
import threading
from unittest.mock import patch
import trim_range as tr
import preferences as prefs
import KenwoodConverter as k

class TrimTests(unittest.TestCase):
    def test_times(self):
        self.assertEqual(tr.parse_time('1:02:03.500'),3723.5)
        self.assertEqual(tr.parse_time('3:30'),210)
        self.assertEqual(tr.parse_time('25.125'),25.125)
        self.assertEqual(tr.format_time(3723.5),'01:02:03.500')
        for x in ('-5','1:60','1:2:70','NaN','inf','1.1234',''):
            with self.assertRaises(ValueError):tr.parse_time(x)
    def test_ranges(self):
        self.assertEqual(tr.selection(3600,300,1200),(300,900))
        self.assertEqual(tr.selection(3600,300,1200,True),(300,60))
        self.assertEqual(tr.selection(3600,300,320,True),(300,20))
        self.assertEqual(tr.selection(20,test=True),(0,20))
        for lo,hi in [(20,10),(-1,10),(0,100),(10,10.01),(float('nan'),12)]:
            with self.assertRaises(ValueError):tr.selection(60,lo,hi)
    def test_persist_and_source_change(self):
        with tempfile.TemporaryDirectory() as td:
            source=Path(td)/'movie.mp4';source.write_bytes(b'video')
            record=dict(tr.fingerprint(source),start=10,end=30)
            path=Path(td)/'settings.json'
            self.assertTrue(prefs.save(path,{'trim':record}))
            self.assertEqual(prefs.load(path)['trim'],record)
            self.assertEqual(tr.resolve(source,60,record),(10,20))
            source.write_bytes(b'changed source')
            with self.assertRaises(ValueError):tr.resolve(source,60,record)
    def test_worker_offsets_progress_and_manifest(self):
        with tempfile.TemporaryDirectory() as td:
            root=Path(td);source=root/'movie.mp4';source.write_bytes(b'video')
            drive=('dummy','USB','FAT32',1,1_000_000_000)
            drive=(str(root),)+drive[1:]
            selected=dict(tr.fingerprint(source),start=60,end=700)
            app=type('FakeApp',(),{})()
            import queue
            app.q=queue.Queue();app.cancel=threading.Event()
            calls=[]
            def encode(args,seconds,report,cancel):
                calls.append((float(args[args.index('-ss')+1]),seconds))
                Path(args[-1]).write_bytes(b'mpg');report(1)
            def copy(src,dest,*args):dest.write_bytes(src.read_bytes())
            with patch.object(k,'probe',return_value={}),patch.object(k,'source_info',return_value=(1000,{'index':0},{'index':1})),patch.object(k,'check_drive',return_value=drive),patch.object(k,'run_encode',side_effect=encode),patch.object(k,'validate'),patch.object(k,'copy_new',side_effect=copy),patch.object(k.shutil,'disk_usage',return_value=type('Space',(),{'free':10**10})()):
                k.App.worker(app,source,drive,'ff','fp','MPEG-2',False,5,selected)
            self.assertEqual(calls,[(60.,300),(360.,300),(660.,40)])
            events=list(app.q.queue)
            self.assertEqual(events[-1][0],'done')
            self.assertAlmostEqual([v for n,v in events if n=='progress'][-1],100)
            self.assertTrue((root/'movie TRIM'/'KENWOOD_PLAYBACK.json').exists())

    def test_actual_middle_clip(self):
        import subprocess
        ff,fp=k.binaries()
        with tempfile.TemporaryDirectory() as td:
            source=Path(td)/'three_colours.mp4';out=Path(td)/'trim.mpg'
            args=[ff,'-v','error','-y']
            for colour in ('red','green','blue'):
                args+=['-f','lavfi','-i',f'color=c={colour}:s=320x180:r=25:d=2']
            args+=['-filter_complex','[0:v][1:v][2:v]concat=n=3:v=1:a=0[v]','-map','[v]',
                   '-c:v','libx264','-pix_fmt','yuv420p',str(source)]
            subprocess.run(args,check=True,timeout=30)
            duration,video,audio=k.source_info(k.probe(fp,source))
            lo,length=tr.selection(duration,2.25,3.75)
            k.run_encode(k.command(ff,source,out,video,audio,lo,length,1000,'MPEG-2'),length,lambda _:None,threading.Event())
            actual,_,_=k.source_info(k.probe(fp,out))
            self.assertLess(abs(actual-length),.25)
            raw=subprocess.run([ff,'-v','error','-i',str(out),'-an','-vf','scale=1:1','-pix_fmt','rgb24','-f','rawvideo','pipe:1'],
                               capture_output=True,check=True,timeout=30).stdout
            self.assertGreater(len(raw),30)
            self.assertEqual(len(raw)%3,0)
            for r,g,b in zip(raw[::3],raw[1::3],raw[2::3]):
                self.assertGreater(g,r+30)
                self.assertGreater(g,b+30)
