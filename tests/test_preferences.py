import tempfile
from pathlib import Path
import unittest
import preferences as p

class PreferencesTests(unittest.TestCase):
    def test_roundtrip(self):
        with tempfile.TemporaryDirectory() as td:
            path=Path(td)/'nested'/'settings.json'
            data=dict(profile='MPEG-1',chapter='30 minutes',test=False,colour='Red',
                      scanlines=False,brightness=.6,movie='C:/movie.mp4',usb=['KENWOOD','FAT32',12345],height=600)
            self.assertTrue(p.save(path,data))
            self.assertEqual(p.load(path),data)
            self.assertTrue(p.save(path,dict(data,colour='Amber')))
            self.assertEqual(p.load(path)['colour'],'Amber')
            self.assertEqual(list(path.parent.iterdir()),[path])
    def test_bad_settings(self):
        with tempfile.TemporaryDirectory() as td:
            path=Path(td)/'settings.json'
            self.assertEqual(p.load(path),p.DEFAULTS)
            path.write_text('{oops',encoding='utf-8')
            self.assertEqual(p.load(path),p.DEFAULTS)
        self.assertEqual(p.normalize({'profile':'bad','chapter':[],'test':'false','colour':{},'usb':['x','NTFS',1]}),p.DEFAULTS)
    def test_usb_identity(self):
        original=('J:\\','KENWOOD','FAT32',42,100)
        same=('H:\\','KENWOOD','FAT32',42,200)
        wrong=('J:\\','KENWOOD','FAT32',43,100)
        key=p.drive_identity(original)
        self.assertEqual(p.selected_index([wrong,same],key),1)
        self.assertEqual(p.selected_index([wrong],key),-1)
        self.assertEqual(p.selected_index([original,same],key),-1)
        self.assertEqual(p.selected_index([wrong],None),0)
        self.assertEqual(p.selected_index([],key),-1)
    def test_centered_proportional_fit(self):
        for work in [(0,0,1920,1040),(0,0,800,560),(100,50,1300,850)]:
            w,h,x,y=p.centered_geometry(work,700)
            l,t,r,b=work
            self.assertLessEqual(abs((x-l)-(r-x-w)),1)
            self.assertLessEqual(abs((y-t)-(b-y-h)),1)
            self.assertLessEqual(abs(w-h*784/700),1)
            self.assertGreaterEqual(x,l);self.assertLessEqual(x+w,r)
            self.assertGreaterEqual(y,t);self.assertLessEqual(y+h,b)
