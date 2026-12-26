"""Audit exact pinned mod jars without changing them. Python 3.10+."""
import argparse, csv, hashlib, io, json, re, zipfile
from collections import defaultdict
from pathlib import Path

LANG = re.compile(r"assets/([^/]+)/lang/en_us\.json$")
# Format directives and game identifiers need not be translated.
TOKEN = re.compile(r"\$\([^)]*\)|/\$|§[0-9a-fk-orA-FK-OR]|%(?:\d+\$)?[-+#0 ,(]*\d*(?:\.\d+)?[tT]?[a-zA-Z%]|\{\d+\}|\{\{[^{}]+\}\}|https?://[^\s<>]+|(?<!\w)[a-z0-9_.-]+:[a-z0-9_./-]+|<[^<>]+>|\[[^\]\n]+\]|\r?\n")
CODES = re.compile(r"^[\s\d\W]+$|^[IVXLCDM]+$|^[A-Z0-9_+./ -]{1,14}$")
BRAND = re.compile(r"^(?:Minecraft|NeoForge|Forge|Fabric|Quilt|JEI|Jade|Create|Mekanism|Powah!?|AE2|Applied Energistics 2|FTB(?: .+)?|Inventory Profiles Next|QuarryPlus|Apotheosis|Quark|GuideME|Patchouli|Modonomicon|Waystones|Biomes O' Plenty|Sodium|Lithium|Xaero(?:'s)?|XNet|RFTools|Ars Nouveau|Industrial Foregoing|Immersive Engineering|OptiFine|FastTransferLib|RebornCore|[a-z0-9_.-]+:[a-z0-9_./-]+)$",re.I)
def tokens(s):
    return TOKEN.findall(s)
def literal(key,s):
    return (not re.search(r'[A-Za-z]',s) or bool(CODES.fullmatch(s)) or bool(BRAND.fullmatch(s))
        or bool(re.search(r'(?:\.author|\.artist|\.credits|\.url|\.license|\.modid|\.version)$',key,re.I))
        or not re.search(r'[A-Za-z]{2}',TOKEN.sub('',s)))

def needs(key,en,ru):
    if not isinstance(en,str): return ru is None
    if not isinstance(ru,str) or not ru.strip() and en.strip(): return True
    if tokens(en)!=tokens(ru):
        # Existing upstream may legitimately reorder positional placeholders or markup.
        # Only supplement unlocalized or absent entries; don't alter upstream translations.
        pass
    return (en==ru or (not re.search('[А-Яа-яЁё]',ru) and bool(re.search('[A-Za-z]{2}',ru)))) and not literal(key,en)

def gather(jar_dir,manifest=Path('pack/mods.csv')):
    with manifest.open(encoding='utf-8-sig',newline='') as f: rows=list(csv.reader(f,delimiter=';'))[1:]
    sources={}; russian={}; issues=[]; mod_rows=[]; docs={}; nested=[]; seen_nested=set()
    for file,url,sha in rows:
        jar=jar_dir/file
        if not url.startswith('https://'):
            mod_rows.append({'jar':file,'status':'local_source'});continue
        if not jar.is_file():issues.append(f'missing jar: {file}');mod_rows.append({'jar':file,'status':'missing'});continue
        with jar.open('rb') as f:
            digest=hashlib.sha512()
            for block in iter(lambda:f.read(1024*1024),b''):digest.update(block)
            actual=digest.hexdigest()
        if actual!=sha:issues.append(f'wrong SHA-512: {file}');mod_rows.append({'jar':file,'status':'wrong_hash'});continue
        total=missing=0
        with zipfile.ZipFile(jar) as z:
            names=set(z.namelist())
            for n in names:
                if n.startswith('META-INF/jarjar/') and n.endswith('.jar'):
                    blob=z.read(n);h=hashlib.sha256(blob).hexdigest()
                    if h not in seen_nested:seen_nested.add(h);nested.append((file,n,blob))
            for name in sorted(names):
                if LANG.fullmatch(name):
                    en=json.loads(z.read(name).decode('utf-8-sig'))
                    ru_name=name.replace('en_us.json','ru_ru.json')
                    ru=json.loads(z.read(ru_name).decode('utf-8-sig')) if ru_name in names else {}
                    for k,v in en.items():
                        if not isinstance(v,(str,dict,list)):issues.append(f'invalid value {file}:{k}');continue
                        if (name,k) in sources and sources[name,k]!=v:issues.append(f'conflicting English {file}:{k}')
                        sources[name,k]=v
                        if isinstance(ru.get(k),(str,dict,list)):russian[name,k]=ru[k]
                        total+=1
                        if needs(k,v,ru.get(k)):missing+=1
                elif re.fullmatch(r'assets/[^/]+/lang/en_us\.lang',name):
                    # Legacy dynamic material templates can still be consumed by some libraries.
                    def pairs(raw):
                        return dict(l.split('=',1) for l in raw.decode('utf-8-sig').splitlines() if '=' in l and not l.startswith('#'))
                    en=pairs(z.read(name));rn=name.replace('en_us.lang','ru_ru.lang')
                    ru=pairs(z.read(rn)) if rn in names else {}
                    for k,v in en.items():
                        key=(name.replace('.lang','.json'),k)
                        if key in sources:continue
                        sources[key]=v;total+=1
                        if k in ru:russian[key]=ru[k]
                        if needs(k,v,ru.get(k)):missing+=1
                elif '/ae2guide/' in name and name.startswith('assets/') and name.endswith('.md') and not re.search(r'/_[a-z]{2}_[a-z]{2}/',name):
                    target=name.replace('/ae2guide/','/ae2guide/_ru_ru/',1)
                    if target not in names:docs[target]=('markdown',z.read(name).decode('utf-8-sig'))
                elif '/en_us/' in name and name.startswith('assets/') and not name.endswith('/'):
                    target=name.replace('/en_us/','/ru_ru/')
                    if target in names:continue
                    if '/patchouli_books/' in name and name.endswith('.json'):
                        docs[target]=('json',json.loads(z.read(name).decode('utf-8-sig')))
                    elif '/manual/en_us/' in name and name.endswith('.txt'):
                        docs[target]=('text',z.read(name).decode('utf-8-sig'))
                    elif '/patchouli_books/' in name and name.endswith('.txt') and z.read(name)==b'':
                        docs[target]=('text','')
        mod_rows.append({'jar':file,'status':'verified','en_keys':total,'upstream_missing_or_english':missing})
    for parent,n,blob in nested:
        with zipfile.ZipFile(io.BytesIO(blob)) as z:
            names=set(z.namelist());total=missing=0
            for name in sorted(names):
                if not LANG.fullmatch(name):continue
                en=json.loads(z.read(name).decode('utf-8-sig'));rn=name.replace('en_us.json','ru_ru.json')
                ru=json.loads(z.read(rn).decode('utf-8-sig')) if rn in names else {}
                for k,v in en.items():
                    # NeoForge selects an installed copy when a library is both embedded and top-level.
                    # Never overwrite exact top-level keys; supplement distinct embedded keys.
                    if (name,k) in sources:continue
                    sources[name,k]=v;total+=1
                    if k in ru:russian[name,k]=ru[k]
                    if needs(k,v,ru.get(k)):missing+=1
            if total:mod_rows.append({'jar':parent+'!'+n,'status':'embedded','en_keys':total,'upstream_missing_or_english':missing})
    return sources,russian,docs,mod_rows,issues

def report(jars,pack):
    en,ru,docs,rows,issues=gather(jars)
    data={}
    for name in sorted({p for p,k in en}):
        f=pack/name.replace('en_us.json','ru_ru.json')
        data[name]=json.loads(f.read_text(encoding='utf-8')) if f.exists() else {}
    gaps=[];bad=[];overrides=0;identical=[]
    for (name,k),v in en.items():
        overlay=data[name].get(k)
        if overlay is not None:
            overrides+=1
            if type(overlay) is not type(v) or isinstance(v,str) and tokens(v)!=tokens(overlay):bad.append(f'{name}:{k}')
        if needs(k,v,ru.get((name,k))) and overlay is None:gaps.append(f'{name}:{k}')
        elif isinstance(v,str) and overlay is not None and overlay==v and not literal(k,v):identical.append(f'{name}:{k}')
    literal_file=Path('pack/localization/literals.json')
    literal_keys=set(json.loads(literal_file.read_text(encoding='utf-8'))) if literal_file.exists() else set()
    identical=[k for k in identical if k not in literal_keys]
    missing_docs=[n for n in docs if not (pack/n).is_file()]
    doc_errors=[]
    prose={'name','text','title','description','subtitle','tooltip','caption','header','body','content'}
    def structure(a,b,key=''):
        if type(a) is not type(b):return False
        if isinstance(a,dict):return a.keys()==b.keys() and all(structure(a[k],b[k],k) for k in a)
        if isinstance(a,list):return len(a)==len(b) and all(structure(x,y,key) for x,y in zip(a,b))
        if isinstance(a,str) and key in prose:return tokens(a)==tokens(b)
        return a==b
    for name,(typ,source) in docs.items():
        p=pack/name
        if not p.is_file():continue
        try:
            if typ=='json':
                if not structure(source,json.loads(p.read_text(encoding='utf-8'))):doc_errors.append(name)
            elif typ=='markdown':
                target=p.read_text(encoding='utf-8')
                def markup(s):
                    return (re.findall(r'\]\(([^)]+)\)',s),
                        [t for t in re.findall(r'<[^<>]+>',s) if not t.startswith('<a name="')],
                        re.findall(r'`[^`\n]*`',s))
                if markup(source)!=markup(target):doc_errors.append(name)
            else:
                target=p.read_text(encoding='utf-8')
                def directives(s):return [re.sub(r'(<link;[^;<>]+;)[^<>]+>',r'\1>',t) for t in re.findall(r'<[^<>]+>',s)]
                if directives(source)!=directives(target):doc_errors.append(name)
        except Exception:doc_errors.append(name)
    return {'mods':rows,'verified_mods':sum(x['status']=='verified' for x in rows),'unique_english_keys':len(en),
        'overlay_keys':overrides,'missing_keys':gaps,'token_mismatches':bad,'untranslated_suspects':identical,
        'book_files_expected':len(docs),'book_files_missing':missing_docs,'book_structure_errors':doc_errors,'issues':issues}

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--mods',type=Path,default=Path('mods'));p.add_argument('--pack',type=Path,default=Path('resourcepacks/Meridian-RU'));p.add_argument('--report',type=Path,default=Path('pack/localization/report.json'));a=p.parse_args()
    r=report(a.mods,a.pack);a.report.parent.mkdir(parents=True,exist_ok=True);a.report.write_text(json.dumps(r,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print({k:len(v) if isinstance(v,list) else v for k,v in r.items()})
    raise SystemExit(bool(r['issues'] or r['missing_keys'] or r['token_mismatches'] or r['book_files_missing'] or r['book_structure_errors'] or r['untranslated_suspects']))
