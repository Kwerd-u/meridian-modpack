world('archwood','ars_nouveau:purple_archwood_log ars_nouveau:blue_archwood_log','iron_axe')
world('strip','stripped_oak_log','iron_axe oak_log')
world('datura','occultism:datura','iron_hoe')
world('spirit_fire','env:spirit','flint_and_steel occultism:datura')
world('wildens','ars_nouveau:wilden_horn ars_nouveau:wilden_spike ars_nouveau:wilden_wing','ars_nouveau:ritual_brazier ars_nouveau:ritual_wilden_summon iron_sword')
world('ritual','ars_nouveau:wilden_tribute','ars_nouveau:ritual_wilden_summon ars_nouveau:ritual_brazier ars_nouveau:wilden_horn ars_nouveau:wilden_spike ars_nouveau:wilden_wing diamond_sword')
world('arena','cataclysm:burning_ashes','blaze_rod diamond_sword')
world('ignis','cataclysm:ignitium_ingot','cataclysm:burning_ashes diamond_sword')
world('latex','industrialforegoing:dryrubber','industrialforegoing:fluid_extractor industrialforegoing:latex_processing_unit water_bucket oak_log env:fe')
for k,d in R.items():
 t=d['type']
 if t in ['create:pressing','create:item_application','create:mixing'] and d.get('results'):
  result=d['results'][0]
  if 'id' not in result:continue
  tools={'create:pressing':['create:mechanical_press','env:rotation'],'create:item_application':[],'create:mixing':['create:mechanical_mixer','create:basin','env:rotation']}[t]
  if d.get('heat_requirement','none')!='none':tools=tools+['create:blaze_burner','blaze_rod']
  edge(result['id'],k,d['ingredients']+tools)
 if t=='mekanism:metallurgic_infusing':
  medium=d['chemical_input'].get('tag','').split(':')[-1]
  mat={'tin':'mekanism:dust_tin','redstone':'redstone','carbon':'coal','diamond':'mekanism:dust_diamond','refined_obsidian':'mekanism:dust_refined_obsidian'}.get(medium)
  if mat:edge(d['output']['id'],k,[d['item_input'],mat,'mekanism:metallurgic_infuser','env:fe'])
 if t=='ars_nouveau:imbuement' and 'source_gem' in str(d.get('output')):
  edge(d['output']['id'],k,[d['input'],'ars_nouveau:imbuement_chamber'])
 if t=='ae2:transform' and 'fluix_crystal' in k:edge(d['result']['id'],k,d['ingredients']+['water_bucket'])
 if t=='ae2:charger':edge(d['result']['id'],k,[d['ingredient'],'ae2:charger','env:fe'])
 if t=='occultism:spirit_fire' and 'spirit_attuned_gem' in k:edge(d['result']['id'],k,[d['ingredient'],'env:spirit'])
world('catch_blaze','create:blaze_burner','create:empty_blaze_burner blaze_rod')
world('shrines',' '.join('primalmagick:essence_dust_'+s for s in 'earth sea sky sun moon'.split()),'iron_pickaxe')
world('wand_transform','primalmagick:arcane_workbench','crafting_table primalmagick:mundane_wand')
world('research_primalite','env:primalite','primalmagick:arcane_workbench')
world('fission','mekanism:nuclear_waste','mekanismgenerators:fission_reactor_casing mekanismgenerators:fission_reactor_port mekanismgenerators:control_rod_assembly mekanismgenerators:fission_fuel_assembly mekanism:fissile_fuel mekanism:electric_pump water_bucket mekanism:radioactive_waste_barrel')
for k,d in R.items():
 t=d['type']
 if t=='sophisticatedbackpacks:basic_backpack':edge(d['result']['id'],k,list(d['key'].values())+['crafting_table'])
 if k=='primalmagick:primalite_ingot':edge(d['result']['id'],k,d['ingredients']+['env:primalite'])
 if k=='arseng:source_cell_housing':edge(d['result']['id'],k,d['pedestalItems']+[d['reagent'],'ars_nouveau:enchanting_apparatus','ars_nouveau:arcane_core','ars_nouveau:arcane_pedestal'])
 if k=='ars_nouveau:imbuement_manipulation_essence':edge(d['output']['id'],k,d['pedestalItems']+[d['input'],'ars_nouveau:arcane_pedestal','ars_nouveau:imbuement_chamber','ars_nouveau:source_jar','ars_nouveau:agronomic_sourcelink','wheat_seeds'])
 if t=='mekanism:crushing':edge(d['output']['id'],k,[d['input'],'mekanism:crusher','env:fe'])
 if k=='mekanism:separator/water':
  for side in ['left','right']:edge(d[side+'_chemical_output']['id'],k,['water_bucket','mekanism:electrolytic_separator','env:fe'])
 if k=='mekanism:rotary/water_vapor':edge(d['chemical_output']['id'],k,['water_bucket','mekanism:rotary_condensentrator','env:fe'])
 if k=='mekanism:rotary/ethene':edge('env:liquid_ethene',k,[d['chemical_input']['chemical'],'mekanism:rotary_condensentrator','env:fe'])
 if t=='mekanism:reaction' and k.split('/')[-1] in ['ethene_oxygen','water_hydrogen','coals','from_reaction'] and 'item_output' in d and 'chemical' in d.get('chemical_input',{}):
  req=[d['item_input'],d['chemical_input']['chemical'],{'minecraft:water':'water_bucket','c:ethene':'env:liquid_ethene'}.get(d['fluid_input'].get('tag'),'unknown'),'mekanism:pressurized_reaction_chamber','env:fe']
  for name in ['item_output','chemical_output']:
   if name in d:edge(d[name]['id'],k,req)
 if t=='mekanism:chemical_infusing' and all('chemical' in d[a] for a in ('left_input','right_input')):edge(d['output']['id'],k,[d['left_input']['chemical'],d['right_input']['chemical'],'mekanism:chemical_infuser','env:fe'])
 if k in ['mekanism:processing/uranium/uranium_oxide','mekanism:oxidizing/sulfur_dioxide']:edge(d['output']['id'],k,[d['input'],'mekanism:chemical_oxidizer','env:fe'])
 if k=='mekanism:processing/uranium/hydrofluoric_acid':edge(d['output']['id'],k,[d['item_input'],d['chemical_input']['chemical'],'mekanism:chemical_dissolution_chamber','env:fe'])
 if k=='mekanism:processing/uranium/fissile_fuel':edge(d['output']['id'],k,[d['input']['chemical'],'mekanism:isotopic_centrifuge','env:fe'])
 if k=='mekanism:processing/lategame/polonium':edge(d['output']['id'],k,[d['input']['chemical'],'mekanism:solar_neutron_activator'])
 if k=='mekanism:processing/refined_obsidian/ingot/from_dust':edge(d['output']['id'],k,[d['item_input'],'mekanism:ingot_osmium','mekanism:osmium_compressor','env:fe'])

world('binding_foliot','occultism:book_of_binding_bound_foliot','book ink_sac env:spirit')
rit='occultism:ritual/summon_foliot_crusher'
edge('env:foliot',rit,R[rit]['ingredients']+[R[rit]['activation_item'],'env:spirit'])
crush='occultism:crushing/amethyst_dust_from_gem'
edge(tags[R[crush]['result']['tag']][0],crush,[R[crush]['ingredient'],'env:foliot'])



# Model the actual expert precision assembly route (qualitative reachability, not the 5-loop duration).
for k,d in R.items():
 if k=='meridian:precision' and d['type']=='create:sequenced_assembly':
  ins=[d['ingredient'],'create:deployer','create:mechanical_press','env:rotation']
  for step in d['sequence']:ins.extend(step['ingredients'][1:])
  edge(d['results'][0]['id'],k,ins)

# Explicit snapshot-backed observations and machine recipes needed by expert gates.
# These model the existence of an obtainable route, not actual in-game machine operation.
world('meteor_stone','ae2:sky_stone_block','iron_pickaxe ae2:meteorite_compass')
world('latex_bucket','industrialforegoing:latex_bucket','industrialforegoing:fluid_extractor oak_log bucket env:fe')
world('pink_slime','env:pink_slime','industrialforegoing:mob_slaughter_factory iron_sword env:fe')
for k,d in R.items():
 if d.get('type')=='industrialforegoing:dissolution_chamber' and k in (
  'industrialforegoing:dissolution_chamber/simple_machine_frame',
  'industrialforegoing:dissolution_chamber/advanced_machine_frame',
  'industrialforegoing:dissolution_chamber/range_addon_tier_1',
  'industrialforegoing:dissolution_chamber/pink_slime_ingot'):
  fluid={'industrialforegoing:latex':'industrialforegoing:latex_bucket','industrialforegoing:pink_slime':'env:pink_slime'}[d['inputFluid']['fluid']]
  edge(d['output']['id'],k,d['input']+[fluid,'industrialforegoing:dissolution_chamber','env:fe'])
 if k=='ars_nouveau:dominion_wand':
  edge(d['result']['id'],k,d['pedestalItems']+[d['reagent'],'ars_nouveau:enchanting_apparatus','ars_nouveau:arcane_core','ars_nouveau:arcane_pedestal'])
 if k=='ars_nouveau:glyph_light':
  edge(d['output']['id'],k,d['inputs']+['ars_nouveau:scribes_table'])

# Aeronautics 1.3.3: qualitative recipe routes from the pinned bundled modules.
world('honey','honey_bottle','glass_bottle honeycomb')
for k,d in R.items():
 if k.startswith('simulated:sequenced_assembly/'):
  ins=[d['ingredient'],'env:rotation']
  for step in d['sequence']:
   ins.append({'create:cutting':'create:mechanical_saw','create:pressing':'create:mechanical_press','create:deploying':'create:deployer'}[step['type']])
   ins.extend(step['ingredients'][1:])
  edge(d['results'][0]['id'],k,ins)
 if k=='simulated:filling/honey_glue':
  edge('simulated:honey_glue',k,[d['ingredients'][0],'honey_bottle','create:spout','create:mechanical_pump','env:rotation'])
 if k=='simulated:mechanical_crafting/docking_connector':
  edge(d['result']['id'],k,list(d['key'].values())+['create:mechanical_crafter','env:rotation'])
 if k=='aeronautics:crushing/end_stone_powder':
  edge('aeronautics:end_stone_powder',k,d['ingredients']+['create:crushing_wheel','env:rotation'])
