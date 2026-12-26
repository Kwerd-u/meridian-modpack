import json,tempfile,unittest,copy,hashlib
from unittest.mock import patch
from pathlib import Path
from qa import patch_options,patch_ipn,expected_contract,apply,localization_contract,default_instance,remember_instance,recipe_fixes,render_recipe_fixes,compatibility_fixes,expert_recipes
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
        self.assertIn('["vanilla","mod_resources","moonlight:merged_pack","file/other","file/Meridian-RU"]',r);self.assertIn('lang:ru_ru',r)
        self.assertEqual(patch_options(r),r)
    def test_resource_priority_from_observed_pack_stack(self):
        old='resourcePacks:["vanilla","file/Meridian-RU","mod_resources","moonlight:merged_pack","file/user"]\n'
        r=patch_options(old)
        self.assertIn('["vanilla","mod_resources","moonlight:merged_pack","file/user","file/Meridian-RU"]',r)
        self.assertEqual(patch_options(r),r)
    def test_instance_default_and_remembered_override(self):
        with tempfile.TemporaryDirectory() as t:
            root=Path(t);(root/'pack').mkdir();a=root/'a';a.mkdir();b=root/'b';b.mkdir()
            (root/'pack/qa-defaults.json').write_text(json.dumps({'instance':str(a)}))
            with patch('qa.ROOT',root):
                self.assertEqual(default_instance(),str(a))
                remember_instance(b)
                self.assertEqual(default_instance(),str(b))
    def test_recipe_conflicts(self):
        import routes
        fixes=compatibility_fixes()
        script=render_recipe_fixes(fixes)
        self.assertEqual(len(fixes),4);self.assertEqual(script.count('event.remove'),4)
        for metal,ring in [('iron','iron_ring'),('gold','golden_ring')]:
            key='industrialforegoing:'+metal+'_gear';d=routes.R[key];orig=routes.R['aether:'+ring]
            self.assertEqual(d['pattern'],['P P','   ','P P'])
            self.assertEqual(orig['pattern'],[' # ','# #',' # '])
            self.assertEqual(sum(row.count('P') for row in d['pattern']),4)
            self.assertEqual(d['result']['count'],1)
            # Check every ordinary shaped/shapeless and mekanism-shaped recipe in the pinned snapshot.
            grid=['minecraft:'+metal+'_ingot' if j in [0,2,6,8] else 'minecraft:air' for j in range(9)]
            def matches(r):
                kind=r.get('type')
                if kind in ('minecraft:crafting_shaped','mekanism:mek_data') and 'pattern' in r and 'key' in r:
                    pat=r['pattern'];h=len(pat);w=max(map(len,pat))
                    for mirror in (False,True):
                        for y in range(4-h):
                            for x in range(4-w):
                                ok=True
                                for i,item in enumerate(grid):
                                    yy,xx=divmod(i,3);sym=' '
                                    if x<=xx<x+w and y<=yy<y+h:
                                        row=pat[yy-y].ljust(w);sym=row[w-1-(xx-x) if mirror else xx-x]
                                    if item not in (['minecraft:air'] if sym==' ' else routes.opt(r['key'][sym])):
                                        ok=False;break
                                if ok:return True
                elif kind=='minecraft:crafting_shapeless':
                    ins=r.get('ingredients',[])
                    if len(ins)==4:return all('minecraft:'+metal+'_ingot' in routes.opt(i) for i in ins)
                return False
            self.assertEqual([k for k,r in routes.R.items() if matches(r)],[key])
        for item,output in [('immersiveengineering:raw_silver','immersiveengineering:ingot_silver'),('occultism:raw_silver','occultism:silver_ingot')]:
            for typ in ('minecraft:smelting','minecraft:blasting'):
                matches=[d for d in routes.R.values() if d['type']==typ and item in routes.opt(d['ingredient'])]
                self.assertEqual(len(matches),1);self.assertEqual(matches[0]['result']['id'],output)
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
            self.assertTrue((game/'kubejs/server_scripts/meridian_recipe_conflicts.js').exists())
    def test_expert_continuous_spine_and_layout(self):
        import guides
        names,lang,chapters,records,main=guides.build()
        by={q['key']:q for q in records}
        self.assertEqual(len(records),353);self.assertEqual(len(main),199)
        self.assertEqual(len(chapters),21);self.assertEqual(len(names),66)
        for i,k in enumerate(main):
            self.assertEqual(by[k]['deps'],[by[main[i-1]]['id']] if i else [])
        self.assertEqual(len([q for q in records if q.get('checkpoint')]),12)
        # Main chapters are production stages, not mod-isolated indexes.
        for ch in range(1,13):
            self.assertGreaterEqual(len({q['item'].split(':')[0] for q in chapters[ch]}),2)
        self.assertEqual(verify_offline()['main_quests'],199)
    def test_expert_recipes_and_gates(self):
        import routes
        x=expected_contract();e=expert_recipes();proof=routes.solve()
        self.assertEqual(len(e['overrides']),23)
        self.assertEqual(len(x['expert_gates']),len(e['overrides'])+1)
        self.assertEqual(x['removed_recipes'],['create:sequenced_assembly/precision_mechanism'])
        self.assertNotIn(x['removed_recipes'][0],routes.R)
        self.assertEqual(x['recipe_inputs']['meridian:precision']['type'],'create:sequenced_assembly')
        self.assertEqual(x['recipe_inputs']['meridian:precision']['loops'],5)
        self.assertEqual(x['recipes']['meridian:precision'],['create:precision_mechanism',2])
        for item in ('meridian:blank','meridian:matrix','meridian:coil','meridian:chip','meridian:lens','meridian:heart','meridian:crown'):
            self.assertIn(item,proof)
        self.assertEqual(proof['create:precision_mechanism'][0],'meridian:precision')
        self.assertIn('industrialforegoing:machine_frame_advanced',proof['meridian:heart'][1])
        self.assertIn('appmek:chemical_storage_cell_1k',proof['meridian:heart'][1])
        self.assertIn('arseng:source_storage_cell_1k',proof['meridian:heart'][1])
        for gate in e['overrides']:
            if gate not in x['recipes']:self.assertIn(gate,x['grid'])
        script=render_recipe_fixes(recipe_fixes(),e['remove'])
        self.assertEqual(script.count('event.remove'),len(recipe_fixes())+1)
    def test_expert_gate_examples_and_predecessors(self):
        import routes
        x=expected_contract()
        qs=[q for q in x['quests'].values() if q['track']=='main']
        indexes={}
        for i,q in enumerate(qs):indexes.setdefault(q['item'],i)
        links={
            'mekanismgenerators:heat_generator':['create:copper_sheet','immersiveengineering:wirecoil_copper'],
            'powah:energizing_orb':['mekanism:alloy_infused'],
            'ars_nouveau:imbuement_chamber':['powah:steel_energized'],
            'meridian:blank':['ars_nouveau:manipulation_essence','powah:steel_energized'],
            'meridian:coil':['occultism:spirit_attuned_gem','primalmagick:primalite_ingot'],
            'ae2:charger':['meridian:matrix'],'ae2:inscriber':['meridian:coil'],
            'ae2:drive':['meridian:chip'],'ae2:controller':['meridian:chip'],'ae2:pattern_provider':['meridian:chip'],
            'industrialforegoing:machine_frame_pity':['meridian:chip','immersiveengineering:ingot_steel'],
            'xnet:controller':['ae2:logic_processor'],'modularrouters:modular_router':['ae2:logic_processor'],
            'functionalstorage:storage_controller':['ae2:logic_processor'],
            'create:mechanical_crafter':['meridian:chip'],'create:precision_mechanism':['meridian:coil','create:deployer'],
            'simulated:physics_assembler':['meridian:chip'],
            'meridian:lens':['industrialforegoing:plastic','ae2:logic_processor','simulated:gyroscopic_mechanism'],
            'meridian:heart':['industrialforegoing:machine_frame_advanced','arseng:source_storage_cell_1k','appmek:chemical_storage_cell_1k'],
            'mekanism:pressurized_reaction_chamber':['industrialforegoing:plastic'],
            'mekanism:solar_neutron_activator':['meridian:lens']}
        for target,materials in links.items():
            for item in materials:self.assertLess(indexes[item],indexes[target],(target,item))
        def matches(r,grid):
            t=r.get('type')
            if t in ('minecraft:crafting_shaped','mekanism:mek_data','sophisticatedbackpacks:basic_backpack') and 'pattern' in r and 'key' in r:
                pat=r['pattern'];h=len(pat);w=max(map(len,pat))
                for mirror in (False,True):
                    for y in range(4-h):
                        for xx in range(4-w):
                            ok=True
                            for i,item in enumerate(grid):
                                yy,xi=divmod(i,3);sym=' '
                                if xx<=xi<xx+w and y<=yy<y+h:
                                    row=pat[yy-y].ljust(w);sym=row[w-1-(xi-xx) if mirror else xi-xx]
                                if item not in (['minecraft:air'] if sym==' ' else routes.opt(r['key'][sym])):
                                    ok=False;break
                            if ok:return True
            elif t=='minecraft:crafting_shapeless':
                ins=r.get('ingredients',[]);v=[v for v in grid if v!='minecraft:air']
                if len(ins)!=len(v):return False
                def rec(i,left):
                    if i==len(ins):return True
                    return any(a in routes.opt(ins[i]) and rec(i+1,left[:j]+left[j+1:]) for j,a in enumerate(left))
                return rec(0,v)
            return False
        def output(r):
            o=r.get('result',{});return o.get('id') if isinstance(o,dict) else o
        for key,g in x['expert_gates'].items():
            if g['kind']!='old_grid':continue
            bypass=[k for k,r in routes.R.items() if output(r)==g['item'] and matches(r,g['slots'])]
            self.assertEqual(bypass,[],(key,'old grid still works'))
            if key in x['grid']:
                hits=[(k,output(r)) for k,r in routes.R.items() if matches(r,x['grid'][key]['slots'])]
                self.assertEqual(hits,[(key,g['item'])],(key,'new grid collision'))
    def test_contract(self):
        r=expected_contract()
        self.assertEqual(len(r['recipes']),25);self.assertGreater(len(r['grid']),148);self.assertGreater(len(r['language']),10000)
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
    def test_blocked_quest_is_not_pass(self):
        with tempfile.TemporaryDirectory() as t:
            d=Path(t)
            lines=['START','LOCALIZATION\t1','STRUCTURE\t1','NEGATIVE\tq','RECIPE\tr\tp\t1',
                'GRID\tg\tz\t3','BLOCKED\tq\tparent','AUTO_FINISH\t0','FINISH\t0']
            self.write_fixture(d,lines);r=parse_runtime(d)
            self.assertEqual(r['status'],'FAIL');self.assertEqual(r['quests_passed'],0)
            self.assertEqual(r['blocked_quests'][0]['id'],'q')
    def test_recipe_recheck_separate_scope(self):
        base=['START','LOCALIZATION\t1','RECIPE\tr\tp\t1','GRID\tg\tz\t3','RECIPE_RECHECK','AUTO_FINISH\t0','FINISH\t0']
        with tempfile.TemporaryDirectory() as t:
            d=Path(t)
            self.write_fixture(d,base)
            self.assertEqual(parse_runtime(d)['status'],'FAIL')
            p=d/'expected.json'
            def scoped(lines):
                self.write_fixture(d,lines);x=json.loads(p.read_text());x['scope']='RECIPES';p.write_text(json.dumps(x))
                return parse_runtime(d)
            r=scoped(base)
            self.assertEqual((r['scope'],r['status'],r['quests_passed'],r['manual']),('RECIPES','PASS',0,{}))
            self.assertEqual(scoped([l for l in base if not l.startswith('RECIPE\t')])['status'],'FAIL')
            self.assertEqual(scoped([l for l in base if l!='RECIPE_RECHECK'])['status'],'FAIL')
            self.assertEqual(scoped(base[:-1]+['FAIL\tchanged recipe','FINISH\t0'])['status'],'FAIL')
            self.assertEqual(scoped(base[:-1]+['QUEST\tq\tx\ty\t2','FINISH\t0'])['status'],'FAIL')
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
