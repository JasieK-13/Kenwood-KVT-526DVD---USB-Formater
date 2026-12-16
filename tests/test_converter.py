import math
import tempfile
import threading
import unittest
from pathlib import Path
from unittest.mock import patch
import subprocess
import KenwoodConverter as k
import playback as playback

class DependencyTests(unittest.TestCase):
    def test_ready_pair(self):
        pair=('ffmpeg','ffprobe')
        responses=[subprocess.CompletedProcess([],0,stdout='ffmpeg version test'),
                   subprocess.CompletedProcess([],0,stdout='ffprobe version test')]
        with patch.object(k,'binary_candidates',return_value=iter([pair])), patch.object(k.subprocess,'run',side_effect=responses):
            self.assertEqual(k.binaries(),pair)
    def test_missing_pair(self):
        with patch.object(k,'binary_candidates',return_value=iter([])):
            with self.assertRaises(RuntimeError): k.binaries()
    def test_broken_probe(self):
        responses=[subprocess.CompletedProcess([],0,stdout='ffmpeg version test'),
                   subprocess.CompletedProcess([],1,stdout='')]
        with patch.object(k,'binary_candidates',return_value=iter([('ffmpeg','ffprobe')])), patch.object(k.subprocess,'run',side_effect=responses):
            with self.assertRaises(RuntimeError): k.binaries()
    def test_timeout_falls_back(self):
        pairs=[('badff','badfp'),('ffmpeg','ffprobe')]
        responses=[subprocess.TimeoutExpired('badff',5),
                   subprocess.CompletedProcess([],0,stdout='ffmpeg version test'),
                   subprocess.CompletedProcess([],0,stdout='ffprobe version test')]
        with patch.object(k,'binary_candidates',return_value=iter(pairs)), patch.object(k.subprocess,'run',side_effect=responses):
            self.assertEqual(k.binaries(),pairs[1])

class PlanningTests(unittest.TestCase):
    def test_long_movie(self):
        for free in (1_000_000_000,2_000_000_000,4_000_000_000,8_000_000_000):
            rate,parts,estimate=k.make_plan(10800,free,'MPEG-2',15)
            self.assertLessEqual(estimate,free-k.RESERVE)
            self.assertLessEqual(rate,1800)
            self.assertAlmostEqual(sum(n for _,n in parts),10800)
            self.assertTrue(all(n<=900 for _,n in parts))
    def test_whole_movie_split(self):
        rate,parts,estimate=k.make_plan(14400,8_000_000_000,'MPEG-2',0)
        self.assertGreater(len(parts),1)
        self.assertTrue(all(n*(rate+k.AUDIO)*1000/8*1.12<=k.CAP for _,n in parts))
    def test_invalid(self):
        for d in (0,-1,float('nan'),float('inf')):
            with self.assertRaises(ValueError): k.make_plan(d,8_000_000_000,'MPEG-2',15)
        with self.assertRaises(RuntimeError): k.make_plan(10800,1000,'MPEG-2',15)
    def test_names(self):
        self.assertEqual(k.safe_name('CON'),'Movie_CON')
        self.assertEqual(k.safe_name('a/b:c?'),'a_b_c')
        self.assertEqual(k.safe_name('中文'),'Movie')
    def test_drive_replacement(self):
        with patch.object(k,'drive_info',return_value=('E:\\','USB','FAT32',2,100000000)):
            with self.assertRaises(RuntimeError): k.check_drive(('E:\\','USB','FAT32',1,100000000))
    def test_no_overwrite(self):
        with tempfile.TemporaryDirectory() as td:
            src=Path(td)/'src'; dest=Path(td)/'dest'
            src.write_bytes(b'new'); dest.write_bytes(b'original')
            drive=('E:\\','USB','FAT32',1,100000000)
            with patch.object(k,'check_drive',return_value=drive):
                with self.assertRaises(RuntimeError): k.copy_new(src,dest,drive,threading.Event())
            self.assertEqual(dest.read_bytes(),b'original')
            self.assertEqual(len(list(Path(td).glob('*.tmp'))),0)

class EncodingTests(unittest.TestCase):
    def test_profiles_and_silent_portrait(self):
        ff,fp=k.binaries()
        with tempfile.TemporaryDirectory() as td:
            for silent in (False,True):
                src=Path(td)/('silent.mp4' if silent else 'source.mp4')
                args=[ff,'-v','error','-y','-f','lavfi','-i','testsrc2=size='+('180x320' if silent else '320x180')+':rate=25']
                if not silent: args+=['-f','lavfi','-i','sine=frequency=440:sample_rate=48000']
                args+=['-t','4','-c:v','libx264','-pix_fmt','yuv420p']
                if not silent: args+=['-c:a','aac']
                subprocess.run(args+[str(src)],check=True)
                _,v,a=k.source_info(k.probe(fp,src))
                for mode in ('MPEG-1','MPEG-2'):
                    out=Path(td)/(str(silent)+mode+'.mpg')
                    k.run_encode(k.command(ff,src,out,v,a,1,2,1000,mode),2,lambda _:None,threading.Event())
                    k.validate(fp,out,mode,2)
                    subprocess.run([ff,'-v','error','-xerror','-i',str(out),'-f','null','-'],check=True)
                    entry=playback.record(out,mode,2)
                    self.assertGreater(playback.verify(fp,out,entry),0)
                    playback.full_decode(ff,out,threading.Event())
                    if not silent:
                        # Exercise the same two FFmpeg pipes used by the real player.
                        # CI has no guaranteed physical sound device, so capture PCM.
                        decoded=subprocess.run(playback.decode_command(ff,out,0,mode),
                                               capture_output=True,timeout=25,check=True)
                        frame_size=playback.WIDTH*playback.HEIGHT*3
                        self.assertGreater(len(decoded.stdout),frame_size*25)
                        self.assertEqual(len(decoded.stdout)%frame_size,0)
                        self.assertGreater(len(decoded.stderr),48000*4)
                        self.assertEqual(len(decoded.stderr)%4,0)
                        self.assertTrue(any(decoded.stderr))

if __name__=='__main__': unittest.main()
