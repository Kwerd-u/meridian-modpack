"""Dedicated-server benchmark. Runs only disposable worlds behind loopback.
Idle registered machinery is NOT an active production simulation.
"""
import argparse, json, os, platform, re, shutil, socket, statistics, subprocess, sys, threading, time, urllib.request, uuid
from pathlib import Path
from datetime import datetime, timezone
import distribution as dist
from publish_qa import gh, safe, atomic_json, lock
ROOT=Path(__file__).resolve().parents[1]
MODS=ROOT/'pack/mods.csv';REPO='Kwerd-u/meridian-modpack';LOADER='21.1.268'
SEED=73619842
# Fixed size, four chunks. Placement is verified in the live registry; cost is idle only.
MACHINES={'create':'create:mechanical_press','mekanism':'mekanism:metallurgic_infuser','ae2':'ae2:drive','industrial':'industrialforegoing:mob_slaughter_factory','ars':'ars_nouveau:imbuement_chamber','powah':'powah:energizing_orb','occultism':'occultism:storage_controller','xnet':'xnet:controller'}

def java21(command):
    p=subprocess.run([command,'-version'],capture_output=True,encoding='utf-8',errors='replace',timeout=15,check=True)
    if not re.search(r'version "21(?:\.|"|\+)',p.stderr+p.stdout):raise ValueError('Java 21 required')
    return command

def argsfile(template):
    return template/'libraries/net/neoforged/neoforge'/LOADER/('win_args.txt' if os.name=='nt' else 'unix_args.txt')

def exact_mods(folder):
    actual={p.name for p in (folder/'mods').glob('*.jar')};pinned=dist.mods_csv(MODS)
    if not actual or dist.OWN not in actual or not any(x.startswith('spark-') for x in actual):raise ValueError('Dedicated modset must contain Meridian and spark')
    if not actual<=pinned.keys():raise ValueError('Unexpected server JARs: '+', '.join(sorted(actual-pinned.keys())))
    for name in actual:
        if dist.sha(folder/'mods'/name)!=pinned[name]['sha512']:raise ValueError('Pinned JAR mismatch: '+name)
    return sorted(actual)

def side_candidates(client):
    pinned=dist.mods_csv(MODS);actual={p.name for p in (client/'mods').glob('*.jar')}
    if actual!=set(pinned):raise ValueError('Client does not match the pinned modset; disarm QA first')
    out={};cache={}
    for name,row in pinned.items():
        if dist.sha(client/'mods'/name)!=row['sha512']:raise ValueError('Pinned JAR mismatch: '+name)
        mod=dist.MODRINTH.fullmatch(row['source'])
        if mod:
            project=mod[1]
            if project not in cache:
                req=urllib.request.Request('https://api.modrinth.com/v2/project/'+project,headers={'User-Agent':'Meridian-Performance/1.0'})
                with urllib.request.urlopen(req,timeout=30) as f:cache[project]=json.load(f)
            side=cache[project].get('server_side','unknown')
            if side not in ('required','optional','unsupported'):raise ValueError('Unclassified server side: '+name+'; provide a reviewed template instead')
            out[name]={'include':side!='unsupported','reason':'Modrinth server_side='+side}
        else:out[name]={'include':True,'reason':'Own mod or CurseForge candidate; needs dedicated boot confirmation'}
    return out

def prepare(client,template,installer,java,eula):
    if template.exists():raise ValueError('Template must be a new directory')
    if not eula:raise ValueError('Read Minecraft EULA; if you agree, pass --accept-eula')
    if not installer.is_file() or installer.name!=f'neoforge-{LOADER}-installer.jar':raise ValueError('Supply official pinned NeoForge installer JAR')
    java21(java);candidates=side_candidates(client)
    template.mkdir(parents=True,exist_ok=False)
    (template/'mods').mkdir();atomic_json(template/'server-mod-candidates.json',candidates)
    for name,row in candidates.items():
        if row['include']:shutil.copy2(client/'mods'/name,template/'mods'/name)
    subprocess.run([java,'-jar',str(installer.resolve()),'--installServer'],cwd=template,timeout=900,check=True)
    if not argsfile(template).is_file():raise ValueError('NeoForge dedicated installer did not produce expected argument file')
    # Install only the actual quest/recipe configuration from this checked-out pack.
    from qa import render_recipe_fixes,recipe_fixes,expert_recipes
    shutil.copytree(ROOT/'config/ftbquests/quests',template/'config/ftbquests/quests')
    script=template/dist.SCRIPT;script.parent.mkdir(parents=True,exist_ok=True);script.write_text(render_recipe_fixes(recipe_fixes(),expert_recipes()['remove']),encoding='utf-8')
    (template/'eula.txt').write_text('eula=true\n');print('Candidate prepared. Runtime compatibility is NOT verified until perf run boots.')

def clone(template,world):
    if not argsfile(template).is_file():raise ValueError('Pinned NeoForge server argument file missing')
    if not (template/'eula.txt').is_file() or 'eula=true' not in (template/'eula.txt').read_text().splitlines():raise ValueError('Dedicated template must have accepted EULA')
    world.mkdir(parents=True,exist_ok=False)
    for folder in ('libraries','mods','config','defaultconfigs','kubejs'):
        if (template/folder).is_dir():shutil.copytree(template/folder,world/folder,ignore=shutil.ignore_patterns('logs','*.log','*.sparkprofile','*.sparkheap','*.jfr'))
    shutil.copy2(template/'eula.txt',world/'eula.txt')
    # Never copy worlds, player data, server.properties, ops, whitelist, or credentials.
    with socket.socket() as sock:sock.bind(('127.0.0.1',0));port=sock.getsockname()[1]
    (world/'server.properties').write_text('\n'.join(['server-ip=127.0.0.1','server-port='+str(port),'online-mode=true','white-list=true','enforce-whitelist=true','enable-rcon=false','enable-query=false','enable-command-block=false','level-name=meridian-perf-world','level-seed='+str(SEED),'view-distance=6','simulation-distance=6','difficulty=normal','max-players=1','spawn-protection=0','sync-chunk-writes=true','pause-when-empty-seconds=-1','']),encoding='ascii')

class Console:
    def __init__(self,cmd,world):
        self.lines=[];self.cv=threading.Condition();self.log=(world/'benchmark-console.log').open('w',encoding='utf-8',newline='\n');self.p=subprocess.Popen(cmd,cwd=world,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,encoding='utf-8',errors='replace',bufsize=1);self.thread=threading.Thread(target=self.read,daemon=True);self.thread.start()
    def read(self):
        for line in self.p.stdout:
            self.log.write(line);self.log.flush()
            with self.cv:self.lines.append(line.rstrip());self.cv.notify_all()
        with self.cv:self.cv.notify_all()
    def wait(self,pattern,start=0,timeout=60):
        deadline=time.monotonic()+timeout;rx=re.compile(pattern,re.I)
        with self.cv:
            while True:
                for line in self.lines[start:]:
                    if rx.search(line):return line
                if self.p.poll() is not None:raise RuntimeError('Server exited before expected response')
                left=deadline-time.monotonic()
                if left<=0:raise TimeoutError('No expected console response: '+pattern)
                self.cv.wait(min(left,1))
    def send(self,cmd):
        if '\n' in cmd or '\r' in cmd:raise ValueError('Invalid console command')
        self.p.stdin.write(cmd+'\n');self.p.stdin.flush()
    def execute(self,cmd,expected,timeout=60):
        start=len(self.lines);self.send(cmd);return self.wait(expected,start,timeout)
    def capture(self,cmd,timeout=30):
        start=len(self.lines);tag='MERIDIAN_PERF_'+uuid.uuid4().hex;self.send(cmd);self.send('say '+tag);self.wait(tag,start,timeout);return list(self.lines[start:])
    def close(self):
        try:
            if self.p.poll() is None:
                try:self.send('stop');self.p.wait(90)
                except (OSError,subprocess.TimeoutExpired):self.p.terminate();self.p.wait(15)
        except subprocess.TimeoutExpired:self.p.kill();self.p.wait()
        finally:
            self.thread.join(10);self.p.stdin.close();self.p.stdout.close();self.log.close()

def tick_number(c):
    line=c.execute('time query gametime',r'The time is \d+')
    return int(re.search(r'The time is (\d+)',line,re.I)[1])

def parse_tps(lines):
    # spark emits one label followed by slash-separated min/median/p95/max for 10s and 1m.
    clean=[re.sub(r'§[0-9a-fk-or]','',x,flags=re.I) for x in lines]
    for i,line in enumerate(clean):
        if re.search(r'tick durations.*(?:95%|95th|95.*ile)',line,re.I):
            candidates=[line.split(':',1)[-1],*clean[i+1:i+5]]
            for row in candidates:
                vals=re.search(r'(\d+(?:\.\d+)?)\s*/\s*(\d+(?:\.\d+)?)\s*/\s*(\d+(?:\.\d+)?)\s*/\s*(\d+(?:\.\d+)?)',row)
                if vals:
                    a,b,c,d=map(float,vals.groups());return {'min_ms':a,'median_ms':b,'p95_ms':c,'max_ms':d}
    return None

def wait_loaded(c,positions,timeout=240):
    deadline=time.monotonic()+timeout
    for x,z in positions:
        while True:
            if any(re.search(r'Test passed',line,re.I) for line in c.capture(f'execute if loaded {x} 300 {z}')):break
            if time.monotonic()>deadline:raise TimeoutError('Force-loaded chunks did not become available')
            time.sleep(1)

def commands(scenario):
    if scenario=='baseline':return []
    if scenario=='chunkgen':return [('forceload add 1600 1600 1727 1727',r'(?:Marked|Added).*64.*chunk')]
    out=[('forceload add 1600 1600 1631 1631',r'(?:Marked|Added).*4.*chunk'),('fill 1600 300 1600 1631 300 1631 minecraft:stone',r'(?:Successfully filled|Filled).*1024')]
    if scenario=='loaded_baseline':return out
    if scenario=='mobs':
        for i in range(48):out.append((f'summon minecraft:villager {1602+i%8*3} 301 {1602+i//8*4} {{Tags:["meridian_perf"],PersistenceRequired:1b}}',r'Summoned new'))
        out.append(('execute if entity @e[type=minecraft:villager,tag=meridian_perf]',r'Test passed.*48'));return out
    kinds=list(MACHINES.values()) if scenario=='mixed_idle' else [MACHINES[scenario]]
    for i,block in enumerate(kinds):
        x=1602+(i%4)*7;z=1602+(i//4)*14
        # 16 actual block entities per kind, no connected inputs/power: IDLE ONLY.
        for j in range(4):
            for k in range(4):
                at=f'{x+j} 301 {z+k}';out.append((f'setblock {at} {block}',r'Changed the block at'));out.append((f'execute if block {at} {block}',r'Test passed'))
    return out

def measure(c,name,wall,seconds,result):
    """Sample while checking chunk readiness, without concurrent console commands."""
    samples=[];until=wall+seconds;next_sample=wall+10
    pending=[];load_deadline=wall+240
    if name=='chunkgen':
        for cmd,expected in commands(name):c.execute(cmd,expected,120)
        pending=[(1600+i*16,1600+j*16) for i in range(8) for j in range(8)]
        result['chunks_expected']=len(pending);result['chunks_confirmed']=0
    while True:
        now=time.monotonic()
        if pending and now>=load_deadline:raise TimeoutError('Force-loaded chunks did not become available')
        if now>=next_sample or (now>=until and not pending):
            timeout=30 if name!='chunkgen' else min(120,max(1,load_deadline-now)) if pending else 120
            stats=parse_tps(c.capture('spark tps',timeout=timeout))
            if stats:
                samples.append({**stats,'elapsed_s':round(time.monotonic()-wall,2),'phase':'loading_or_verifying' if pending else 'after_load_confirmation' if name=='chunkgen' else 'steady'})
            next_sample=time.monotonic()+10
            if time.monotonic()>=until and not pending:break
        if pending:
            if time.monotonic()>=load_deadline:raise TimeoutError('Force-loaded chunks did not become available')
            x,z=pending.pop(0)
            loaded=any(re.search(r'Test passed',line,re.I) for line in c.capture(f'execute if loaded {x} 300 {z}',timeout=min(30,max(1,load_deadline-time.monotonic()))))
            if time.monotonic()>load_deadline:raise TimeoutError('Force-loaded chunks did not become available')
            if loaded:
                result['chunks_confirmed']+=1
                if not pending:result['load_confirmation_s']=round(time.monotonic()-wall,2)
            else:
                pending.append((x,z));time.sleep(min(1,max(0,load_deadline-time.monotonic())))
        else:
            time.sleep(max(0,min(next_sample,until)-time.monotonic()))
    return samples

def scenario(template,directory,name,java,heap,seconds,extra=None):
    clone(template,directory);start=time.monotonic();c=None;result={'scenario':name,'status':'INCOMPLETE','duration_s':seconds,'workload':'active fixture' if extra else 'idle only' if name in MACHINES or name=='mixed_idle' else name}
    try:
        c=Console([java,'-Xms'+heap,'-Xmx'+heap,'-XX:StartFlightRecording=filename=benchmark.jfr,settings=profile,dumponexit=true','@'+argsfile(directory).relative_to(directory).as_posix(),'nogui'],directory)
        c.wait(r'Done \([\d.]+s\)!',timeout=600);result['startup_s']=round(time.monotonic()-start,2)
        # Chunk generation is measured during placement, while other stages warm up first.
        c.execute('gamerule doMobSpawning false',r'Game ?rule doMobSpawning is now set to: false')
        if name!='chunkgen':
            setup=extra or commands(name)
            for i,(cmd,expected) in enumerate(setup):
                c.execute(cmd,expected,120)
                if i==0 and not extra and name!='baseline':wait_loaded(c,[(1600+i*16,1600+j*16) for i in range(2) for j in range(2)])
            time.sleep(10)
        before=set(directory.rglob('*.sparkprofile'))
        c.execute('spark profiler start',r'profiler.*(?:running|started)|(?:running|started).*profiler',30)
        t0=tick_number(c);wall=time.monotonic();result['measurement_start_utc']=datetime.now(timezone.utc).isoformat()
        samples=measure(c,name,wall,seconds,result)
        t1=tick_number(c);elapsed=time.monotonic()-wall;result['measurement_end_utc']=datetime.now(timezone.utc).isoformat()
        c.send('spark profiler stop --save-to-file');deadline=time.monotonic()+90;profiles=[]
        while time.monotonic()<deadline:
            profiles=[p for p in set(directory.rglob('*.sparkprofile'))-before if p.stat().st_size>0]
            if profiles:break
            if c.p.poll() is not None:break
            time.sleep(1)
        result.update({'observed_ticks':t1-t0,'observed_tps':round((t1-t0)/elapsed,2),'wall_s':round(elapsed,2),'samples':samples,'profile_count':len(profiles)})
        if samples:result['worst_p95_ms']=max(x['p95_ms'] for x in samples);result['worst_max_ms']=max(x['max_ms'] for x in samples)
        if profiles and samples and t1>t0:result['status']='MEASURED';result['budget']='OVER_50MS' if result['worst_p95_ms']>50 or result['observed_tps']<19.5 else 'WITHIN_P95_BUDGET'
        else:result['reason']='Missing valid spark profile, timing sample, or server ticks'
    except (OSError,ValueError,RuntimeError,TimeoutError,subprocess.SubprocessError) as e:result['reason']=safe(e);result['status']='INCOMPLETE'
    finally:
        if c:c.close()
    result['jfr']=jfr_summary(java,directory,result)
    return result

PREFIXES={'Create':('com.simibubi.create',), 'Mekanism':('mekanism.',), 'AE2':('appeng.',), 'Industrial Foregoing':('com.buuz135.industrial',), 'Ars Nouveau':('com.hollingsworth.arsnouveau',), 'Powah':('owmii.powah','me.jddev0.powah'), 'Occultism':('com.github.klikli_dev.occultism',), 'XNet':('mcjty.xnet',), 'Immersive Engineering':('blusunrize.immersiveengineering',)}
def instant(s):return datetime.fromisoformat(s.replace('Z','+00:00'))
def jfr_metrics(events,start,end):
    cpu=[];gc=[];heap=[];owners={};count=0
    for event in events:
        v=event.get('values',{});kind=event.get('type')
        try:when=instant(v['startTime'])
        except (ValueError,TypeError,KeyError):continue
        if not start<=when<=end:continue
        if kind=='jdk.CPULoad':
            a,b=v.get('jvmUser'),v.get('jvmSystem')
            if isinstance(a,(int,float)) and isinstance(b,(int,float)):cpu.append((a+b)*100)
        elif kind=='jdk.GarbageCollection':
            duration=re.fullmatch(r'PT([0-9.]+)S',str(v.get('duration','')))
            if duration:gc.append(float(duration[1])*1000)
        elif kind=='jdk.GCHeapSummary' and isinstance(v.get('heapUsed'),int):heap.append(v['heapUsed'])
        elif kind=='jdk.ExecutionSample' and (v.get('sampledThread') or {}).get('javaName')=='Server thread':
            names=[((f.get('method') or {}).get('type') or {}).get('name','').replace('/','.') for f in (v.get('stackTrace') or {}).get('frames',[])]
            owner=next((k for name in names for k,prefixes in PREFIXES.items() if name.startswith(prefixes)),'other/unattributed')
            owners[owner]=owners.get(owner,0)+1;count+=1
    return {'cpu_mean_pct':round(statistics.mean(cpu),2) if cpu else None,'gc_events':len(gc),'gc_total_ms':round(sum(gc),2),'heap_peak_observed_bytes':max(heap) if heap else None,'server_thread_samples':count,'stack_attribution':dict(sorted(owners.items(),key=lambda x:-x[1]))}

def jfr_summary(java,directory,result):
    source=directory/'benchmark.jfr'
    if not source.is_file() or 'measurement_end_utc' not in result:return {'status':'NOT_RUN'}
    executable=shutil.which(java) or java;jfr=Path(executable).resolve().with_name('jfr.exe' if os.name=='nt' else 'jfr')
    try:
        data=json.loads(subprocess.check_output([str(jfr),'print','--json','--stack-depth','16','--events','jdk.CPULoad,jdk.GarbageCollection,jdk.GCHeapSummary,jdk.ExecutionSample',str(source)],encoding='utf-8',timeout=120))
        metrics=jfr_metrics(data['recording']['events'],instant(result['measurement_start_utc']),instant(result['measurement_end_utc']))
        return {'status':'MEASURED' if metrics['server_thread_samples'] else 'INCOMPLETE',**metrics}
    except (OSError,ValueError,TypeError,KeyError,subprocess.SubprocessError):return {'status':'NOT_RUN'}

def report_body(report):
    rows=['# '+report['run'],'Status: **'+report['status']+'**','Source commit: '+report.get('commit','unknown'),'Seed: '+str(SEED),'Heap: '+report['heap'],'Logical CPUs: '+str(report.get('environment',{}).get('logical_cpus','unknown')),'','| Сценарий | Статус | p95 MSPT (worst sample) | TPS | Старт (с) | Δ к контролю (мс) |','|---|---|---:|---:|---:|---:|']
    for r in report['scenarios']:
        rows.append(f"| {r['scenario']} | {r['status']} {r.get('budget','')} | {r.get('worst_p95_ms','—')} | {r.get('observed_tps','—')} | {r.get('startup_s','—')} | {r.get('p95_delta_ms','—')} |")
    for r in report['scenarios']:
        if r['scenario']=='chunkgen':
            rows.append(f"- chunkgen: confirmed chunks {r.get('chunks_confirmed','—')}/{r.get('chunks_expected','—')}; load confirmation {r.get('load_confirmation_s','—')} s; actual measurement {r.get('wall_s','—')} s. Spark samples are rolling windows, not isolated generation timings.")
        if r.get('reason'):rows.append('- '+r['scenario']+': '+safe(r['reason']))
    rows+=['','## JFR: выборки стека серверного потока (не доля эксклюзивного CPU)']
    for r in report['scenarios']:
        j=r.get('jfr',{});ranking=', '.join(f'{k}: {v}' for k,v in j.get('stack_attribution',{}).items()) or 'нет данных';rows.append(f"- {r['scenario']}: {j.get('status','NOT_RUN')}; CPU mean JVM {j.get('cpu_mean_pct','—')}%; GC {j.get('gc_total_ms','—')} ms; observed heap {j.get('heap_peak_observed_bytes','—')} bytes; {ranking}")
    rows+=['','Без активных производственных шаблонов тесты механизмов измеряют только размещённые незапитанные блоки. Профили spark и логи остаются локально. Результат не является доказательством производительности реального многопользовательского сервера.']
    return '\n'.join(rows)+'\n'

def publish(directory,report):
    title='[Meridian PERF] '+report['run'];receipt=directory/'publication.json'
    with lock(directory/'publish.lock'):
        if receipt.exists():raise ValueError('Publication already attempted; inspect the private issue list before retrying')
        repo=json.loads(gh('repo','view',REPO,'--json','nameWithOwner,isPrivate'))
        if repo.get('nameWithOwner')!=REPO or repo.get('isPrivate') is not True:raise ValueError('Private QA repository required')
        body=directory/'issue-body.md';body.write_text(report_body(report),encoding='utf-8');atomic_json(receipt,{'status':'pending'})
        url=gh('issue','create','--repo',REPO,'--title',title,'--body-file',str(body))
        if not re.fullmatch(r'https://github\.com/Kwerd-u/meridian-modpack/issues/\d+',url):raise ValueError('Issue creation uncertain')
        atomic_json(receipt,{'status':'sent','url':url});print('GitHub:',url)

def suite(template,out,java,heap,seconds,names,no_publish,fixture):
    java21(java);pinned=exact_mods(template)
    if out.resolve().is_relative_to(template.resolve()) or template.resolve().is_relative_to(out.resolve()):raise ValueError('Output and template must be separate folders')
    if fixture:
        # Only a locally reviewed explicit workload; each command needs a matched console response.
        custom=json.loads(fixture.read_text(encoding='utf-8'))
        if not isinstance(custom,list) or not custom or any(not isinstance(x,list) or len(x)!=2 or not all(isinstance(s,str) and s for s in x) for x in custom):raise ValueError('Fixture must contain [command, expected regex] pairs')
        for _,regex in custom:re.compile(regex)
    else:custom=None
    out.mkdir(parents=True,exist_ok=True)
    size=sum(p.stat().st_size for folder in ('libraries','mods','config','defaultconfigs','kubejs') for p in (template/folder).rglob('*') if p.is_file())
    estimate=len(names)*(size+1024**3)
    if shutil.disk_usage(out).free<estimate:raise ValueError('Insufficient free disk for isolated scenario copies (estimated %.1f GiB)'%(estimate/1024**3))
    directory=out/('MeridianPERF-'+uuid.uuid4().hex);directory.mkdir(parents=True,exist_ok=False)
    try:commit=dist.run('git','-C',str(ROOT),'rev-parse','HEAD') if not dist.run('git','-C',str(ROOT),'status','--porcelain') else 'unknown'
    except Exception:commit='unknown'
    report={'run':directory.name,'status':'INCOMPLETE','commit':commit,'heap':heap,'seed':SEED,'mods':pinned,'environment':{'os':platform.system(),'architecture':platform.machine(),'logical_cpus':os.cpu_count(),'java':'21'},'scenarios':[]}
    try:
        for name in names:
            print('Benchmark:',name,flush=True);r=scenario(template,directory/name,name,java,heap,seconds,custom if name=='active_fixture' else None);report['scenarios'].append(r);atomic_json(directory/'report.json',report)
    finally:
        by_name={r['scenario']:r for r in report['scenarios']}
        for r in report['scenarios']:
            control=by_name.get('loaded_baseline' if r['scenario'] in (*MACHINES,'mixed_idle','mobs') else 'baseline',{})
            if r['scenario'] not in ('baseline','loaded_baseline','active_fixture') and 'worst_p95_ms' in control and 'worst_p95_ms' in r:r['p95_delta_ms']=round(r['worst_p95_ms']-control['worst_p95_ms'],2)
        report['status']='MEASURED' if len(report['scenarios'])==len(names) and all(r['status']=='MEASURED' for r in report['scenarios']) else 'INCOMPLETE';atomic_json(directory/'report.json',report);print('Report:',directory/'report.json')
        if not no_publish:
            try:publish(directory,report)
            except Exception as e:print('Publication NOT confirmed:',safe(e))
    return report['status']=='MEASURED'

def main():
    p=argparse.ArgumentParser();p.add_argument('action',choices=['prepare','run']);p.add_argument('--template',type=Path,default=ROOT/'.meridian-server-template');p.add_argument('--instance',type=Path);p.add_argument('--installer',type=Path);p.add_argument('--java',default='java');p.add_argument('--accept-eula',action='store_true');p.add_argument('--out',type=Path,default=ROOT/'.meridian-perf');p.add_argument('--heap',default='6G');p.add_argument('--seconds',type=int,default=60);p.add_argument('--scenarios',nargs='+',choices=['baseline','loaded_baseline','chunkgen','mobs',*MACHINES,'mixed_idle','active_fixture']);p.add_argument('--fixture',type=Path);p.add_argument('--no-publish',action='store_true');a=p.parse_args()
    if a.action=='prepare':
        from qa import locate,default_instance
        if not a.installer:raise ValueError('Supply --installer with the official NeoForge installer')
        prepare(locate(a.instance or default_instance()),a.template.resolve(),a.installer,a.java,a.accept_eula);return 0
    if not re.fullmatch(r'[1-9]\d*[MGmg]',a.heap) or not 30<=a.seconds<=600:raise ValueError('Valid JVM heap and 30–600 seconds required')
    names=a.scenarios or ['baseline','loaded_baseline','chunkgen','mobs',*MACHINES,'mixed_idle'];
    if len(set(names))!=len(names) or ('active_fixture' in names and not a.fixture):raise ValueError('Unique scenarios; active_fixture requires --fixture')
    return 0 if suite(a.template.resolve(),a.out.resolve(),a.java,a.heap,a.seconds,names,a.no_publish,a.fixture) else 1
if __name__=='__main__':
    try:sys.exit(main())
    except (ValueError,OSError,RuntimeError,subprocess.SubprocessError) as e:print('PERF NOT RUN:',safe(e),file=sys.stderr);sys.exit(1)
