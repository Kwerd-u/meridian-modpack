import json,tempfile,unittest,copy,hashlib
from pathlib import Path
from qa import patch_options,patch_ipn,expected_contract,apply,localization_contract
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
    def test_localization_contract_metadata_and_assets(self):
        with tempfile.TemporaryDirectory() as t:
            p=Path(t);f=p/'assets/x/lang/ru_ru.json';f.parent.mkdir(parents=True)
            data={'shown':'Текст','comment_id':'not shown','_comment':'metadata','component':{'text':'test'}}
            f.write_text(json.dumps(data),encoding='utf-8')
            d=p/'assets/x/guide/_ru_ru/page.md';d.parent.mkdir(parents=True);d.write_text('Руководство',encoding='utf-8')
            x=localization_contract(p)
            self.assertEqual(x['language'],{'shown':'Текст'})
            self.assertEqual(x['language_metadata'],['_comment','comment_id'])
            self.assertEqual(x['language_components'],['component'])
            self.assertEqual(x['language_assets']['x:lang/ru_ru.json'],hashlib.sha256(f.read_bytes()).hexdigest())
            self.assertIn('x:guide/_ru_ru/page.md',x['language_assets'])
    def test_localization_failure_does_not_hide_game_evidence(self):
        with tempfile.TemporaryDirectory() as t:
            d=Path(t);run='MeridianQA-'+'a'*32
            diag={'run':run,'locale':'ru_ru','selected_packs':['file/Meridian-RU'],'strings_checked':1,'assets_checked':1,
                'string_differences':[{'key':'k','expected':'Русский','actual':'English'}],
                'asset_differences':[],'status':'FAIL'}
            b=json.dumps(diag).encode();(d/'localization-differences.json').write_bytes(b)
            event='LOCALIZATION\t1\t1\t1\t0\tFAIL\t'+hashlib.sha256(b).hexdigest()
            base=['START',event,'FAIL\tlocalization: mismatch','STRUCTURE\t1','NEGATIVE\tq','RECIPE\tr\tp\t1','GRID\tg\tz\t3','QUEST\tq\tx\ty\t2','AUTO_FINISH\t1','FINISH\t1']
            self.write_fixture(d,base)
            p=d/'expected.json';x=json.loads(p.read_text());x.update(language={'k':'Русский'},language_assets={'x:lang/ru_ru.json':'hash'});p.write_text(json.dumps(x))
            r=parse_runtime(d)
            self.assertEqual(r['status'],'FAIL');self.assertEqual(r['quests_passed'],1)
            self.assertEqual(r['recipes_passed'],1);self.assertEqual(r['localization']['string_difference_count'],1)
            self.assertEqual(r['localization']['string_differences'][0]['actual'],'English')
            (d/'localization-differences.json').write_text('{}')
            r=parse_runtime(d);self.assertEqual(r['status'],'FAIL');self.assertEqual(r['quests_passed'],1)
            self.assertIn('hash mismatch',r['localization']['reason'])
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
