"""One-time audited v1.0.1 pack release; reuse only the unchanged Meridian bridge JAR."""
import argparse, hashlib, json, os, re, shutil, sys, tempfile, zipfile
from pathlib import Path

REPO='Kwerd-u/meridian-modpack'
UTILITY='Kwerd-u/meridian-start'
BASE_TAG='v1.0.0'
TAG='v1.0.1'
TESTED='c9a3c7393013daf5d3d4e6ccce96ca61e3c150c4'
NEW={'create-aeronautics-bundled-1.21.1-1.3.3.jar','sable-neoforge-1.21.1-2.0.7.jar'}

def delta(old,new):
    if set(new)-set(old)!=NEW or set(old)-set(new) or any(new[k]!=v for k,v in old.items()):
        raise ValueError('Expected only the two accepted mod additions; existing pins must be unchanged')
    return sorted(NEW)

def deterministic_zip(path,files):
    with zipfile.ZipFile(path,'x',zipfile.ZIP_DEFLATED,compresslevel=9) as z:
        for name,data in sorted(files.items()):
            info=zipfile.ZipInfo(name,date_time=(2026,12,26,0,0,0))
            info.compress_type=zipfile.ZIP_DEFLATED
            info.external_attr=0o100644<<16
            z.writestr(info,data,compresslevel=9)

def main(source,out):
    sys.path.insert(0,str(source/'pack'));os.chdir(source)
    import distribution as d
    import publish_release as pub
    from qa import verify_offline,render_recipe_fixes,recipe_fixes,expert_recipes
    if os.environ.get('GITHUB_REPOSITORY')!=REPO or os.environ.get('GITHUB_REF')!='refs/heads/dot/development':
        raise ValueError('Unexpected publication origin')
    if d.run('git','rev-parse','HEAD')!=TESTED or d.run('git','status','--porcelain','--untracked-files=no'):
        raise ValueError('Publication must use the exact clean QA-accepted checkout')
    if pub.repo_info(REPO)['isPrivate'] or pub.repo_info(UTILITY)['isPrivate']:
        raise ValueError('Expected already public repositories; no visibility changes')
    # Never overwrite a release or promote an older version over a newer release.
    current=json.loads(d.run('gh','release','view','--repo',REPO,'--json','tagName,isDraft,isPrerelease'))
    if current['tagName'] not in (BASE_TAG,TAG) or current['isDraft'] or current['isPrerelease']:
        raise ValueError('Unexpected current stable release: '+str(current))
    verify_offline()
    mods=d.mods_csv(source/'pack/mods.csv')
    if json.loads((source/'pack/extra-mods.json').read_text())!={'schema':1,'mods':{}}:
        raise ValueError('No unreviewed extra binary redistribution')
    out.mkdir(parents=True,exist_ok=False)
    with tempfile.TemporaryDirectory() as td:
        tmp=Path(td);base=tmp/'base';base.mkdir();stage=tmp/'verified-base';stage.mkdir()
        # The previous public payload is immutable and the bridge pin matches the QA lock.
        for n in (d.META,d.PAYLOAD):d.public_asset(REPO,n,base/n,BASE_TAG)
        old=d.validate(json.loads((base/d.META).read_bytes()))
        if old['tag']!=BASE_TAG:raise ValueError('Base manifest tag mismatch')
        added=delta(old['mods'],mods)
        if (old.get('extra') or {}).get('files'):raise ValueError('Previous extra binaries require separate review')
        d.extract(base/d.PAYLOAD,old,stage)
        bridge=stage/'mods'/d.OWN
        if d.sha(bridge)!=mods[d.OWN]['sha512']:raise ValueError('Bridge JAR differs from exact accepted pin')
        # Download and verify official added mods; never include third-party JARs in released ZIPs.
        for name in added:d.fetch_mod(name,mods[name],tmp/name)
        tracked=[n for n in d.run('git','ls-files','-z','config/ftbquests/quests','resourcepacks/Meridian-RU').split('\0') if n]
        if 'resourcepacks/Meridian-RU/pack.mcmeta' not in tracked:raise ValueError('Incomplete resource pack')
        files={}
        for name in sorted(tracked):
            if not d.managed(name):continue
            p=d.dest(source,name)
            if not p.is_file():raise ValueError('Missing tracked file: '+name)
            files[name]=p.read_bytes()
        d.include_guide_inventory(files,source)
        files[d.SCRIPT]=render_recipe_fixes(recipe_fixes(),expert_recipes()['remove']).encode()
        files['mods/'+d.OWN]=bridge.read_bytes()
        # Existing release files should not disappear inadvertently.
        missing=set(old['files'])-set(files)
        if missing:raise ValueError('Unexpected previously distributed files absent: '+str(sorted(missing)))
        deterministic_zip(out/d.PAYLOAD,files)
        deterministic_zip(out/d.EXTRA,{})
        m=d.validate({'schema':1,'extra':{'sha512':d.sha(out/d.EXTRA),'files':{}},'tag':TAG,
            'commit':TESTED,'minecraft':'1.21.1','neoforge':'21.1.268','payload_sha512':d.sha(out/d.PAYLOAD),
            'files':{k:hashlib.sha512(b).hexdigest() for k,b in sorted(files.items())},'mods':mods,'server_mods':None})
        d.write(out/d.META,json.dumps(m,indent=2,ensure_ascii=False).encode())
        # Reuse the already published, Windows-tested utility v1.0.2, not the old bootstrap executable.
        util=tmp/'util';util.mkdir()
        for name in ('MeridianStart.exe','MeridianStart.exe.sha256'):
            pub.gh('release','download','v1.0.2','--repo',UTILITY,'--pattern',name,'--dir',str(util),timeout=600)
        digest=(util/'MeridianStart.exe.sha256').read_text(encoding='ascii').split()[0]
        if not re.fullmatch('[a-f0-9]{64}',digest) or pub.sha256(util/'MeridianStart.exe')!=digest:
            raise ValueError('Published utility checksum mismatch')
        bootstrap={'MeridianStart.exe':(util/'MeridianStart.exe').read_bytes(),
            'distribution.py':(source/'pack/distribution.py').read_bytes(),
            'README.txt':b'Meridian Start 1.0.2. Open MeridianStart.exe, select the public Meridian modpack repository and your existing Minecraft instance. Minecraft installation and game login remain in your existing launcher.\r\n',
            'install.cmd':b'@echo off\r\nstart "" "%~dp0MeridianStart.exe"\r\n'}
        deterministic_zip(out/'meridian-bootstrap.zip',bootstrap)
        verification=tmp/'new-verified';verification.mkdir()
        d.extract(out/d.PAYLOAD,m,verification);d.extract_extra(out/d.EXTRA,m,verification)
        if {p.name for p in (verification/'mods').glob('*.jar')}!={d.OWN}:raise ValueError('Unexpected bundled binaries')
        print('Verified',len(mods),'pinned mods;',len(files),'managed files;',len(added),'new official downloads')
    assets=[out/n for n in pub.PACK_ASSETS]
    # The tag points to the exact accepted game content, not the publication workflow revision.
    note=('Create Aeronautics 1.3.3 and Sable 2.0.7; 33 new Russian quests, integrated expert progression. '
          'Client QA: 353 quests and 4 manual checks passed; 25 named recipes, 379 crafting grids, '
          '47 processes, 24 negative controls and localization recheck passed. '
          'Dedicated-server and all survival routes not certified. Third-party mod binaries are not bundled. '
          'Meridian Start v1.0.2 downloads the added mods from Modrinth.\n\nSource commit: '+TESTED)
    release=pub.stage_release(REPO,TAG,TESTED,assets,note)
    if release['draft']:pub.gh('release','edit',TAG,'--repo',REPO,'--draft=false','--latest')
    release=pub.verify_release(REPO,TAG,assets,pub.list_release(REPO,TAG))
    if release['draft'] or release['prerelease']:raise ValueError('Stable release not confirmed')
    pub.verify_tag(REPO,TAG,TESTED,required=True)
    with tempfile.TemporaryDirectory() as t:
        path=Path(t)/d.META
        actual=d.public_asset(REPO,d.META,path)
        if actual not in (None,TAG) or pub.sha256(path)!=pub.sha256(out/d.META):
            raise ValueError('Anonymous latest manifest differs')
    print('Published and anonymously verified:',release['html_url'])

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--source',required=True,type=Path);p.add_argument('--out',required=True,type=Path);a=p.parse_args()
    main(a.source.resolve(),a.out.resolve())
