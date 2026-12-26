from pathlib import Path
import json,collections,re,sys
p=Path('pack/lab')
tags={k:v.split(',') if v else [] for k,v in (s.split('\t') for s in (p/'tags.tsv').read_text(encoding='utf8').splitlines())}
R={k:json.loads(v) for k,v in (s.split('\t',1) for s in (p/'recipes.tsv').read_text(encoding='utf8').splitlines())}
aero=json.loads((p/'aeronautics-recipes.json').read_text(encoding='utf8'))
if set(R)&set(aero['recipes']):raise ValueError('Aeronautics snapshot collision')
R.update(aero['recipes']);tags.update(aero['tags'])
BASE_R=R.copy()
# Effective installed recipes: retain the historical snapshot and overlay only approved compatibility fixes.
fix_file=Path('pack/recipe-fixes.json')
if fix_file.exists():R.update(json.loads(fix_file.read_text(encoding='utf8')))
expert_file=Path('pack/expert-recipes.json')
if expert_file.exists():
 expert=json.loads(expert_file.read_text(encoding='utf8'))
 for k in expert['remove']:R.pop(k,None)
 R.update(expert['overrides'])
goals=[l.split('|')[3] for l in Path('pack/quests.py').read_text(encoding='utf8').splitlines() if re.match('^[a-z]+[|]',l)]
def norm(x):return x if ':' in x else 'minecraft:'+x
def opt(i):
 if isinstance(i,str):return [norm(i)]
 if isinstance(i,list):return sum(map(opt,i),[])
 if 'children' in i:return opt(i['children'])
 if 'tag' in i:return tags.get(norm(i['tag']),[]) or ['#'+i['tag']]
 if 'item' in i:return opt(i['item'])
 if 'id' in i:return opt(i['id'])
 if 'ingredient' in i:return opt(i['ingredient'])
 return ['?'+str(i)[:70]]
edges=collections.defaultdict(list)
def edge(out,k,inputs):
 edges[norm(out)].append((k,[opt(i) for i in inputs]))
def world(name,source,req=''):
 for v in source.split():edge(v,'world/'+name,req.split())
world('overworld','oak_log sand clay_ball gravel flint leather string sugar_cane white_wool wheat_seeds feather rotten_flesh gunpowder bone snowball slime_ball dirt poppy dandelion ink_sac lily_of_the_valley cactus pumpkin wheat apple egg brown_mushroom red_mushroom vine bamboo kelp spruce_sapling honeycomb')
world('stone','cobblestone coal andesite diorite granite','wooden_pickaxe')
world('ores','raw_iron raw_copper','stone_pickaxe')
world('mine','raw_gold diamond redstone lapis_lazuli emerald amethyst_shard create:raw_zinc mekanism:raw_osmium mekanism:raw_tin mekanism:raw_lead mekanism:raw_uranium mekanism:fluorite_gem immersiveengineering:raw_aluminum immersiveengineering:raw_silver immersiveengineering:raw_nickel','iron_pickaxe')
world('water','water_bucket lava_bucket milk_bucket','bucket')
world('deep','obsidian','diamond_pickaxe')
world('nether','netherrack soul_sand soul_soil glowstone_dust quartz blaze_rod magma_cream nether_wart nether_bricks ancient_debris wither_skeleton_skull ghast_tear','obsidian flint_and_steel')
world('enderman','ender_pearl','iron_sword')
world('end','dragon_breath elytra dragon_head end_stone chorus_fruit','ender_eye glass_bottle diamond_sword bow')
world('wither','nether_star','soul_sand wither_skeleton_skull diamond_sword')
world('sky','aether:zanite_gemstone aether:ambrosium_shard','glowstone water_bucket iron_pickaxe')
world('meteor','ae2:engineering_processor_press ae2:logic_processor_press ae2:calculation_processor_press ae2:silicon_press','iron_pickaxe')
world('budding','ae2:certus_quartz_crystal','iron_pickaxe')
world('power','env:fe','mekanismgenerators:heat_generator coal')
world('rotation','env:rotation','create:water_wheel create:shaft water_bucket')
for k,d in R.items():
 t=d['type'];o=d.get('result',d.get('output',{}))
 if isinstance(o,dict):o=o.get('id',o.get('item'))
 if not isinstance(o,str):continue
 if t in ['minecraft:crafting_shaped','mekanism:mek_data','minecraft:crafting_shapeless','minecraft:smelting','minecraft:blasting','minecraft:stonecutting']:
  if 'key' in d:ins=list(d['key'].values())+(['crafting_table'] if max(len(d['pattern']),len(d['pattern'][0]))>2 else [])
  elif 'ingredients' in d:ins=d['ingredients']+(['crafting_table'] if len(d['ingredients'])>4 else [])
  else:ins=[d['ingredient']]+(['stonecutter'] if 'stonecutting' in t else ['blast_furnace' if 'blasting' in t else 'furnace','coal'])
 elif t=='powah:energizing':ins=d['ingredients']+['powah:energizing_orb','powah:energizing_rod_basic','env:fe']
 elif t=='ae2:inscriber':ins=list(d['ingredients'].values())+['ae2:inscriber','env:fe']
 elif t=='mekanism:enriching':ins=[d['input'],'mekanism:enrichment_chamber','env:fe']
 else:continue
 edge(o,k,ins)
exec(Path('pack/more.py').read_text())
def solve():
 proof={}
 while True:
  before=len(proof)
  for o,options in edges.items():
   if o in proof:continue
   for k,inputs in options:
    chosen=[next((v for v in group if v in proof),None) for group in inputs]
    if None not in chosen:
     proof[o]=(k,chosen);break
  if len(proof)==before:return proof
def report(proof,targets):
 for g in targets:
  if g in proof:continue
  bad=[(k,[group[:2] for group in inputs if not any(v in proof for v in group)]) for k,inputs in edges[g]]
  print(g,str(sorted(bad,key=lambda x:len(x[1]))[:2])[:225])
if __name__=='__main__':
 proof=solve();print(len(R),len(proof));report(proof,sys.argv[1:] or goals)





