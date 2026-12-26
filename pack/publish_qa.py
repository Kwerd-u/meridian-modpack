"""Publish the owner's QA result to the exact private Meridian repository."""
import argparse, contextlib, hashlib, json, os, re, subprocess, sys
from pathlib import Path
REPO='Kwerd-u/meridian-modpack'
REPORT_REPO='Kwerd-u/meridian-qa'
RUN=re.compile(r'MeridianQA-[a-f0-9]{32}')
def atomic_json(path,data):
    temp=path.with_name(path.name+'.tmp')
    temp.write_text(json.dumps(data,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    os.replace(temp,path)
@contextlib.contextmanager
def lock(path):
    with path.open('a+b') as f:
        f.seek(0,2)
        if f.tell()==0:f.write(b'0');f.flush()
        f.seek(0)
        if os.name=='nt':
            import msvcrt
            msvcrt.locking(f.fileno(),msvcrt.LK_NBLCK,1)
            try:yield
            finally:f.seek(0);msvcrt.locking(f.fileno(),msvcrt.LK_UNLCK,1)
        else:
            import fcntl
            fcntl.flock(f.fileno(),fcntl.LOCK_EX|fcntl.LOCK_NB)
            try:yield
            finally:fcntl.flock(f.fileno(),fcntl.LOCK_UN)
def gh(*args):
    return subprocess.run(['gh',*args],capture_output=True,encoding='utf-8',errors='replace',timeout=120,check=True).stdout.strip()
def safe(s,limit=500):
    s=str(s).replace('\r',' ').replace('\n',' ').replace('\t',' ')
    s=re.sub(r'(?:[A-Za-z]:[\\/]|/home/|/Users/|/workspace/|/tmp/)[^\s,;]+','[local path]',s)
    s=re.sub(r'https?://\S+','[url]',s)
    s=re.sub(r'(?i)\b(?:ghp_|github_pat_|gho_|ghu_|ghs_|ghr_|sk-)[A-Za-z0-9_-]+','[credential]',s)
    return s[:limit].replace(chr(96),"'").replace('<','‹').replace('>','›')
def body(report,run,revision):
    out=[f'# {run}',f'Status: **{safe(report.get("status","UNKNOWN"),50)}**',f'Automatic: **{safe(report.get("automatic","NOT_RUN"),50)}**',
        f'Source commit: {revision}' if revision else 'Source commit: unknown or edited working tree.',
        'Scope: RECIPE RECHECK (quest and manual acceptance NOT_RUN)' if report.get('scope')=='RECIPES' else 'Scope: FULL',
        '', '| Проверка | PASS | Всего |','|---|---:|---:|']
    for label,a,b in [
        ('Квесты','quests_passed','quests_expected'),('Рецепты Meridian','recipes_passed','recipes_expected'),
        ('Сетки крафта','grid_passed','grid_expected'),('Одновходовые процессы','process_passed','process_expected'),
        ('Отказ старого рецепта (expert)','expert_gates_passed','expert_gates_expected'),('Удалённые обходные рецепты','removed_recipes_passed','removed_recipes_expected')]:
        if a=='quests_passed' and report.get('scope')=='RECIPES':continue
        if isinstance(report.get(a),int) and isinstance(report.get(b),int):out.append(f'| {label} | {report[a]} | {report[b]} |')
    loc=report.get('localization',{})
    out+=['',f'Локализация: **{safe(loc.get("status","NOT_RUN"),30)}**. Строк проверено: {loc.get("strings_checked","?")}, расхождений: {loc.get("string_difference_count","?")}; ресурсов: {loc.get("assets_checked","?")}, расхождений: {loc.get("asset_difference_count","?")}.']
    out+=['','Ручные ответы: '+', '.join(f'{safe(k,20)}={safe(v,20)}' for k,v in report.get('manual',{}).items()) if report.get('manual') else 'Ручные ответы: NOT_RUN']
    if report.get('failures'):
        out+=['','## Ошибки']
        out.extend('- '+safe(x,420) for x in report['failures'][:60])
        if len(report['failures'])>60:out.append(f'- … ещё {len(report["failures"])-60}.')
    elif report.get('reason'):out+=['','## Ошибка запуска',safe(report['reason'])]
    if report.get('blocked_quests'):
        out+=['','## Заблокированные квесты']
        out.extend('- '+safe(x.get('key',x.get('id','?')),100) for x in report['blocked_quests'][:60])
    if loc.get('string_differences'):
        out+=['','## Расхождения перевода (выборка)']
        for d in loc['string_differences'][:30]:
            out.append(f'- {safe(d.get("key"),120)}: ожидалось «{safe(d.get("expected"),180)}»; получено «{safe(d.get("actual"),180)}».')
    if loc.get('asset_differences'):
        out+=['','## Отличающиеся ресурсы (выборка)']
        out.extend('- '+safe(x.get('resource'),150) for x in loc['asset_differences'][:30])
    unmodelled=report.get('unmodelled_routes',[])
    if unmodelled:out+=['',f'Не доказаны статической моделью добычи: {len(unmodelled)} маршрутов.']
    out+=['','Автоматическая публикация локального стенда. Реальная игра, работа многоблочных машин и визуальная часть подтверждаются только соответствующими проверками.']
    s='\n'.join(out)+'\n'
    if len(s.encode())>44000:s=s.encode()[:43000].decode('utf-8',errors='ignore')+'\n\n[Отчёт сокращён.]\n'
    return s
def private_report_repo(preferred=None,client=None):
    """Keep owner's QA private even after explicitly publishing the modpack."""
    client=client or gh
    if preferred is not None and preferred not in (REPO,REPORT_REPO):raise RuntimeError('Invalid saved report destination')
    name=preferred or REPO
    info=json.loads(client('repo','view',name,'--json','nameWithOwner,isPrivate'))
    if info.get('nameWithOwner')!=name:raise RuntimeError('Unexpected report repository')
    if info.get('isPrivate') is True:return name
    if preferred is not None or name!=REPO or info.get('isPrivate') is not False:raise RuntimeError('Report destination must be private: '+name)
    info=json.loads(client('repo','view',REPORT_REPO,'--json','nameWithOwner,isPrivate'))
    if info.get('nameWithOwner')!=REPORT_REPO or info.get('isPrivate') is not True:raise RuntimeError('Report destination must be private: '+REPORT_REPO)
    return REPORT_REPO
def existing(title,repo):
    hits=json.loads(gh('issue','list','--repo',repo,'--state','all','--search',title+' in:title','--limit','30','--json','title,url'))
    matches=[x['url'] for x in hits if x.get('title')==title and x.get('url','').startswith('https://github.com/'+repo+'/issues/')]
    if len(matches)>1:raise RuntimeError('Several GitHub issues with this run ID; refusing duplicate')
    return matches[0] if matches else None
def publish(directory,retry_uncertain=False):
    run=(directory/'run-id.txt').read_text(encoding='utf-8').strip()
    if not RUN.fullmatch(run):raise ValueError('invalid QA run id')
    raw=(directory/'report.json').read_bytes();report=json.loads(raw)
    if report.get('status') not in ('PASS','FAIL','NEEDS_MANUAL'):raise ValueError('invalid QA report status')
    revision=json.loads((directory/'expected.json').read_text(encoding='utf-8')).get('source_commit')
    if not isinstance(revision,str) or not re.fullmatch('[a-f0-9]{40}',revision):revision=None
    sha=hashlib.sha256(raw).hexdigest()
    receipt=directory/'publication.json';title=f'[Meridian QA] {run}'
    with lock(directory/'publish.lock'):
        prev=json.loads(receipt.read_text(encoding='utf-8')) if receipt.exists() else {}
        if prev.get('run')==run and prev.get('status')=='sent':
            if prev.get('sha256')!=sha:raise RuntimeError('This run was already published with a different report; refusing silent overwrite')
            return prev['url']
        # Uncertain writes are never redirected across repositories.
        preferred=prev.get('repo',REPO) if prev.get('status')=='pending' else None
        repo=private_report_repo(preferred)
        found=existing(title,repo)
        if found:
            if prev.get('sha256')!=sha:raise RuntimeError('Existing issue has no matching local pending receipt; refusing duplicate/overwrite')
            atomic_json(receipt,{'run':run,'status':'sent','sha256':sha,'url':found,'repo':repo})
            return found
        if prev.get('status')=='pending' and not retry_uncertain:
            raise RuntimeError('Previous POST was uncertain. Check the issue list; use publish --retry-uncertain only if absent.')
        path=directory/'issue-body.md';path.write_text(body(report,run,revision),encoding='utf-8')
        atomic_json(receipt,{'run':run,'status':'pending','sha256':sha,'repo':repo})
        url=gh('issue','create','--repo',repo,'--title',title,'--body-file',str(path))
        if not re.fullmatch(r'https://github\.com/'+re.escape(repo)+r'/issues/\d+',url):
            raise RuntimeError('Unexpected issue creation response; publication remains pending')
        atomic_json(receipt,{'run':run,'status':'sent','sha256':sha,'url':url,'repo':repo})
        return url
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('directory',type=Path);p.add_argument('--retry-uncertain',action='store_true');a=p.parse_args()
    try: print('GitHub:',publish(a.directory,a.retry_uncertain))
    except Exception as e: print('Publication not confirmed:',safe(e),file=sys.stderr);raise SystemExit(2)
