import json
from pathlib import Path
p=Path('pack/Meridian')
def write(f,d):
 a=p/(f+'.json');a.parent.mkdir(exist_ok=True,parents=True);a.write_text(json.dumps(d,ensure_ascii=False,indent=2),encoding='utf8')
lang={}
for k,n,t in [('blank','Осмиевая заготовка','iron_ingot'),('matrix','Штампованная матрица','netherite_scrap'),('coil','Катушка источника','echo_shard'),('lens','Линза Эфира','ender_eye'),('chip','Рунный процессор','prismarine_crystals'),('heart','Сердце станции','heart_of_the_sea'),('crown','Корона Меридиана','nether_star')]:
 lang['item.meridian.'+k]=n
 write('assets/meridian/models/item/'+k,{'parent':'minecraft:item/generated','textures':{'layer0':'minecraft:item/'+t,'layer1':'minecraft:item/'+('blaze_powder' if k in ['heart','coil','matrix'] else 'amethyst_shard')}})
for l in ['ru_ru','en_us']:write('assets/meridian/lang/'+l,lang)
items=set(Path('pack/items').read_text(encoding='utf8').splitlines())
def chk(x):
 if not x.startswith(('meridian:','minecraft:')) and x not in items:print('check',x)
 return x
def ing(x):return dict(item=chk(x))
def stack(x,n=1):return dict(id=chk(x),count=n)
def recipe(k,t,**d):write('data/meridian/recipe/'+k,dict(type=t,**d))
def craft(k,o,n,s):recipe(k,'minecraft:crafting_shapeless',ingredients=list(map(ing,s.split())),result=stack(o,n))
def energy(k,o,n,e,s):recipe(k,'powah:energizing',energy=e,ingredients=list(map(ing,s.split())),result=stack(o,n))
craft('blank','meridian:blank',4,'mekanism:ingot_osmium create:andesite_alloy immersiveengineering:wirecoil_copper ars_nouveau:source_gem')
recipe('matrix','create:pressing',ingredients=[ing('meridian:blank')],results=[stack('meridian:matrix')])
energy('coil','meridian:coil',2,80000,'meridian:matrix mekanism:alloy_infused ars_nouveau:source_gem irons_spellbooks:arcane_essence')
craft('lens','meridian:lens',2,'aether:zanite_gemstone occultism:spirit_attuned_gem primalmagick:primalite_ingot meridian:coil minecraft:glass')
recipe('chip','ae2:inscriber',mode='press',ingredients=dict(top=ing('meridian:matrix'),middle=ing('ae2:engineering_processor'),bottom=ing('meridian:coil')),result=stack('meridian:chip',2))
craft('heart','meridian:heart',1,'meridian:lens meridian:chip create:precision_mechanism industrialforegoing:plastic mekanism:alloy_atomic powah:crystal_niotic ars_nouveau:arcane_core ae2:fluix_crystal minecraft:nether_star')
energy('crown','meridian:crown',1,25000000,'meridian:heart mekanism:pellet_polonium cataclysm:ignitium_ingot minecraft:dragon_breath ars_nouveau:wilden_tribute powah:crystal_nitro')
for k,o,n,s in [
 ('infusion','mekanism:alloy_infused',4,'meridian:matrix minecraft:redstone minecraft:iron_ingot minecraft:iron_ingot'),
 ('precision','create:precision_mechanism',2,'meridian:coil create:electron_tube create:brass_sheet create:cogwheel create:large_cogwheel'),
 ('casing','mekanism:steel_casing',2,'meridian:matrix immersiveengineering:component_steel minecraft:glass minecraft:glass'),
 ('processor','ae2:logic_processor',3,'meridian:chip minecraft:gold_ingot minecraft:redstone ae2:silicon'),
 ('core','mekanism:teleportation_core',2,'meridian:lens minecraft:ender_pearl mekanism:alloy_reinforced ae2:fluix_crystal'),
 ('frame','industrialforegoing:machine_frame_simple',2,'meridian:chip industrialforegoing:machine_frame_pity industrialforegoing:plastic minecraft:nether_brick'),
 ('ultimate','mekanism:ultimate_control_circuit',4,'meridian:chip mekanism:elite_control_circuit mekanism:alloy_atomic'),
 ('tribute','minecraft:dragon_egg',1,'meridian:heart minecraft:dragon_breath minecraft:end_crystal minecraft:dragon_head'),
 ('star','minecraft:nether_star',3,'meridian:crown minecraft:wither_skeleton_skull minecraft:soul_sand'),
 ('antimatter','mekanism:pellet_antimatter',1,'meridian:crown mekanism:pellet_polonium mekanism:pellet_polonium minecraft:netherite_block')]:craft(k,o,n,s)
for k,i,o,n in [('quartz','occultism:amethyst_dust','ars_nouveau:source_gem',1),('source','ars_nouveau:source_gem','ae2:certus_quartz_crystal',2),('zanite','aether:zanite_gemstone','ae2:fluix_crystal',3)]:
 recipe(k,'mekanism:enriching',input=dict(item=i,count=1),output=stack(o,n))
energy('essence','irons_spellbooks:arcane_essence',2,25000,'ars_nouveau:source_gem minecraft:lapis_lazuli minecraft:glowstone_dust')
