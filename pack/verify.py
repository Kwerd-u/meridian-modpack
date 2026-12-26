"""Offline and runtime acceptance for Meridian. No game required for offline checks."""
import argparse, hashlib, json, re, sys, zipfile
from pathlib import Path
from collections import Counter
import guides

ROOT=guides.ROOT
QUESTS=guides.QUESTS
def check(ok,message):
    if not ok: raise ValueError(message)

# FTB emits SNBT with optional commas between consecutive fields and objects.
# Parse the actual bytes rather than matching only quest ids or counting braces.
TOKEN=re.compile(r'\s+|"(?:\\.|[^"\\])*"|[{}\[\]:,]|[^\s{}\[\]:,]+')
def parse_snbt(text):
    toks=[m.group() for m in TOKEN.finditer(text) if not m.group().isspace()]
    pos=0
    def pop(expected=None):
        nonlocal pos
        check(pos<len(toks),'unexpected EOF')
        t=toks[pos];pos+=1
        check(expected is None or t==expected,f'expected {expected}, got {t}')
        return t
    def atom(t):
        if t.startswith('"'): return json.loads(t)
        if t in ('true','false'):return t=='true'
        if re.fullmatch(r'-?\d+',t):return int(t)
        if re.fullmatch(r'-?\d+(?:\.\d+)?[dDfF]',t):return float(t[:-1])
        if re.fullmatch(r'-?\d+(?:\.\d+)?',t):return float(t)
        return t
    def value():
        t=pop()
        if t=='{':
            result={}
            while pos<len(toks) and toks[pos]!='}':
                if toks[pos]==',':pop();continue
                k=atom(pop());pop(':')
                check(k not in result,f'duplicate SNBT key {k}')
                result[k]=value()
            pop('}');return result
        if t=='[':
            result=[]
            while pos<len(toks) and toks[pos]!=']':
                if toks[pos]==',':pop();continue
                result.append(value())
            pop(']');return result
        return atom(t)
    result=value();check(pos==len(toks),'trailing tokens')
    return result

def verify_offline():
    names,lang,chapters_plan,expected,main=guides.build()
    contract=json.loads((ROOT/'pack/qa-quests.json').read_text(encoding='utf-8'))
    check(contract==expected,'generated QA contract stale (run python pack/guides.py)')
    actual={};seen=set();coords=set();chapters={}
    def unique(i):
        check(isinstance(i,str) and re.fullmatch('[0-9A-F]{16}',i) and i not in seen,f'duplicate/invalid id {i}')
        seen.add(i)
    for f in sorted((QUESTS/'chapters').glob('meridian_*.snbt')):
        ch=int(f.stem.split('_')[1]);d=parse_snbt(f.read_text(encoding='utf-8'))
        unique(d['id']);check(d['id']==guides.code(ch),f'chapter ID {f}')
        check(d['order_index']==ch-1,f'wrong chapter order {f}')
        chapters[ch]=len(d['quests'])
        for q in d['quests']:
            i=q['id'];unique(i);xy=(ch,q['x'],q['y']);check(xy not in coords,f'overlapping {xy}');coords.add(xy)
            check(len(q['tasks'])==len(q['rewards'])==1,f'task/reward count {i}')
            t=q['tasks'][0];r=q['rewards'][0];unique(t['id']);unique(r['id'])
            check(t['type']==r['type']=='item',f'non-item contract {i}')
            check(t['item']['count']==r['item']['count']==1,f'invalid stack {i}')
            actual[i]={'id':i,'chapter':ch,'deps':q.get('dependencies',[]),'task':t['id'],'item':t['item']['id'], 'x':q['x'],'y':q['y'],
                'reward':r['id'],'reward_item':r['item']['id'],'reward_count':r.get('count',1)}
    check(len(actual)==len(contract),'quest count mismatch')
    for q in contract:
        a=actual.get(q['id'])
        check(a=={k:q[k] for k in ('id','chapter','deps','task','item','reward','reward_item','reward_count','x','y')},f'quest mismatch {q["key"]}')
    check(set(names.values())<=set(actual) and len(names)==66,'legacy IDs lost')
    main_ids=[q['id'] for q in contract if q['track']=='main']
    check(len(main_ids)==len(main),'main route size')
    for i,qi in enumerate(main_ids):check(actual[qi]['deps']==([main_ids[i-1]] if i else []),'main route is not continuous')
    for q in contract:
        for dep in q['deps']:
            prev=actual[dep]
            if prev['chapter']==q['chapter']:
                dx=abs(prev['x']-q['x']);dy=abs(prev['y']-q['y'])
                check((dx==0 and abs(dy-3.2)<1e-6) or (dy==0 and abs(dx-2.7)<1e-6),'non-adjacent/crossing visible edge '+q['key'])
    check(sum(not q['deps'] for q in contract)==1,'unexpected roots')
    done=set()
    while len(done)<len(actual):
        avail={i for i,q in actual.items() if set(q['deps'])<=done}-done
        check(avail,'cycle or missing dependency');done.update(avail)
    for locale in ('ru_ru','en_us'):
        l=json.loads((QUESTS/'lang'/f'{locale}.snbt').read_text(encoding='utf-8'))
        check(set(l)==set(lang),f'stale localization {locale}')
        for k,v in l.items():check(bool(v),f'empty {locale} {k}')
    # Previous exported registry/recipes/tags are evidence, not a live registry.
    items=set((ROOT/'pack/items').read_text(encoding='utf-8').splitlines())
    recipes=(ROOT/'pack/lab/recipes.tsv').read_text(encoding='utf-8')
    aero=json.loads((ROOT/'pack/lab/aeronautics-recipes.json').read_text(encoding='utf-8'))
    items.update(aero['item_model_ids'])
    tags=(ROOT/'pack/lab/tags.tsv').read_text(encoding='utf-8')
    for q in contract:
        for i in (q['item'],q['reward_item']):
            check(re.fullmatch(r'[a-z0-9_.-]+:[a-z0-9_./-]+',i),f'invalid item id {i}')
            check(i.startswith(('minecraft:','meridian:')) or i in items or f'"{i}"' in recipes or re.search(r'(?:\t|,)'+re.escape(i)+r'(?:,|\n)',tags),f'no snapshot evidence {i}')
    return {'status':'PASS','chapters':len(chapters),'quests':len(actual),'new_quests':len(actual)-66,'ids':len(seen),
        'dependencies':sum(len(q['deps']) for q in contract),'legacy_quests':66,'main_quests':len(main),'practice_quests':len(contract)-len(main),'runtime':'NOT_RUN'}

def parse_runtime(report_dir):
    """Only the current token's report counts; missing/duplicate assertions fail."""
    expected=json.loads((report_dir/'expected.json').read_text(encoding='utf-8'))
    run=(report_dir/'run-id.txt').read_text().strip()
    check(re.fullmatch(r'MeridianQA-[a-f0-9]{32}',run),'bad run id')
    lines=(report_dir/'events.tsv').read_text(encoding='utf-8').splitlines()
    check(lines and lines[0]==f'{run}\tSTART','missing current run start')
    scope=expected.get('scope','FULL')
    check(scope in ('FULL','RECIPES'),'invalid QA scope')
    seen=set();recipes=set();grids=set();processes=set();failed=[];finish=None;auto_finish=None;manual={};manual_total=expected.get("manual_total",3);localization_event=None;blocked={};gates=set();removed=set()
    for line in lines[1:]:
        fields=line.split('\t')
        check(fields[0]==run,'other run in report');kind=fields[1]
        if kind=='QUEST':
            check(len(fields)==6 and fields[2] not in seen,'duplicate or malformed quest')
            want=expected['quests'].get(fields[2]);check(want is not None,'unknown quest')
            check(fields[3]==want['item'] and fields[4]==want['reward_item'] and int(fields[5])==want['reward_count'],'quest item or reward mismatch')
            seen.add(fields[2])
        elif kind=='RECIPE':
            check(len(fields)==5 and fields[2] not in recipes,'duplicate/malformed recipe')
            want=expected['recipes'].get(fields[2]);check(want==[fields[3],int(fields[4])],f'recipe mismatch {fields[2]}')
            recipes.add(fields[2])
        elif kind=='GRID':
            check(len(fields)==5 and fields[2] not in grids,'duplicate/malformed grid')
            want=expected['grid'].get(fields[2]);check(want is not None and [want['item'],want['count']]==[fields[3],int(fields[4])],f'grid mismatch {fields[2]}')
            grids.add(fields[2])
        elif kind=='PROCESS':
            check(len(fields)==5 and fields[2] not in processes,'duplicate/malformed process')
            want=expected.get('processes',{}).get(fields[2]);check(want is not None and [want['item'],want['count']]==[fields[3],int(fields[4])],f'process mismatch {fields[2]}')
            processes.add(fields[2])
        elif kind=='LOCALIZATION':
            check(localization_event is None,'duplicate localization check');localization_event=fields
        elif kind=='GATE':
            check(len(fields)==3 and fields[2] in expected.get('expert_gates',{}) and fields[2] not in gates,'invalid gate assertion')
            gates.add(fields[2])
        elif kind=='REMOVED':
            check(len(fields)==3 and fields[2] in expected.get('removed_recipes',[]) and fields[2] not in removed,'invalid removed assertion')
            removed.add(fields[2])
        elif kind=='BLOCKED':
            check(len(fields)==4 and fields[2] in expected['quests'] and fields[2] not in blocked and fields[2] not in seen,'invalid blocked quest')
            blocked[fields[2]]=fields[3].split(',') if fields[3] else []
        elif kind=='AUTO_FINISH':
            check(auto_finish is None,'duplicate automatic finish');auto_finish=int(fields[2])
        elif kind=='MANUAL':
            step=int(fields[2]);check(auto_finish is not None and step==len(manual)+1 and 1<=step<=manual_total and fields[3] in {'PASS','FAIL','NOT_RUN'},'invalid manual answer');manual[step]=fields[3]
        elif kind=='FAIL':failed.append(' '.join(fields[2:]))
        elif kind=='ABORT':check(line==lines[-1],'data after abort');failed.append('aborted')
        elif kind=='FINISH':
            check(finish is None,'duplicate FINISH');finish=int(fields[2]);check(line==lines[-1],'data after FINISH')
        else:check(kind in {'STRUCTURE','NEGATIVE','RESTART','RECIPE_RECHECK'},f'unknown event {kind}')
    localization={'status':'NOT_RUN' if localization_event is None else 'LEGACY_CHECK'}
    if 'language_assets' in expected:
        # Keep independent quest/recipe evidence even if the localization diagnostic itself failed.
        try:
            check(localization_event is not None and len(localization_event)==8,'missing/malformed localization event')
            data=(report_dir/'localization-differences.json').read_bytes()
            check(hashlib.sha256(data).hexdigest()==localization_event[7],'localization diagnostic hash mismatch')
            d=json.loads(data)
            check(d['run']==run,'localization diagnostic run mismatch')
            checked,strings_bad,assets_checked,assets_bad=map(int,localization_event[2:6])
            check(checked==d['strings_checked']==len(expected['language']),'string check count mismatch')
            check(assets_checked==d['assets_checked']==len(expected['language_assets']),'asset check count mismatch')
            check(strings_bad==len(d['string_differences']) and assets_bad==len(d['asset_differences']),'localization difference count mismatch')
            status='PASS' if d['locale']=='ru_ru' and strings_bad==assets_bad==0 else 'FAIL'
            check(status==d['status']==localization_event[6],'localization status mismatch')
            localization={'status':status,'locale':d['locale'],'selected_packs':d['selected_packs'],
                'strings_checked':checked,'string_difference_count':strings_bad,'assets_checked':assets_checked,
                'asset_difference_count':assets_bad,'string_differences':d['string_differences'][:100],
                'asset_differences':d['asset_differences'][:30],
                'diagnostic_file':'localization-differences.json',
                'excluded_metadata':expected.get('language_metadata',[]),
                'complex_component_keys':expected.get('language_components',[]),
                'conflicting_keys':expected.get('language_conflicts',[])}
            if status!='PASS' and not any(x.startswith('localization:') for x in failed):failed.append('localization FAIL')
        except Exception as exc:
            localization={'status':'FAIL','reason':str(exc)}
            failed.append('localization report: '+str(exc))
    kinds=Counter(line.split('\t')[1] for line in lines)
    common=not failed and not blocked and recipes==set(expected['recipes']) and grids==set(expected["grid"]) and processes==set(expected.get("processes",{})) and gates==set(expected.get("expert_gates",{})) and removed==set(expected.get("removed_recipes",[])) and kinds['LOCALIZATION']==1
    if scope=='RECIPES':
        ok=common and not seen and not manual and finish==auto_finish==0 and kinds['RECIPE_RECHECK']==1 and kinds['STRUCTURE']==kinds['NEGATIVE']==0
        status='PASS' if ok else 'FAIL'
    else:
        ok=common and seen==set(expected['quests']) and finish==auto_finish==len(seen) and all(kinds[k]==1 for k in ('STRUCTURE','NEGATIVE')) and kinds['RECIPE_RECHECK']==0
        manual_ok=len(manual)==manual_total and all(v=='PASS' for v in manual.values())
        status='PASS' if ok and manual_ok else 'NEEDS_MANUAL' if ok and not any(v=='FAIL' for v in manual.values()) else 'FAIL'
    return {'scope':scope,'status':status,'automatic':'PASS' if ok else 'FAIL','localization':localization,'manual':manual,'expert_gates_passed':len(gates),'expert_gates_expected':len(expected.get('expert_gates',{})),'removed_recipes_passed':len(removed),'removed_recipes_expected':len(expected.get('removed_recipes',[])),'process_passed':len(processes),'process_expected':len(expected.get('processes',{})),'grid_passed':len(grids),'grid_expected':len(expected['grid']),
        'unmodelled_routes':expected.get('unmodelled_routes',[]),'blocked_quests':[{ 'id':i,'key':expected['quests'][i].get('key',i),'dependencies':d} for i,d in blocked.items()],'quests_passed':len(seen),'quests_expected':len(expected['quests']),
        'recipes_passed':len(recipes),'recipes_expected':len(expected['recipes']),'failures':failed,
        'manual_required':['визуальные стрелки и книга','практическая работа машин, не только совпадение рецепта','проверка качества перевода в интерфейсах']+(['физическая платформа Aeronautics'] if manual_total>=4 else [])}

def main():
    p=argparse.ArgumentParser();p.add_argument('--runtime',type=Path);p.add_argument('--json',type=Path);a=p.parse_args()
    try: result=parse_runtime(a.runtime) if a.runtime else verify_offline()
    except Exception as exc: result={'status':'FAIL','reason':str(exc)}
    print(json.dumps(result,ensure_ascii=False,indent=2))
    if a.json:a.json.write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    return int(result['status']!='PASS')
if __name__=='__main__':raise SystemExit(main())
