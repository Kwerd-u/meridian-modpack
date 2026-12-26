from routes import *
proof=solve()
used={}
def visit(o):
 if o in used:return
 k,ins=proof[o]
 for i in ins:visit(i)
 used[o]=proof[o]
for o in goals:visit(o)
for o,choices in edges.items():
 for k,inputs in choices:
  if k.startswith('meridian:'):
   for group in inputs:visit(next(i for i in group if i in proof))
grid=[]
for o,(k,inputs) in used.items():
 d=R.get(k,{})
 if d.get('type') not in ['minecraft:crafting_shaped','minecraft:crafting_shapeless','sophisticatedbackpacks:basic_backpack','mekanism:mek_data']:continue
 if 'key' in d:
  lookup=dict(zip(d['key'],inputs));lookup[' ']='minecraft:air'
  slots=[lookup[a] for row in d['pattern'] for a in row.ljust(3)]
 else:slots=inputs[:len(d['ingredients'])]
 assert len(slots)<=9
 grid.append(' '.join([k,o]+slots+['minecraft:air']*(9-len(slots))))
(p/'grid.txt').write_text('\n'.join(grid),encoding='utf8')
Path('pack/route-proof.tsv').write_text('item\tsource\tdependencies\n'+'\n'.join(o+'\t'+k+'\t'+' '.join(inputs) for o,(k,inputs) in used.items()),encoding='utf8')
print(len(goals),len(used),len(grid),collections.Counter(R.get(k,{}).get('type','world') for k,i in used.values()))
