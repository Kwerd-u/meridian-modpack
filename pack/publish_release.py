"""Owner-only, resumable first public release. Players never use gh."""
import argparse, base64, hashlib, json, os, re, shutil, subprocess, sys, tempfile, zipfile
from pathlib import Path
import distribution as d
from publish_qa import REPO, REPORT_REPO
from qa import default_instance, locate, verify_offline

ROOT=d.ROOT
UTILITY='Kwerd-u/meridian-start'
OWNER='Kwerd-u'
PYINSTALLER='6.22.3'
PACK_ASSETS=(d.META,d.PAYLOAD,'meridian-bootstrap.zip',d.EXTRA)
UTILITY_ASSETS=('MeridianStart.exe','MeridianStart.exe.sha256','meridian-start-source.zip','install-command.txt','meridian-ftb-import.zip')

def command(*args,timeout=300):
    p=subprocess.run([str(x) for x in args],cwd=ROOT,capture_output=True,encoding='utf-8',errors='replace',timeout=timeout)
    if p.returncode:raise subprocess.CalledProcessError(p.returncode,args,output=p.stdout,stderr=p.stderr)
    return p.stdout.strip()

def gh(*args,timeout=300):return command('gh',*args,timeout=timeout)
def api(path,*args):return json.loads(gh('api',path,*args))
def git(*args):return command('git',*args)
def sha256(path):
    h=hashlib.sha256()
    with path.open('rb') as f:
        for chunk in iter(lambda:f.read(1024*1024),b''):h.update(chunk)
    return h.hexdigest()
def repo_info(repo):
    data=json.loads(gh('repo','view',repo,'--json','nameWithOwner,isPrivate,defaultBranchRef'))
    if data.get('nameWithOwner')!=repo or not isinstance(data.get('isPrivate'),bool):raise ValueError('Unexpected repository identity: '+repo)
    return data

def ensure_repo(repo):
    try:return repo_info(repo)
    except subprocess.CalledProcessError:
        # Never change arbitrary repositories; creation fails safely if it already exists.
        gh('repo','create',repo,'--private','--add-readme')
        return repo_info(repo)

def preflight():
    if gh('api','user','--jq','.login').lower()!=OWNER.lower():raise ValueError('gh must be authorized as '+OWNER)
    if git('branch','--show-current')!='dot/development' or git('status','--porcelain','--untracked-files=no'):raise ValueError('Clean dot/development checkout required')
    commit=git('rev-parse','HEAD')
    actual=gh('api','repos/'+REPO+'/git/ref/heads/dot/development','--jq','.object.sha')
    if actual!=commit:raise ValueError('Checkout is not current dot/development. Pull first.')
    repo_info(REPO)
    return commit

def verify_jars(game):
    verify_offline()
    mods=d.mods_csv(ROOT/'pack/mods.csv')
    if {p.name for p in (game/'mods').glob('*.jar')}!=set(mods):raise ValueError('Installed mods differ from lockfile. Close/disarm QA and reconcile JARs.')
    for name,row in mods.items():
        if d.sha(game/'mods'/name)!=row['sha512']:raise ValueError('Pinned JAR mismatch: '+name)

def installer_command(tag,digest):
    if not d.TAG.fullmatch(tag):raise ValueError('Expected vMAJOR.MINOR.PATCH')
    d.stable_version(tag)
    if not re.fullmatch('[a-f0-9]{64}',digest):raise ValueError('Invalid installer checksum')
    # A stable tagged asset, no remote script evaluation, admin privileges, or gh.
    url=f'https://github.com/{UTILITY}/releases/download/{tag}/MeridianStart.exe'
    return ("& { $ErrorActionPreference='Stop'; $d=Join-Path $env:LOCALAPPDATA 'MeridianStart\\bin'; "
            "New-Item -ItemType Directory -Force -Path $d | Out-Null; $t=Join-Path $d ([guid]::NewGuid().ToString()+'.download'); "
            f"try {{ Invoke-WebRequest -UseBasicParsing -Uri '{url}' -OutFile $t; "
            f"if ((Get-FileHash -Algorithm SHA256 $t).Hash -ne '{digest}') {{ throw 'SHA256 mismatch' }}; "
            "$exe=Join-Path $d 'MeridianStart.exe'; Move-Item -LiteralPath $t -Destination $exe -Force; "
            "$desktop=[Environment]::GetFolderPath('Desktop'); if ($desktop) { $s=(New-Object -ComObject WScript.Shell).CreateShortcut((Join-Path $desktop 'Meridian Start.lnk')); $s.TargetPath=$exe; $s.WorkingDirectory=$d; $s.Save() }; "
            "Start-Process -FilePath $exe } finally { Remove-Item -LiteralPath $t -ErrorAction SilentlyContinue } }")

def assets(out):
    return {f'pack/{name}':out/'pack'/name for name in PACK_ASSETS}|{f'utility/{name}':out/'utility'/name for name in UTILITY_ASSETS}

def prepared(out,tag,commit):
    path=out/'prepared.json'
    if not path.is_file():raise ValueError('Release preparation incomplete; keep diagnostics and use a new --out directory.')
    data=json.loads(path.read_bytes())
    if data.get('tag')!=tag or data.get('commit')!=commit:raise ValueError('Prepared release belongs to a different tag/commit')
    files=assets(out)
    if data.get('sha256')!={key:sha256(p) for key,p in files.items()}:raise ValueError('Prepared release assets changed')
    m=d.validate(json.loads((out/'pack'/d.META).read_bytes()))
    if m['tag']!=tag or m['commit']!=commit or d.sha(out/'pack'/d.PAYLOAD)!=m['payload_sha512'] or d.sha(out/'pack'/d.EXTRA)!=m['extra']['sha512']:raise ValueError('Pack manifest/ZIP mismatch')
    return files

def build_exe(out):
    if os.name!='nt':raise ValueError('Windows computer required for the Windows executable')
    venv=out/'build-venv';command(sys.executable,'-m','venv',venv,timeout=180)
    python=venv/'Scripts/python.exe'
    command(python,'-m','pip','install','--index-url','https://pypi.org/simple','pyinstaller=='+PYINSTALLER,'truststore=='+d.TRUSTSTORE_VERSION,timeout=600)
    command(python,ROOT/'pack/distribution.py','bootstrap','--out',out/'build',timeout=900)
    exe=out/'build/dist/MeridianStart.exe'
    command(exe,'--help',timeout=90)
    return exe

def package_utility(out,exe,tag,commit):
    utility=out/'utility';utility.mkdir();binary=utility/'MeridianStart.exe';shutil.copy2(exe,binary)
    digest=sha256(binary);(utility/'MeridianStart.exe.sha256').write_text(digest+'  MeridianStart.exe\n',encoding='ascii')
    install=installer_command(tag,digest)
    (utility/'install-command.txt').write_text(install+'\n',encoding='utf-8')
    d.ftb_import_zip(utility/'meridian-ftb-import.zip')
    with zipfile.ZipFile(utility/'meridian-start-source.zip','w',zipfile.ZIP_DEFLATED) as z:
        z.write(ROOT/'pack/distribution.py','distribution.py')
        z.writestr('README.md','# Meridian Start\nPlayer GUI: python distribution.py gui. Windows EXE built using Python and PyInstaller '+PYINSTALLER+' and truststore '+d.TRUSTSTORE_VERSION+'.\nSource: '+commit+'\nMinecraft installation and account remain with the existing launcher.\n')
    return [utility/n for n in UTILITY_ASSETS]

def prepare(game,out,tag,commit,server=None):
    if out.exists():return prepared(out,tag,commit)
    if os.name!='nt':raise ValueError('First public release needs the owner Windows computer and verified installed game')
    verify_jars(game);out.mkdir(parents=True,exist_ok=False)
    exe=build_exe(out)
    d.build(game,out/'pack',tag,server,exe)
    package_utility(out,exe,tag,commit)
    d.write(out/'prepared.json',json.dumps({'tag':tag,'commit':commit,'sha256':{k:sha256(p) for k,p in assets(out).items()}},indent=2).encode())
    return prepared(out,tag,commit)

def prepare_utility(out,tag,commit):
    paths=[out/'utility'/n for n in UTILITY_ASSETS];receipt=out/'utility-prepared.json'
    if not out.exists():
        out.mkdir(parents=True,exist_ok=False);exe=build_exe(out)
        command(exe,'network-check',timeout=90)
        package_utility(out,exe,tag,commit)
        d.write(receipt,json.dumps({'tag':tag,'commit':commit,'sha256':{p.name:sha256(p) for p in paths}},indent=2).encode())
    if not receipt.is_file():raise ValueError('Incomplete utility preparation; use new --out after investigating.')
    data=json.loads(receipt.read_bytes())
    if data!={'tag':tag,'commit':commit,'sha256':{p.name:sha256(p) for p in paths}}:raise ValueError('Prepared utility files or revision changed')
    return paths

def list_release(repo,tag):
    matches=[];page=1
    while True:
        rows=api('repos/'+repo+'/releases?per_page=100&page='+str(page))
        if not isinstance(rows,list):raise ValueError('Unexpected release listing')
        matches.extend(r for r in rows if r.get('tag_name')==tag)
        for r in rows:
            other=r.get('tag_name','')
            if not r.get('draft') and not r.get('prerelease') and d.TAG.fullmatch(other) and '-' not in other and d.stable_version(other)>d.stable_version(tag):raise ValueError('Newer stable release exists: '+repo)
        if len(rows)<100:break
        page+=1
    if len(matches)>1:raise ValueError('Several releases for same tag: '+repo)
    return matches[0] if matches else None

def verify_release(repo,tag,files,release):
    by_name={a['name']:a for a in release['assets']}
    expected={p.name:p for p in files}
    if set(by_name)!=set(expected) or release.get('prerelease') is not False:raise ValueError('Existing release has unexpected assets/prerelease status: '+repo)
    for name,path in expected.items():
        a=by_name[name]
        if a.get('state')!='uploaded' or a.get('size')!=path.stat().st_size:raise ValueError('Incomplete remote asset: '+name)
        digest=a.get('digest')
        if digest:
            if digest!='sha256:'+sha256(path):raise ValueError('Remote checksum mismatch: '+name)
        else:
            with tempfile.TemporaryDirectory() as t:
                gh('release','download',tag,'--repo',repo,'--pattern',name,'--dir',t,timeout=600)
                if sha256(Path(t)/name)!=sha256(path):raise ValueError('Downloaded asset mismatch: '+name)
    return release

def verify_tag(repo,tag,target,required=False):
    refs=api('repos/'+repo+'/git/matching-refs/tags/'+tag)
    match=[r for r in refs if r.get('ref')=='refs/tags/'+tag]
    if match:
        if gh('api','repos/'+repo+'/commits/'+tag,'--jq','.sha')!=target:raise ValueError('Existing tag points to different commit: '+repo)
    elif required:raise ValueError('Published tag not confirmed: '+repo)

def stage_release(repo,tag,target,files,notes):
    verify_tag(repo,tag,target)
    release=list_release(repo,tag)
    if release is None:
        gh('release','create',tag,*files,'--repo',repo,'--target',target,'--draft','--title',('Meridian Start ' if repo==UTILITY else 'Meridian ')+tag,'--notes',notes,timeout=900)
        release=list_release(repo,tag)
    if release is None:raise ValueError('Release creation unconfirmed: '+repo)
    if release.get('target_commitish')!=target:raise ValueError('Release target differs: '+repo)
    return verify_release(repo,tag,files,release)

def put_utility_source(info,commit):
    branch=info.get('defaultBranchRef',{}).get('name')
    if not branch:raise ValueError('Utility repository has no default branch')
    path='repos/'+UTILITY+'/contents/distribution.py'
    raw=(ROOT/'pack/distribution.py').read_bytes()
    blob=hashlib.sha1(b'blob '+str(len(raw)).encode()+b'\0'+raw).hexdigest()
    try:old=api(path)
    except subprocess.CalledProcessError:old={}
    if old.get('sha')!=blob:
        payload={'message':'Meridian Start from '+commit,'content':base64.b64encode(raw).decode(),'branch':branch}
        if old.get('sha'):payload['sha']=old['sha']
        with tempfile.TemporaryDirectory() as t:
            p=Path(t)/'commit.json';p.write_text(json.dumps(payload),encoding='utf-8')
            result=api(path,'-X','PUT','--input',str(p))
        if result.get('content',{}).get('sha')!=blob:raise ValueError('Utility source upload unconfirmed')
    return gh('api','repos/'+UTILITY+'/git/ref/heads/'+branch,'--jq','.object.sha')

def make_public(repo):
    if repo not in (REPO,UTILITY):raise ValueError('Not an authorized public repository: '+repo)
    if repo_info(repo)['isPrivate']:
        result=api('repos/'+repo,'-X','PATCH','-F','private=false')
        if result.get('full_name')!=repo or result.get('private') is not False:raise ValueError('Visibility change unconfirmed: '+repo)
    if repo_info(repo)['isPrivate']:raise ValueError('Public visibility unconfirmed: '+repo)

def publish_all(out,tag,commit):
    files=prepared(out,tag,commit)
    # Prepare the privacy boundary BEFORE changing source visibility.
    if not ensure_repo(REPORT_REPO)['isPrivate']:raise ValueError('QA destination must be private: '+REPORT_REPO)
    utility_info=ensure_repo(UTILITY)
    existing=list_release(UTILITY,tag)
    if existing is None:utility_target=put_utility_source(utility_info,commit)
    else:
        utility_target=existing.get('target_commitish')
        if not isinstance(utility_target,str) or not re.fullmatch('[a-f0-9]{40}',utility_target):raise ValueError('Existing utility release has no exact commit target')
        source=api('repos/'+UTILITY+'/contents/distribution.py?ref='+utility_target)
        raw=(ROOT/'pack/distribution.py').read_bytes()
        if source.get('sha')!=hashlib.sha1(b'blob '+str(len(raw)).encode()+b'\0'+raw).hexdigest():raise ValueError('Existing utility release points to different source')
    pack=[files['pack/'+n] for n in PACK_ASSETS];tool=[files['utility/'+n] for n in UTILITY_ASSETS]
    stage_release(REPO,tag,commit,pack,'Source commit: '+commit+'; client pack; Windows and dedicated runtime acceptance separate. Third-party JARs not bundled.')
    install=(out/'utility/install-command.txt').read_text(encoding='utf-8')
    stage_release(UTILITY,tag,utility_target,tool,'Source commit: '+commit+'\n\nPowerShell installation (no gh):\n```powershell\n'+install+'```')
    if not repo_info(REPORT_REPO)['isPrivate']:raise ValueError('QA destination privacy changed; refusing publication')
    make_public(REPO);make_public(UTILITY)
    for repo,group in ((REPO,pack),(UTILITY,tool)):
        r=list_release(repo,tag)
        verify_release(repo,tag,group,r)
        if r['draft']:gh('release','edit',tag,'--repo',repo,'--draft=false','--latest')
        r=list_release(repo,tag)
        if not r or r.get('draft') is not False or r.get('prerelease') is not False or repo_info(repo)['isPrivate']:raise ValueError('Public stable release unconfirmed: '+repo)
        verify_release(repo,tag,group,r)
        verify_tag(repo,tag,commit if repo==REPO else utility_target,required=True)
        print('Published:',r['html_url'])
    with tempfile.TemporaryDirectory() as t:
        path=Path(t)/d.META
        actual=d.public_asset(REPO,d.META,path)
        if actual not in (None,tag) or sha256(path)!=sha256(out/'pack'/d.META):raise ValueError('Anonymous latest manifest differs')
    print('Anonymous pack manifest verified.')
    print('\nPlayer install command:\n'+install)
    print('Private QA: https://github.com/'+REPORT_REPO+'/issues')

def publish_utility_only(out,tag,commit):
    paths=prepare_utility(out,tag,commit)
    info=repo_info(UTILITY)
    if info['isPrivate'] or repo_info(REPO)['isPrivate']:raise ValueError('Both existing distribution repositories must already be public')
    existing=list_release(UTILITY,tag)
    if existing is None:target=put_utility_source(info,commit)
    else:
        target=existing.get('target_commitish')
        if not isinstance(target,str) or not re.fullmatch('[a-f0-9]{40}',target):raise ValueError('Existing release lacks exact commit')
        raw=(ROOT/'pack/distribution.py').read_bytes();blob=hashlib.sha1(b'blob '+str(len(raw)).encode()+b'\0'+raw).hexdigest()
        if api('repos/'+UTILITY+'/contents/distribution.py?ref='+target).get('sha')!=blob:raise ValueError('Existing utility release points to different source')
    install=(out/'utility/install-command.txt').read_text(encoding='utf-8')
    r=stage_release(UTILITY,tag,target,paths,'Source commit: '+commit+'\n\nPowerShell installation:\n```powershell\n'+install+'```')
    if r['draft']:gh('release','edit',tag,'--repo',UTILITY,'--draft=false','--latest')
    r=list_release(UTILITY,tag)
    if not r or r.get('draft') is not False or r.get('prerelease') is not False:raise ValueError('Utility publication unconfirmed')
    verify_release(UTILITY,tag,paths,r);verify_tag(UTILITY,tag,target,required=True)
    print('Published:',r['html_url']);print(install)

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--tag',default='v1.0.0');p.add_argument('--instance',type=Path);p.add_argument('--server-instance',type=Path);p.add_argument('--out',type=Path)
    p.add_argument('--utility-only',action='store_true',help='No modpack rebuild; publish updated utility only');p.add_argument('--publish-public',action='store_true',help='Explicitly approve public source/history and both releases');a=p.parse_args()
    if not d.TAG.fullmatch(a.tag):raise ValueError('Expected vMAJOR.MINOR.PATCH')
    d.stable_version(a.tag);commit=preflight();out=(a.out or ROOT/'.meridian-release'/(('utility-' if a.utility_only else 'public-')+a.tag)).resolve()
    if a.utility_only:
        if a.publish_public:publish_utility_only(out,a.tag,commit)
        else:prepare_utility(out,a.tag,commit);print('Prepared:',out)
        return
    if not out.exists():game=locate(a.instance or default_instance())
    else:game=None
    prepare(game,out,a.tag,commit,a.server_instance)
    print('Prepared:',out)
    if a.publish_public:publish_all(out,a.tag,commit)
    else:print('Not published. Re-run with --publish-public after reviewing assets and source history.')
if __name__=='__main__':
    try:main()
    except (OSError,ValueError,RuntimeError,subprocess.SubprocessError) as e:
        print('PUBLICATION NOT CONFIRMED:',str(e),file=sys.stderr)
        if isinstance(e,subprocess.CalledProcessError):print(e.stderr,file=sys.stderr)
        sys.exit(1)
