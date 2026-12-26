import hashlib,tempfile,unittest
from pathlib import Path
from aero_install import install

class AeroInstall(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.game=Path(self.tmp.name);(self.game/'mods').mkdir()
        self.pins={n:{'sha512':hashlib.sha512(n.encode()).hexdigest()} for n in ('create-aeronautics-bundled-test.jar','sable-neoforge-test.jar')}
    def fetch(self,n,row,path):path.write_bytes(n.encode())
    def test_exact_pins_idempotent(self):
        self.assertEqual(install(self.game,self.pins,self.fetch),2)
        self.assertEqual(install(self.game,self.pins,self.fetch),0)
    def test_bad_second_download_leaves_no_mods(self):
        def fetch(n,row,path):path.write_bytes(n.encode() if n.startswith('create') else b'bad')
        with self.assertRaises(ValueError):install(self.game,self.pins,fetch)
        self.assertFalse(list((self.game/'mods').glob('*.jar')))
    def test_conflicting_local_file_is_untouched(self):
        p=self.game/'mods/sable-neoforge-old.jar';p.write_bytes(b'old')
        with self.assertRaises(ValueError):install(self.game,self.pins,self.fetch)
        self.assertEqual(p.read_bytes(),b'old')
    def test_prior_qa_is_not_disarmed(self):
        p=self.game/'mods/meridianprobe-1.0.0.jar';p.write_bytes(b'probe')
        with self.assertRaises(ValueError):install(self.game,self.pins,self.fetch)
        self.assertEqual(p.read_bytes(),b'probe')
