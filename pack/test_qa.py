import json,tempfile,unittest,copy
from pathlib import Path
from qa import patch_options,patch_ipn,expected_contract,apply
from verify import parse_snbt,parse_runtime,verify_offline

class QA(unittest.TestCase):
    def test_graph(self):
        r=verify_offline(); self.assertEqual(r['legacy_quests'],66);self.assertGreater(r['new_quests'],200)
    def test_snbt(self):
        self.assertEqual(parse_snbt('{ a: 2b b: [{id:"X"} {id:"Y"}] }')['b'],[{'id':'X'},{'id':'Y'}])
        with self.assertRaises(ValueError):parse_snbt('{a: 1 a: 2}')
    def test_options(self):
        t='soundCategory_master:0.2\nresourcePacks:["vanilla","file/other"]\nlang:en_us\n'
        r=patch_options(t);self.assertIn('soundCategory_master:0.2',r)
        self.assertIn('["vanilla","file/other","file/Meridian-RU"]',r);self.assertIn('lang:ru_ru',r)
        self.assertEqual(patch_options(r),r)
    def test_ipn(self):
        t={'Features':{'enable_auto_refill':True},'AutoRefillSettings':{'auto_refill_enable_indicator_icons':{'value':True,'keybind':'a'},'refill_armor':True}}
        r=patch_ipn(copy.deepcopy(t));self.assertTrue(r['Features']['enable_auto_refill'])
        self.assertEqual(r['AutoRefillSettings']['auto_refill_enable_indicator_icons'],{'value':False,'keybind':'a'})
        self.assertFalse(r['AutoRefillSettings']['auto_refill_enable_horbar_indicator_icons']['value'])
        self.assertTrue(r['AutoRefillSettings']['refill_armor'])
        self.assertEqual(patch_ipn(r),r)
    def test_apply_preserves_user_files(self):
        with tempfile.TemporaryDirectory() as t:
            game=Path(t);(game/'mods').mkdir();(game/'saves').mkdir();(game/'saves'/'existing').write_text('keep')
            (game/'options.txt').write_text('lang:en_us\nresourcePacks:["vanilla","file/other"]\n')
            ipn=game/'config/inventoryprofilesnext/inventoryprofiles.json';ipn.parent.mkdir(parents=True)
            ipn.write_text(json.dumps({'Features':{'enable_auto_refill':True},'AutoRefillSettings':{'refill_armor':True}}))
            backup=apply(game)
            self.assertEqual((game/'saves'/'existing').read_text(),'keep')
            self.assertIn('file/other',(game/'options.txt').read_text())
            self.assertIn('lang:ru_ru',(game/'options.txt').read_text())
            self.assertTrue(json.loads(ipn.read_text())['AutoRefillSettings']['refill_armor'])
            self.assertTrue((backup/'options.txt').exists())
            self.assertTrue((game/'resourcepacks/Meridian-RU/pack.mcmeta').exists())
            self.assertTrue((game/'config/ftbquests/quests/chapters/meridian_20.snbt').exists())
    def test_contract(self):
        r=expected_contract()
        self.assertEqual(len(r['recipes']),21);self.assertGreater(len(r['grid']),148);self.assertGreater(len(r['language']),10000)
    def write_fixture(self,d,lines):
        run='MeridianQA-'+'a'*32
        (d/'run-id.txt').write_text(run)
        (d/'expected.json').write_text(json.dumps({'quests':{'q':{'item':'x','reward_item':'y','reward_count':2}},'recipes':{'r':['p',1]},'grid':{'g':{'item':'z','count':3}},'manual_required':True}))
        (d/'events.tsv').write_text('\n'.join(run+'\t'+l for l in lines)+'\n')
    def test_parser(self):
        base=['START','LOCALIZATION\t1','STRUCTURE\t1','NEGATIVE\tq','RECIPE\tr\tp\t1','GRID\tg\tz\t3','QUEST\tq\tx\ty\t2','AUTO_FINISH\t1']
        with tempfile.TemporaryDirectory() as t:
            d=Path(t)
            self.write_fixture(d,base+['MANUAL\t1\tPASS','MANUAL\t2\tPASS','MANUAL\t3\tPASS','FINISH\t1'])
            self.assertEqual(parse_runtime(d)['status'],'PASS')
            self.write_fixture(d,base+['FINISH\t1']);self.assertEqual(parse_runtime(d)['status'],'NEEDS_MANUAL')
            self.write_fixture(d,base+['MANUAL\t1\tFAIL','FINISH\t1']);self.assertEqual(parse_runtime(d)['status'],'FAIL')
            self.write_fixture(d,[l for l in base if not l.startswith('RECIPE')]+['FINISH\t1']);self.assertEqual(parse_runtime(d)['status'],'FAIL')
            self.write_fixture(d,base+['QUEST\tq\tx\ty\t2','FINISH\t1'])
            with self.assertRaises(ValueError):parse_runtime(d)
            self.write_fixture(d,base+['FAIL\tunexpected','ABORT']);self.assertEqual(parse_runtime(d)['status'],'FAIL')
if __name__=='__main__':unittest.main()
