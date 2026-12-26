import tempfile,unittest,zipfile
from pathlib import Path
from release_aero import NEW,delta,deterministic_zip
class ReleaseAero(unittest.TestCase):
    def test_exact_delta(self):
        old={'base.jar':{'sha512':'a','source':'same'}}
        new={**old,**{n:{'sha512':'b','source':'official'} for n in NEW}}
        self.assertEqual(set(delta(old,new)),NEW)
        for bad in ({**new,'other.jar':{}},{**new,'base.jar':{'sha512':'different'}},{n:v for n,v in new.items() if n!='base.jar'}):
            with self.assertRaises(ValueError):delta(old,bad)
    def test_deterministic_zip(self):
        with tempfile.TemporaryDirectory() as t:
            p=Path(t);files={'z':b'a','a':b'b'}
            deterministic_zip(p/'a.zip',files);deterministic_zip(p/'b.zip',dict(reversed(list(files.items()))))
            self.assertEqual((p/'a.zip').read_bytes(),(p/'b.zip').read_bytes())
            with zipfile.ZipFile(p/'a.zip') as z:self.assertEqual({n:z.read(n) for n in z.namelist()},files)
