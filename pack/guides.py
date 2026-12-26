"""Generate the expert book from authored rows. All original quest/task/reward IDs are permanent."""
import ast, hashlib, json, re
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
QUESTS = ROOT/'config/ftbquests/quests'
def code(i): return f'{0x4100000000000000+i:016X}'
def stable(chapter,key,kind):
    # Positive signed longs, reserved prefix for the supplemental chapters.
    return '42'+hashlib.sha256(f'meridian-guide/{chapter}/{key}/{kind}'.encode()).hexdigest()[:14].upper()

def original():
    """Read canonical legacy rows without executing the legacy generator."""
    names={}; lang={}; quests=[]
    tree=ast.parse((ROOT/'pack/quests.py').read_text(encoding='utf-8'))
    for n in tree.body:
        if not (isinstance(n,ast.Expr) and isinstance(n.value,ast.Call)
                and isinstance(n.value.func,ast.Name) and n.value.func.id=='chapter'):continue
        chapter,title,rows=map(ast.literal_eval,n.value.args)
        lang[f'chapter.{code(chapter)}.title']=title
        for j,l in enumerate(rows.strip().splitlines()):
            name,prev,y,item,title,hint,reward=l.split('|')
            base=chapter*1000+j*4+100
            qid=code(base);names[name]=qid
            lang[f'quest.{qid}.title']=title;lang[f'quest.{qid}.quest_desc']=[hint]
            count,r=reward.split()
            quests.append({'id':qid,'chapter':chapter,'key':name,'deps':[names[k] for k in prev.split()],
                'task':code(base+1),'item':item,'reward':code(base+2),'reward_item':r,'reward_count':int(count)})
    return names,lang,quests

def supplemental(names,lang,all_quests):
    guides=ROOT/'pack/guides'
    refs={}; short={}
    chapters={}
    for f in sorted(guides.glob('*.txt')):
        prefix=f.name.split('_')[0]
        ch=int(prefix);lines=f.read_text(encoding='utf-8').splitlines()
        title=lines[0].removeprefix('# ')
        assert lines[0].startswith('# ') and ch>=8 and ch not in chapters
        lang[f'chapter.{code(ch)}.title']=title
        records=[];positions=Counter();depth={}
        for line in lines[1:]:
            if not line.strip() or line.startswith('#'):continue
            key,prev,item,title,guide=line.split('|')
            assert re.fullmatch('[a-z][a-z0-9_]*',key),(f,key)
            name=f'{prefix}.{key}'
            assert name not in refs and prev and guide and title
            # Resolve same-chapter names first, legacy names second, otherwise unique previous guide.
            def resolve(k):
                if k in refs:return refs[k]
                if f'{prefix}.{k}' in refs:return refs[f'{prefix}.{k}']
                if k in names:return names[k]
                if len(short.get(k,[]))==1:return short[k][0]
                raise ValueError(f'{f}: unknown/ambiguous dependency {k}')
            deps=[resolve(k) for k in prev.split()]
            qid=stable(prefix,key,'quest')
            col=max((depth.get(d,-1) for d in deps),default=-1)+1
            row=positions[col];positions[col]+=1;depth[qid]=col
            x=col*2.5;y=(row//2+1)*2.5*(-1 if row%2==0 else 1) if row else 0
            # y=0, +2.5, -5, +5 ... unique by column.
            rec={'id':qid,'chapter':ch,'key':name,'deps':deps,'task':stable(prefix,key,'task'),
                'item':item,'reward':stable(prefix,key,'reward'),'reward_item':'minecraft:bread','reward_count':2,
                'x':x,'y':y}
            records.append(rec);all_quests.append(rec);refs[name]=qid;short.setdefault(key,[]).append(qid)
            lang[f'quest.{qid}.title']=title
            lang[f'quest.{qid}.quest_desc']=[guide,'&7Проверка задания: наличие указанного предмета. Практические действия выполните по инструкции; книга не телепортирует и не выдаёт детали машины.&r']
        chapters[ch]=records
    return chapters

def render(ch,records):
    """FTB's SNBT dialect mirrors the existing in-game saved file."""
    s=['{','\tdefault_hide_dependency_lines: false','\tdefault_quest_shape: "circle"',
       f'\tfilename: "meridian_{ch}"','\tgroup: ""',f'\tid: "{code(ch)}"','\timages: [ ]',
       f'\torder_index: {ch-1}','\tquest_links: [ ]','\tquests: [']
    for q in records:
        i,t,r=q['id'],q['task'],q['reward']
        s+=['\t\t{',f'\t\t\tdependencies: {json.dumps(q["deps"])}',f'\t\t\tid: "{i}"',
            '\t\t\trewards: [{',f'\t\t\t\tcount: {q["reward_count"]}',f'\t\t\t\tid: "{r}"',
            f'\t\t\t\titem: {{ count: 1, id: "{q["reward_item"]}" }}','\t\t\t\ttype: "item"','\t\t\t}]',
            '\t\t\ttasks: [{',f'\t\t\t\tid: "{t}"',f'\t\t\t\titem: {{ count: 1, id: "{q["item"]}" }}',
            '\t\t\t\ttype: "item"','\t\t\t}]',f'\t\t\tx: {q["x"]:.1f}d',f'\t\t\ty: {q["y"]:.1f}d']
        if q.get('checkpoint'):s.append('\t\t\tsize: 1.4d')
        s.append('\t\t}')
    return '\n'.join(s+['\t]','}',''])

def build():
    from expert import arrange
    names,lang,records=original()
    supplemental(names,lang,records)
    chapters,records,main=arrange(ROOT,code,lang,records)
    return names,lang,chapters,records,main

def generate():
    names,lang,chapters,records,main=build()
    for ch,rs in chapters.items():
        (QUESTS/'chapters'/f'meridian_{ch}.snbt').write_text(render(ch,rs),encoding='utf-8')
    for locale in ('ru_ru','en_us'):
        (QUESTS/'lang'/f'{locale}.snbt').write_text(json.dumps(lang,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    (ROOT/'pack/qa-quests.json').write_text(json.dumps(records,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print(f'{len(records)} quests, {len(chapters)} chapters, {len(main)} main steps')
if __name__=='__main__':generate()
