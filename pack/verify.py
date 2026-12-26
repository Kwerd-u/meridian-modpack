from pathlib import Path
import re,json,zipfile,collections
p=Path('config/ftbquests/quests')
titles=json.loads((p/'lang/ru_ru.snbt').read_text(encoding='utf8'))
assert len(titles)==139
ids=set();deps={};counts=[];names={}
for f in sorted((p/'chapters').glob('meridian_*.snbt')):
 s=f.read_text(encoding='utf8')
 xy=set()
 for i in re.findall(r'\bid: "([0-9A-F]{16})"',s):
  assert i not in ids;ids.add(i)
 for a in re.split(r'\n\t\t\{\s*\n',s)[1:]:
  q=re.search(r'\t\t\tid: "([0-9A-F]{16})"',a)[1]
  names[q]=titles['quest.'+q+'.title']
  assert titles['quest.'+q+'.quest_desc']
  d=re.search(r'dependencies: \[([^\]]*)\]',a)
  deps[q]=set(re.findall(r'[0-9A-F]{16}',d[1])) if d else set()
  point=tuple(re.findall(r'\n\t\t\t[xy]: ([0-9.-]+)d',a))
  assert len(point)==2 and point not in xy,(q,point)
  xy.add(point)
  assert 'rewards: [' in a and 'tasks: [' in a
 counts.append(len(xy))
assert len(ids)==205 and len(deps)==66 and sum(not v for v in deps.values())==1
seen=set()
while len(seen)<66:
 avail={q for q,d in deps.items() if d<=seen}-seen
 assert avail
 seen.update(avail)
print('Quest graph OK',counts,len(ids),sum(map(len,deps.values())))
log=Path('logs/latest.log').read_text(encoding='utf8',errors='replace')
if 'PROBE chapters=' in log:
 tasks=re.findall(r'PROBE task (.+) / (.+) deps=(\d+)',log)
 assert len(tasks)==66,len(tasks)
 assert {title:int(n) for item,title,n in tasks}=={names[q]:len(v) for q,v in deps.items()}
 files={f.stem for f in Path('pack/Meridian/data/meridian/recipe').glob('*.json')}
 assert set(re.findall(r'PROBE recipe meridian:(\w+)',log))==files
 print('Runtime OK',len(tasks),len(files))
 Path('pack/test-results.txt').write_text('\n'.join(x for x in log.splitlines() if 'PROBE ' in x),encoding='utf8')

