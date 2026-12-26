"""Install Meridian update and run a fresh-world QA via the owner's installed launcher.
No downloads, no modification of existing saves, no external reporting.
"""
import argparse, csv, hashlib, json, os, re, shutil, subprocess, sys, time, uuid, zipfile
from pathlib import Path
from verify import verify_offline, parse_runtime
from guides import ROOT

PACK='file/Meridian-RU'
IPN=('auto_refill_enable_indicator_icons','auto_refill_enable_horbar_indicator_icons')
def atomic(path,data):
    path.parent.mkdir(parents=True,exist_ok=True)
    tmp=path.with_name(path.name+'.meridian-tmp')
    tmp.write_bytes(data);os.replace(tmp,path)
def dump(path,data):
    atomic(path,(json.dumps(data,ensure_ascii=False,indent=2)+'\n').encode())
def locate(instance):
    p=Path(instance).expanduser().resolve()
    for q in (p,p/'.minecraft',p/'minecraft'):
        if (q/'mods').is_dir():return q
    raise ValueError(f'No installed .minecraft/mods at {p}; pass --instance <path to .minecraft>')
def backup_file(path,game,backup):
    if path.exists():
        target=backup/path.relative_to(game);target.parent.mkdir(parents=True,exist_ok=True)
        if not target.exists():shutil.copy2(path,target)

def default_instance():
    """Repository default for the owner's profile; a successfully used explicit path wins locally."""
    local=ROOT/'pack/qa-local.json'
    if local.is_file():
        value=json.loads(local.read_text(encoding='utf-8')).get('instance')
        if isinstance(value,str) and Path(value).is_dir():return value
    if (ROOT/'mods').is_dir():return str(ROOT)
    defaults=ROOT/'pack/qa-defaults.json'
    if defaults.is_file():
        value=json.loads(defaults.read_text(encoding='utf-8')).get('instance')
        if isinstance(value,str) and Path(value).is_dir():return value
    return str(ROOT)

def remember_instance(game):
    dump(ROOT/'pack/qa-local.json',{'instance':str(game)})

def compatibility_fixes():
    return json.loads((ROOT/'pack/recipe-fixes.json').read_text(encoding='utf-8'))
def expert_recipes():
    return json.loads((ROOT/'pack/expert-recipes.json').read_text(encoding='utf-8'))
def recipe_fixes():
    return {**compatibility_fixes(),**expert_recipes()['overrides']}

def render_recipe_fixes(fixes,removed=()):
    # This file is managed by Meridian only; no third-party JAR is edited.
    lines=['// Generated from pack/recipe-fixes.json and pack/expert-recipes.json. Do not edit by hand.',
           'ServerEvents.recipes(event => {']
    for key in removed:lines.append('  event.remove({id: '+json.dumps(key)+'})')
    for key,value in fixes.items():
        lines.append('  event.remove({id: '+json.dumps(key)+'})')
        lines.append('  event.custom('+json.dumps(value,ensure_ascii=False,separators=(',',':'))+').id('+json.dumps(key)+')')
    lines.append('})')
    return '\n'.join(lines)+'\n'

def patch_options(text):
    lines=text.splitlines()
    def change(key,value):
        for i,line in enumerate(lines):
            if line.startswith(key+':'):lines[i]=key+':'+value;return
        lines.append(key+':'+value)
    old=next((x.split(':',1)[1] for x in lines if x.startswith('resourcePacks:')),'[]')
    packs=json.loads(old)
    if not isinstance(packs,list) or not all(isinstance(x,str) for x in packs):raise ValueError('Malformed resourcePacks')
    # NeoForge inserts required packs that are missing from options at their default positions.
    # The owner's actual resource stack showed mod_resources above our pack.
    # Explicitly place both required built-ins above vanilla and below user packs.
    builtins=('vanilla','mod_resources','moonlight:merged_pack')
    packs=list(builtins)+[x for x in packs if x not in (*builtins,PACK)]+[PACK]
    change('resourcePacks',json.dumps(packs,separators=(',',':'),ensure_ascii=False))
    change('lang','ru_ru')
    return '\n'.join(lines)+'\n'

def patch_ipn(config):
    if not isinstance(config,dict):raise ValueError('invalid IPN root')
    autofill=config.setdefault('AutoRefillSettings',{})
    if not isinstance(autofill,dict):raise ValueError('invalid AutoRefillSettings')
    for key in IPN:
        old=autofill.get(key,{})
        if isinstance(old,dict):autofill[key]={**old,'value':False}
        elif isinstance(old,bool):autofill[key]={'value':False}
        else:raise ValueError(f'invalid IPN value: {key}')
    return config

def apply(game):
    verify_offline()
    backup=game/'.meridian-backups'/(time.strftime('%Y%m%d-%H%M%S')+'-'+uuid.uuid4().hex[:6]) 
    backup.mkdir(parents=True,exist_ok=False)
    options=game/'options.txt'
    # Parse before writes; invalid JSON must not be silently overwritten.
    data=patch_options(options.read_text(encoding='utf-8-sig') if options.exists() else '')
    ipn=game/'config/inventoryprofilesnext/inventoryprofiles.json'
    new=patch_ipn(json.loads(ipn.read_text(encoding='utf-8-sig')) if ipn.exists() else {})
    files=[*ROOT.glob('config/ftbquests/quests/chapters/meridian_*.snbt'),
           *ROOT.glob('config/ftbquests/quests/lang/*.snbt'),
           *ROOT.glob('resourcepacks/Meridian-RU/**/*')]
    for source in files:
        if not source.is_file():continue
        dest=game/source.relative_to(ROOT)
        if source.resolve()==dest.resolve():continue
        backup_file(dest,game,backup);atomic(dest,source.read_bytes())
    # FTB base configs for a fresh instance; do not overwrite existing preferences.
    for source in (ROOT/'config/ftbquests/quests/data.snbt',ROOT/'config/ftbquests/quests/chapter_groups.snbt'):
        dest=game/source.relative_to(ROOT)
        if not dest.exists():atomic(dest,source.read_bytes())
    fixes=game/'kubejs/server_scripts/meridian_recipe_conflicts.js'
    backup_file(fixes,game,backup);atomic(fixes,render_recipe_fixes(recipe_fixes(),expert_recipes()["remove"]).encode())
    backup_file(options,game,backup);backup_file(ipn,game,backup)
    atomic(options,data.encode());dump(ipn,new)
    print('Applied quests/RU/IPN. Backup:',backup)
    return backup

def choose_java(home):
    exe='javac.exe' if os.name=='nt' else 'javac'
    path=Path(home or os.environ.get('JAVA_HOME',''))/'bin'/exe if home or os.environ.get('JAVA_HOME') else None
    if not path or not path.is_file():
        f=shutil.which(exe);path=Path(f) if f else None
    if (not path or not path.is_file()) and os.name=='nt' and not home:
        folders=Path(os.environ.get('ProgramFiles',r'C:\Program Files'))/'Java'
        choices=sorted(folders.glob('jdk-*'),key=lambda p:(not p.name.startswith('jdk-21'),p.name),reverse=False)
        path=next((x/'bin'/exe for x in choices if (x/'bin'/exe).is_file()),None)
    if not path or not path.is_file():raise ValueError('JDK 21+ required; pass --java-home <JDK directory>')
    version=subprocess.check_output([str(path),'-version'],text=True,stderr=subprocess.STDOUT).strip()
    major=re.search(r'javac (\d+)',version)
    if not major or int(major.group(1))<21:raise ValueError('Expected JDK 21+, got '+version)
    return path

def classpath(game,library):
    search=[ROOT/'pack/runtime',game/'pack/runtime',game/'libraries']
    if library:search=[Path(library).resolve()]
    else:
        pinned=[p for p in search if p.is_dir() and any('21.1.268' in str(j) for j in p.rglob('*client.jar'))]
        if pinned:search=pinned
        else:
            for ancestor in game.parents:
                if (ancestor/'libraries').is_dir():search.append(ancestor/'libraries');break
    jars=set(game.glob('mods/*.jar'))
    for folder in dict.fromkeys(search):
        if folder.is_dir():jars.update(folder.rglob('*.jar'))
    jars={p.resolve() for p in jars if p.is_file() and not p.name.endswith(('-installer.jar','-sources.jar','-javadoc.jar')) and p.name!='meridianprobe-1.0.0.jar'}
    patched=[p for p in jars if '21.1.268' in str(p) and p.name.endswith('client.jar')]
    if not patched:raise ValueError('Patched NeoForge 21.1.268 client.jar not found; supply --libraries <runtime/libraries>')
    return patched+sorted(jars-set(patched))
def build_probe(game,directory,java_home,library):
    javac=choose_java(java_home)
    jars=classpath(game,library)
    out=directory/'classes';out.mkdir()
    def quote(s):return '"'+str(s).replace('\\','/').replace('"','\\"')+'"'
    args=directory/'javac.args'
    args.write_text('\n'.join(['-proc:none','--release','21','-encoding','UTF-8','-classpath',
       quote(os.pathsep.join(map(str,jars))),'-d',quote(out),quote(ROOT/'pack/lab/Probe.java')]),encoding='utf-8')
    subprocess.run([str(javac),'@'+str(args)],check=True)
    meta='''modLoader="javafml"
loaderVersion="[4,)"
license="All Rights Reserved"
[[mods]]
modId="meridianprobe"
version="1.0.0"
displayName="Meridian QA (not for normal play)"
'''
    for dep in ('ftbquests','ae2','powah','meridian'):
        meta+=f'\n[[dependencies.meridianprobe]]\nmodId="{dep}"\ntype="required"\nversionRange="[0,)"\nordering="AFTER"\nside="BOTH"\n'
    jar=directory/'meridianprobe-1.0.0.jar'
    with zipfile.ZipFile(jar,'w',zipfile.ZIP_DEFLATED) as z:
        z.writestr('META-INF/neoforge.mods.toml',meta)
        for f in out.rglob('*.class'):z.write(f,f.relative_to(out))
    return jar

def localization_contract(pack):
    """Distinguish source resources, rendered strings and non-display metadata."""
    translations={};conflicting=set();metadata=set();components=set();assets={}
    for f in sorted((pack/'assets').rglob('*')):
        if not f.is_file():continue
        rel=f.relative_to(pack/'assets')
        resource=rel.parts[0]+':'+Path(*rel.parts[1:]).as_posix()
        assets[resource]=hashlib.sha256(f.read_bytes()).hexdigest()
    for f in sorted((pack/'assets').glob('*/lang/ru_ru.json')):
        for k,v in json.loads(f.read_text(encoding='utf-8')).items():
            # These are translator comments/encoding sentinels, not user-facing keys.
            if k.startswith(('_comment','__comment','__support_')) or k in ('comment_id','_mekanism_force_utf8'):
                metadata.add(k);continue
            if not isinstance(v,str):components.add(k);continue
            if k in translations and translations[k]!=v:conflicting.add(k)
            translations[k]=v
    for k in conflicting:translations.pop(k)
    return {'language':translations,'language_conflicts':sorted(conflicting),
        'language_metadata':sorted(metadata),'language_components':sorted(components),'language_assets':assets}

def expected_contract(auto_only=False):
    quests=json.loads((ROOT/'pack/qa-quests.json').read_text(encoding='utf-8'))
    recipes={};recipe_inputs={}
    expert=expert_recipes();fixes=recipe_fixes()
    for f in sorted((ROOT/'pack/Meridian/data/meridian/recipe').glob('*.json')):
        name='meridian:'+f.stem;d=fixes.get(name,json.loads(f.read_text(encoding='utf-8')))
        res=d.get('result',d.get('output',d.get('results')))
        if isinstance(res,list):res=res[0]
        recipes[name]=[res['id'],res.get('count',1)];recipe_inputs[name]=d
    # Verify the four upstream machine recipes by live codec, including random byproducts.
    aero=json.loads((ROOT/'pack/lab/aeronautics-recipes.json').read_text(encoding='utf-8'))['recipes']
    for name in ('simulated:filling/honey_glue','simulated:sequenced_assembly/engine_assembly','simulated:sequenced_assembly/gyroscopic_mechanism','simulated:mechanical_crafting/docking_connector'):
        d=aero[name];res=d.get('result',d.get('results'))
        if isinstance(res,list):res=res[0]
        recipes[name]=[res['id'],res.get('count',1)]
        recipe_inputs[name]={**d,'verification':'upstream_codec'}
    language=localization_contract(ROOT/'resourcepacks/Meridian-RU')
    # The previously observed routes are augmented with the reachable new quest goals.
    # This is static snapshot evidence, not proof of actual gameplay.
    import routes
    solved=routes.solve(); used={}
    def visit(o):
        if o in used or o not in solved:return
        k,ins=solved[o];used[o]=solved[o]
        for x in ins:visit(x)
    for q in quests:visit(q['item'])
    grid={};processes={}
    for o,(k,inputs) in used.items():
        d=routes.R.get(k,{})
        if d.get('type') in ('minecraft:smelting','minecraft:blasting','minecraft:smoking','minecraft:campfire_cooking','create:pressing','mekanism:crushing','mekanism:enriching') and inputs:
            res=d.get('result',d.get('output',d.get('results')))
            if isinstance(res,list):res=res[0]
            count=res.get('count',1) if isinstance(res,dict) else 1
            amount=d.get('input',{}).get('count',1) if isinstance(d.get('input'),dict) else 1
            processes[k]={'item':o,'count':count,'input':inputs[0],'input_count':amount}
        if d.get('type') not in ('minecraft:crafting_shaped','minecraft:crafting_shapeless','sophisticatedbackpacks:basic_backpack','mekanism:mek_data'):continue
        if 'key' in d:
            lookup=dict(zip(d['key'],inputs));lookup[' ']='minecraft:air'
            slots=[lookup[a] for row in d['pattern'] for a in row.ljust(3)]
        else:slots=inputs[:len(d['ingredients'])]
        if len(slots)>9:raise ValueError(f'invalid grid {k}')
        res=d['result']
        grid[k]={'item':o,'count':res.get('count',1) if isinstance(res,dict) else 1,'slots':slots+['minecraft:air']*(9-len(slots))}
    # Positive grids and negative old recipes: each expert gate is checked even if
    # the qualitative route model selected another valid recipe for its ingredients.
    def choose(ingredient):
        options=routes.opt(ingredient)
        return next((v for v in options if v in solved),options[0])
    def slots_for(d):
        if 'key' in d:
            lookup={symbol:choose(v) for symbol,v in d['key'].items()};lookup[' ']='minecraft:air'
            slots=[lookup[a] for row in d['pattern'] for a in row.ljust(3)]
        else:slots=[choose(x) for x in d['ingredients']]
        return slots+['minecraft:air']*(9-len(slots))
    gates={}
    for k,d in fixes.items():
        typ=d['type']
        if typ in ('minecraft:crafting_shaped','minecraft:crafting_shapeless','mekanism:mek_data'):
            result=d['result']
            grid[k]={'item':result['id'],'count':result.get('count',1),'slots':slots_for(d)}
        elif typ in ('minecraft:smelting','minecraft:blasting'):
            result=d['result'];processes[k]={'item':result['id'],'count':result.get('count',1),'input':choose(d['ingredient']),'input_count':1}
        elif k not in recipes:raise ValueError('unsupported override '+k)
        if k not in expert['overrides']:continue
        old=routes.BASE_R[k]
        output=old.get('result',old.get('output',old.get('results')))
        if isinstance(output,list):output=output[0]
        if old['type'] in ('minecraft:crafting_shaped','minecraft:crafting_shapeless','mekanism:mek_data'):
            gates[k]={'kind':'old_grid','item':output['id'],'slots':slots_for(old)}
        elif old['type']=='powah:energizing':
            gates[k]={'kind':'old_orb','item':output['id'],'inputs':[choose(x) for x in old['ingredients']]}
        else:raise ValueError('unsupported old expert gate '+k)
    gates['meridian:lens/previous_expert']={'kind':'old_grid','item':'meridian:lens','slots':slots_for({**expert['overrides']['meridian:lens'],'ingredients':[i for i in expert['overrides']['meridian:lens']['ingredients'] if i.get('item')!='simulated:gyroscopic_mechanism']})}
    for k in ('immersiveengineering:smelting/ingot_silver3','immersiveengineering:smelting/ingot_silver_from_blasting3'):
        d=routes.R[k];result=d['result']
        processes[k]={'item':result['id'],'count':result.get('count',1),'input':d['ingredient']['item'],'input_count':1}
    return {'quests':{q['id']:q for q in quests},'recipes':recipes,'recipe_inputs':recipe_inputs,
        **language,'grid':grid,'processes':processes,'expert_gates':gates,'removed_recipes':expert['remove'],
        'unmodelled_routes':[q['key'] for q in quests if q['item'] not in solved],
        'manual_total':4,'manual_required':not auto_only}

def source_commit():
    try:
        if subprocess.check_output(['git','status','--porcelain','--untracked-files=no'],cwd=ROOT,text=True,stderr=subprocess.DEVNULL).strip():return None
        commit=subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT,text=True,stderr=subprocess.DEVNULL).strip()
        return commit if re.fullmatch('[a-f0-9]{40}',commit) else None
    except Exception:return None

def latest_report(game,run_id=None):
    base=game/'.meridian-qa'
    if run_id:
        if not re.fullmatch(r'MeridianQA-[a-f0-9]{32}',run_id):raise ValueError('Invalid run ID')
        path=base/run_id
        if not (path/'report.json').exists():raise ValueError('Report not found')
        return path
    paths=[p.parent for p in base.glob('MeridianQA-*/report.json')]
    if not paths:raise ValueError('No saved QA report')
    return max(paths,key=lambda p:(p/'report.json').stat().st_mtime_ns)

def publish_if_requested(directory,args):
    if args.no_publish:return
    try:
        from publish_qa import publish
        print('GitHub:',publish(directory,args.retry_uncertain))
    except Exception as e:
        from publish_qa import safe
        print('Publication not confirmed (local report retained):',safe(e),file=sys.stderr)
        print('Retry later: .\\qa.cmd publish')

def prepare(args,game):
    marker=game/'.meridian-qa/active.json'
    testjar=game/'mods/meridianprobe-1.0.0.jar'
    if marker.exists() or testjar.exists():raise ValueError('Prior QA is armed. Run report or disarm with game closed.')
    run='MeridianQA-'+uuid.uuid4().hex;directory=game/'.meridian-qa'/run;directory.mkdir(parents=True)
    atomic(directory/'run-id.txt',(run+'\n').encode())
    revision=source_commit();scope='RECIPES' if getattr(args,'recipe_recheck',False) else 'FULL'
    dump(directory/'expected.json',{'source_commit':revision,'scope':scope})
    try:
        if args.audit:
            from localization.audit import report
            r=report(game/'mods',ROOT/'resourcepacks/Meridian-RU')
            if any(r[k] for k in ('issues','missing_keys','token_mismatches','book_files_missing','book_structure_errors','untranslated_suspects')):
                raise ValueError('Localization/JAR audit failed: '+str({k:len(v) if isinstance(v,list) else v for k,v in r.items()}))
        if not (game/'mods/meridian-1.0.0.jar').is_file():raise ValueError('Meridian bridge JAR is absent')
        contract=expected_contract(args.auto_only);contract['source_commit']=revision
        if getattr(args,'recipe_recheck',False):contract['scope']='RECIPES';contract['manual_required']=False
        if args.fault_test:contract['recipes']['meridian:blank'][1]+=1
        dump(directory/'expected.json',contract)
        jar=build_probe(game,directory,args.java_home,args.libraries)
        apply(game)
        atomic(testjar,jar.read_bytes())
        dump(marker,{'run':run,'auto_only':args.auto_only,'probe_sha256':hashlib.sha256(jar.read_bytes()).hexdigest()})
        print('QA armed:',run)
        return directory
    except Exception as exc:
        # Even a failed compilation or preflight gets a durable report; never fabricate a game PASS.
        result={'scope':scope,'status':'FAIL','automatic':'NOT_RUN','reason':type(exc).__name__+': '+str(exc),'phase':'prepare'}
        dump(directory/'report.json',result)
        print('Report:',directory/'report.json')
        publish_if_requested(directory,args)
        raise

def active(game):
    marker=game/'.meridian-qa/active.json';data=json.loads(marker.read_text(encoding='utf-8'))
    run=data['run']
    if not re.fullmatch(r'MeridianQA-[a-f0-9]{32}',run):raise ValueError('Invalid run id')
    return marker,data,game/'.meridian-qa'/run

def disarm(game):
    marker,data,_=active(game)
    testjar=game/'mods/meridianprobe-1.0.0.jar'
    if testjar.exists():
        if hashlib.sha256(testjar.read_bytes()).hexdigest()!=data['probe_sha256']:raise ValueError('QA jar unexpectedly changed; refusing deletion')
        testjar.unlink()
    marker.unlink()

def launcher(game,explicit):
    instance=game.parent
    if not (instance/'instance.cfg').is_file():raise ValueError('Not a MultiMC/Prism instance; use prepare, then start the game manually.')
    root=instance.parent.parent
    choices=[Path(explicit).resolve()] if explicit else [root/n for n in ('MultiMC.exe','multimc.exe','MultiMC','prismlauncher.exe','PrismLauncher.exe','prismlauncher')]
    for p in choices:
        if p.is_file():return [str(p),'--launch',instance.name],p.parent
    raise ValueError('Launcher not found. Use --launcher <MultiMC.exe> or prepare and launch manually.')

def main():
    os.chdir(ROOT)
    p=argparse.ArgumentParser();p.add_argument('mode',choices=('apply','prepare','run','report','disarm','publish'),nargs='?',default='run')
    p.add_argument('--instance');p.add_argument('--java-home');p.add_argument('--libraries');p.add_argument('--launcher')
    p.add_argument('--fault-test',action='store_true',help='Deliberately wrong expected recipe count (must FAIL)');p.add_argument('--auto-only',action='store_true');p.add_argument('--audit',action=argparse.BooleanOptionalAction,default=True)
    p.add_argument('--recipe-recheck',action='store_true',help='Only live recipes and localization; no quest or manual acceptance')
    p.add_argument('--no-publish',action='store_true');p.add_argument('--retry-uncertain',action='store_true');p.add_argument('--run-id')
    a=p.parse_args()
    try:
        if a.recipe_recheck and a.mode not in ('prepare','run'):raise ValueError('--recipe-recheck requires run or prepare')
        g=locate(a.instance or default_instance())
        if a.instance:remember_instance(g)
        if a.mode=='publish':
            from publish_qa import publish
            print('GitHub:',publish(latest_report(g,a.run_id),a.retry_uncertain));return 0
        if a.mode=='apply':apply(g);return 0
        if a.mode=='disarm':disarm(g);print('QA disarmed, saves retained.');return 0
        if a.mode=='prepare':prepare(a,g);print('Start this profile normally. Use report only after the game closes.');return 0
        if a.mode=='run':
            cmd,cwd=launcher(g,a.launcher);d=prepare(a,g)
            subprocess.Popen(cmd,cwd=cwd)
            print('Waiting for QA. '+('Recipe-only recheck; no manual questions. ' if a.recipe_recheck else 'Answer manual checks in game. ')+'Ctrl+C leaves QA armed; run report after exit.')
            # Launchers may detach. Wait only for this run's explicit final record; don't manufacture PASS.
            limit=time.monotonic()+3600
            while time.monotonic()<limit:
                f=d/'events.tsv'
                if f.exists() and any('\tFINISH\t' in l or l.endswith('\tABORT') for l in f.read_text(encoding='utf-8').splitlines()):break
                time.sleep(2)
            else:raise ValueError('QA did not finish in one hour; inspect game log and run report')
            # Do not remove loaded jars automatically: owner runs report after the client exits.
        else:_,_,d=active(g)
        try:result=parse_runtime(d)
        except Exception as e:
            try:scope=json.loads((d/'expected.json').read_text(encoding='utf-8')).get('scope','FULL')
            except Exception:scope='FULL'
            result={'scope':scope,'status':'FAIL','automatic':'NOT_RUN_OR_INCOMPLETE','reason':str(e)}
        dump(d/'report.json',result)
        print(json.dumps(result,ensure_ascii=False,indent=2))
        print('Report:',d/'report.json')
        publish_if_requested(d,a)
        if a.mode=='report':disarm(g)
        else:print('When client exits: .\\qa.cmd report' if os.name=='nt' else 'When client exits: python pack/qa.py report')
        return int(result['status']!='PASS' and not (a.auto_only and result.get('automatic')=='PASS'))
    except (Exception,KeyboardInterrupt) as e:
        print('QA NOT PASSED:',str(e),file=sys.stderr);return 2

if __name__=='__main__':raise SystemExit(main())
