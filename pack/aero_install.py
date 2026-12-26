"""Install the two pinned Aeronautics JARs before the disposable QA run."""
import argparse, os, tempfile
from pathlib import Path
from qa import ROOT, default_instance, locate, remember_instance
from distribution import mods_csv, fetch_mod, sha, lock, dest

def install(game, pins, fetch=fetch_mod):
    names=[n for n in pins if n.startswith(('create-aeronautics-bundled-','sable-neoforge-'))]
    if len(names)!=2 or not all(n.endswith('.jar') for n in names):
        raise ValueError('Expected exactly two Aeronautics/Sable pins')
    if (game/'.meridian-qa/active.json').exists() or (game/'mods/meridianprobe-1.0.0.jar').exists():
        raise ValueError('Close Minecraft and run qa.cmd report or disarm first')
    guard=lock(game)
    try:
        # Never change unrelated JARs or silently overwrite a different version.
        for p in (game/'mods').glob('*.jar'):
            if p.name.lower().startswith(('create-aeronautics','sable-')) and p.name not in names:
                raise ValueError('Conflicting mod version: '+p.name)
        missing=[]
        for n in names:
            p=dest(game,'mods/'+n)
            if p.exists():
                if not p.is_file() or sha(p)!=pins[n]['sha512']:raise ValueError('Existing file differs: '+n)
            else:missing.append(n)
        with tempfile.TemporaryDirectory(dir=guard.parent) as temp:
            stage=Path(temp)
            for n in missing:
                fetch(n,pins[n],stage/n)
                if sha(stage/n)!=pins[n]['sha512']:raise ValueError('SHA-512 mismatch: '+n)
            written=[]
            try:
                for n in missing:
                    # Exclusive link avoids overwriting a file created while downloading.
                    target=dest(game,'mods/'+n)
                    os.link(stage/n,target);written.append(target)
            except BaseException:
                for target in written:target.unlink()
                raise
        return len(missing)
    finally:guard.rmdir()

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--instance');a=p.parse_args()
    try:
        game=locate(a.instance or default_instance())
        print('Close Minecraft and Meridian Start before this operation.')
        count=install(game,mods_csv(ROOT/'pack/mods.csv'))
        if a.instance:remember_instance(game)
        print(f'Aeronautics/Sable: {count} new files, both SHA-512 verified.')
    except Exception as e:
        print('Aeronautics install failed:',e);raise SystemExit(1)
