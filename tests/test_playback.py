import json
import tempfile
import threading
import unittest
from pathlib import Path
import playback as p
import preferences as prefs

class PlaybackTests(unittest.TestCase):
    def test_catalogue_and_checksum(self):
        with tempfile.TemporaryDirectory() as td:
            root=Path(td);folder=root/'Movie';folder.mkdir()
            f=folder/'001 Movie.mpg';f.write_bytes(b'example')
            entry=p.record(f,'MPEG-2',60)
            p.write_manifest(folder/p.MANIFEST,[entry],'2.2.0')
            (root/'original.mp4').write_bytes(b'original')
            self.assertEqual(p.catalogue(root)[0]['files'],[entry])
            f.write_bytes(b'changed')
            with self.assertRaisesRegex(RuntimeError,'checksum'):p.verify('unused',f,entry)
    def test_reject_manifest_traversal(self):
        with tempfile.TemporaryDirectory() as td:
            folder=Path(td);f=folder/'x.mpg';f.write_bytes(b'x')
            e=p.record(f,'MPEG-1',60);e['name']='../x.mpg'
            p.write_manifest(folder/p.MANIFEST,[e],'2.2.0')
            with self.assertRaises(ValueError):p.parse_manifest(folder)
    def test_profiles(self):
        e={'profile':'MPEG-2','duration':60}
        data={'format':{'format_name':'mpeg','duration':'60'},'streams':[
            {'codec_type':'video','codec_name':'mpeg2video','width':720,'height':576,'profile':'Main','level':8,'pix_fmt':'yuv420p','r_frame_rate':'25/1'},
            {'codec_type':'audio','codec_name':'mp3','sample_rate':'48000','channels':2,'bit_rate':'128000'}]}
        self.assertEqual(p.inspect(data,e),60)
        data['streams'][0]['codec_name']='h264'
        with self.assertRaises(RuntimeError):p.inspect(data,e)
    def test_decode_command(self):
        args=p.decode_command('ffmpeg','converted.mpg',3,'MPEG-2',True)
        self.assertIn('pipe:1',args);self.assertIn('pipe:2',args);self.assertIn('-re',args)
        self.assertIn('converted.mpg',args)
        self.assertIn('pad=480:234', ' '.join(args))
    def test_memory(self):
        with tempfile.TemporaryDirectory() as td:
            path=Path(td)/'playback.json'
            d=dict(usb=['KENWOOD','FAT32',42],folder='Movie',name='a.mpg',sha256='a'*64,position=123.5,volume=12,normal=True,repeat=False,frepeat=True)
            self.assertTrue(prefs.save_playback(path,d));self.assertEqual(prefs.load_playback(path),d)
