from pathlib import Path
import json
p=Path('config/ftbquests/quests')
for d in ['chapters','lang']:(p/d).mkdir(parents=True,exist_ok=True)
lang={};ids={};items=set(Path('pack/items').read_text(encoding='utf8').splitlines())
def code(i):return f'{0x4100000000000000+i:016X}'
def save(path,v):path.write_text(json.dumps(v,ensure_ascii=False,indent=2),encoding='utf8')
def chapter(i,title,rows):
 c=code(i);lang['chapter.'+c+'.title']=title
 a=[];col={}
 for j,line in enumerate(rows.strip().splitlines()):
  name,prev,y,item,title,hint,reward=line.split('|')
  deps=prev.split();x=max([col.get(d,-1) for d in deps]+[-1])+1;col[name]=x
  base=1000*i+j*4+100;q=code(base);ids[name]=q
  lang['quest.'+q+'.title']=title;lang['quest.'+q+'.quest_desc']=[hint]
  if not item.startswith(('minecraft:','meridian:')) and item not in items:print('check',item)
  count,r=reward.split()
  a.append(dict(id=q,x=x*2.0,y=float(y)*2,dependencies=[ids[k] for k in deps],tasks=[dict(id=code(base+1),type='item',item=dict(id=item,count=1))],rewards=[dict(id=code(base+2),type='item',item=dict(id=r,count=1),count=int(count))]))
 save(p/'chapters'/f'meridian_{i}.snbt',dict(id=c,order_index=i-1,filename=f'meridian_{i}',group='',default_quest_shape='circle',quests=a))
 for l in ['ru_ru','en_us']:save(p/'lang'/(l+'.snbt'),lang)
chapter(1,'I. Место для мастерской','''
base||0|minecraft:crafting_table|Точка отсчёта|Сделайте верстак. Книга проверяет предметы в инвентаре и оставляет их вам. Рецепты ищите в JEI по клавише R, применения по U.|8 minecraft:bread
iron|base|0|minecraft:iron_ingot|Смена инструмента|Выплавьте железо. Запасите медь, цинк и осмий для трёх производственных линий.|8 minecraft:coal
bag|iron|-1|sophisticatedbackpacks:backpack|В дорогу|Сшейте рюкзак из кожи, нитей и сундука. Оставьте место для трофеев.|4 minecraft:leather
pot|iron|1|farmersdelight:cooking_pot|Обед на смену|Сделайте кастрюлю и установите над костром. Для готовых блюд положите в неё миски.|12 minecraft:carrot
alloy|iron|0|create:andesite_alloy|Горная порода|Соедините андезит с самородками железа или цинка. Сплав понадобится для валов и заготовок.|8 minecraft:andesite
wheel|alloy|0|create:water_wheel|Сила течения|Установите колесо у потока воды. Передайте вращение валом к прессу.|4 create:shaft
press|wheel|0|create:mechanical_press|Первый удар|Соберите пресс. Под ним оставьте один блок воздуха и поставьте депо. Сплющите медь в листы.|4 minecraft:copper_ingot
hammer|iron|2|immersiveengineering:hammer|Инженерный молоток|Сделайте молоток инженера. Им можно получить пластины до запуска пресса.|4 minecraft:iron_ingot
wire|hammer|2|immersiveengineering:wirecoil_copper|Низкое напряжение|Нарежьте медную проволоку кусачками и намотайте на палочку. Сохраните катушку для сплава.|4 minecraft:redstone
way|bag|-1|waystones:waystone|Домашний маяк|Изготовьте путевой камень или добудьте его в деревне. Активируйте у входа на базу.|3 minecraft:emerald
''')
chapter(2,'II. Искра и осмий','''
os|iron|0|mekanism:ingot_osmium|Белый металл|Переплавьте сырой осмий. Не расходуйте последний слиток на инструменты.|6 minecraft:redstone
gen|os|0|mekanismgenerators:heat_generator|Тепло недр|Поставьте тепловой генератор рядом с лавой. Для быстрого пуска используйте топливо.|8 minecraft:coal
inf|gen|0|mekanism:metallurgic_infuser|Красная линия|Подведите энергию от теплового генератора к металлургическому наполнителю. Сначала загрузите красную пыль, затем медный слиток.|6 minecraft:iron_ingot
red|inf|0|mekanism:alloy_infused|Сплав для электроники|Для наполненного сплава обработайте медь красной пылью. Для базовой схемы замените медь осмием.|8 minecraft:redstone
steel|inf|1|mekanism:steel_casing|Стальной корпус|Пропустите железо дважды через наполнитель с углеродом. Выплавьте сталь из пыли и соберите корпус.|4 minecraft:glass
enrich|steel|1|mekanism:enrichment_chamber|Обогатительный цех|Соберите камеру обогащения. Проверьте рецепты самоцветов Меридиана через JEI.|4 minecraft:amethyst_shard
orb|red|0|powah:energizing_orb|Сфера энергии|Соберите сферу Powah. Стержни рядом со сферой должны получать FE по кабелю.|8 minecraft:quartz
rod|orb|0|powah:energizing_rod_basic|Направленный разряд|Сначала сделайте начальный стержень и улучшите его до базового. Понадобится кварц Нижнего мира. Несколько стержней рядом со сферой ускоряют один процесс.|4 minecraft:gold_ingot
''')
chapter(3,'III. Ремесло чародея','''
book|iron|0|ars_nouveau:novice_spell_book|Первые глифы|Соедините книгу с четырьмя железными инструментами — мечом, киркой, лопатой и топором. Начните с простого заклинания добычи.|6 minecraft:lapis_lazuli
imb|book|0|ars_nouveau:imbuement_chamber|Насыщение|Поставьте камеру насыщения и положите внутрь аметист или лазурит. Процесс работает и без запаса источника.|4 minecraft:amethyst_shard
gem|imb|0|ars_nouveau:source_gem|Застывший источник|Заберите самоцвет. Часть оставьте для матриц, часть отправьте в обогащение для AE2.|4 minecraft:gold_ingot
jar|gem|-1|ars_nouveau:source_jar|Батарея волшебника|Поставьте банку у агрономического источника рядом с растущими посевами.|8 minecraft:wheat_seeds
arc|jar|-1|ars_nouveau:arcane_core|Сердцевина алтаря|Создайте магическое ядро. Над ним ставится зачаровывающий аппарат.|4 minecraft:obsidian
apparatus|arc|-1|ars_nouveau:enchanting_apparatus|Круг пьедесталов|Соберите аппарат и расставьте вокруг него восемь пьедесталов для сложных ритуалов.|4 minecraft:blaze_powder
ess|gem|0|irons_spellbooks:arcane_essence|Чернила и искры|Найдите эссенцию в добыче магов или зарядите самоцвет, лазурит и светопыль в сфере Powah.|3 minecraft:glowstone_dust
spirit|gem|1|occultism:spirit_attuned_gem|Контракт с духом|Выбросьте плод демонической мечты Occultism на землю и подожгите его огнивом. Бросьте алмаз в получившийся огонь духов и подберите настроенный самоцвет.|2 minecraft:diamond
primal|gem|2|primalmagick:primalite_ingot|Первичная металлургия|Откройте исследование праймалита в Primal Magick. На магическом верстаке соедините железо с пылью пяти эссенций — земли, моря, неба, солнца и луны.|4 minecraft:gold_ingot
''')
chapter(4,'IV. Цифровая фабрика','''
blank|press wire os gem|0|meridian:blank|Четыре ремесла|Соедините андезитовый сплав, осмий, медную катушку и самоцвет источника. Одна партия даёт четыре заготовки.|4 minecraft:copper_ingot
matrix|blank|0|meridian:matrix|Точное давление|Обработайте заготовку механическим прессом Create. Отложите две матрицы для высекателя.|4 minecraft:redstone
coil|matrix ess rod|0|meridian:coil|Магнитное поле|Зарядите матрицу вместе с наполненным сплавом, самоцветом и магической эссенцией. Нужно 80 000 FE.|2 ae2:certus_quartz_crystal
cert|enrich gem|1|ae2:certus_quartz_crystal|Кварц из самоцветов|Камера обогащения превратит самоцвет источника в пару кристаллов истинного кварца.|4 minecraft:quartz
charge|cert|1|ae2:charger|Смена заряда|Подключите зарядник AE2 к генератору. Зарядите кристалл истинного кварца.|4 minecraft:redstone
fluix|charge|1|ae2:fluix_crystal|Реакция в воде|Бросьте заряженный кварц, красную пыль и кварц Нижнего мира в один источник воды.|4 minecraft:gold_ingot
ins|fluix|1|ae2:inscriber|Высекатель|Соберите высекатель. Найдите метеорит компасом AE2 и заберите прессы из центра.|2 minecraft:diamond
proc|ins|1|ae2:engineering_processor|Алмазная печать|Отпечатайте алмаз инженерным прессом. Соедините отпечаток с красной пылью и печатным кремнием.|4 minecraft:redstone
chip|proc coil|0|meridian:chip|Рунный процессор|В высекатель сверху положите матрицу, в центр инженерный процессор, вниз катушку источника.|2 ae2:fluix_crystal
drive|proc|1|ae2:drive|Серверная стойка|Соберите МЭ-накопитель и подключите к сети через приёмщик энергии.|4 minecraft:glass
cell|drive|1|ae2:item_storage_cell_1k|Первые байты|Вставьте предметную ячейку в накопитель. Подключите терминал для доступа к предметам.|4 minecraft:redstone
gas|cell|2|appmek:chemical_storage_cell_1k|Газ в сети|Соберите химическую ячейку Applied Mekanistics для хранения веществ Mekanism.|4 minecraft:iron_ingot
mana|cell jar|0|arseng:source_storage_cell_1k|Магия в сети|На зачаровывающем аппарате превратите корпус предметной ячейки AE2 в корпус для источника. На пьедесталы поставьте четыре слитка золота, два самоцвета источника и две эссенции манипуляции. Добавьте компонент памяти 1К на верстаке.|4 ars_nouveau:source_gem
''')
chapter(5,'V. Экспедиция за линзой','''
nether|red|0|minecraft:blaze_rod|Крепость в огне|Посетите крепость Нижнего мира. Соберите стержни и светокамень для двух порталов.|8 minecraft:glowstone
sky|nether|0|aether:ambrosium_shard|Над облаками|Сложите рамку из светокамня и активируйте водой. В Эфире добудьте амброзий. Держитесь подальше от края острова.|8 minecraft:bread
zan|sky|0|aether:zanite_gemstone|Фиолетовая жила|Добудьте занит на островах Эфира. Лишние камни можно обогатить до кристаллов флюикса.|3 minecraft:golden_apple
lens|zan spirit primal coil|0|meridian:lens|Линза Эфира|Соедините занит, настроенный самоцвет, праймалит, стекло и катушку источника.|4 minecraft:ender_pearl
eye|nether|1|minecraft:ender_eye|Путь к цитадели|Сделайте око Края. Найдите перестроенную крепость YUNG и подготовьте пустые бутылки.|4 minecraft:glass_bottle
breath|eye|1|minecraft:dragon_breath|Вдох дракона|Наполните бутылку в фиолетовом облаке дракона. Если он уже побеждён, возродите его четырьмя кристаллами Края.|2 minecraft:diamond
wing|breath|1|minecraft:elytra|За горизонтом|Исследуйте внешние острова и найдите корабль города Края.|32 minecraft:firework_rocket
wild|apparatus|2|ars_nouveau:wilden_tribute|Дань охотника|На ритуальной жаровне запустите обычный призыв дикарей ради трофеев. Следующий призыв до активации усильте сразу тремя предметами — шипом, рогом и крылом дикаря. Химера разрушает блоки вокруг жаровни, поэтому вызывайте её вдали от базы. Победите её и сохраните дань для короны.|4 minecraft:golden_apple
ign|nether|3|cataclysm:ignitium_ingot|Кузня Игниса|На горящей арене Cataclysm победите Ignited Revenant. Поместите выпавший пепел Burning Ashes на алтарь, победите Игниса и заберите игнитовый слиток.|1 minecraft:netherite_ingot
''')
chapter(6,'VI. Сердце станции','''
extract|chip|0|industrialforegoing:fluid_extractor|Каучуковый лес|Направьте экстрактор на бревно. Выведите латекс в резервуар, прежде чем менять породу дерева.|8 minecraft:oak_log
latex|extract|0|industrialforegoing:latex_processing_unit|Латекс и вода|Подведите воду, латекс и FE к переработчику. В этой версии машина сразу выдаёт сухую резину. Отправьте её в печь.|4 minecraft:iron_ingot
plastic|latex|0|industrialforegoing:plastic|Полимерный лист|Переплавьте сухую резину в пластик. Оставьте один лист для сердца станции.|4 minecraft:redstone
precision|coil|-1|create:precision_mechanism|Часовая точность|Используйте линию сборки Create или соедините катушку с электронной лампой, латунным листом и двумя размерами шестерён.|4 minecraft:gold_ingot
niotic|rod|1|powah:crystal_niotic|Синий разряд|Зарядите алмаз в сфере Powah. Усильте стержни, если процесс идёт медленно.|2 minecraft:diamond
atomic|enrich|2|mekanism:alloy_atomic|Атомная решётка|В дробителе измельчите алмаз и обсидиан отдельно. Алмазной пылью в наполнителе усилите сплав и отдельно очистите обсидиановую пыль. Обработайте усиленный сплав очищенной пылью обсидиана.|4 minecraft:obsidian
star|nether|3|minecraft:nether_star|Звезда под землёй|Подготовьте три черепа скелетов-иссушителей и четыре блока песка душ. Вызовите босса вдали от фабрики.|4 minecraft:golden_apple
heart|plastic precision niotic atomic star lens chip arc fluix|0|meridian:heart|Девять узлов|Откройте рецепт сердца через JEI. Соберите на верстаке девять компонентов из лабораторий, фабрики и экспедиции.|2 minecraft:netherite_scrap
nitro|niotic star|1|powah:crystal_nitro|Красный предел|Положите в сферу звезду Незера, два блока красного камня и блок пылающих кристаллов. Заряд в 20 миллионов FE даст 16 нитрокристаллов.|4 minecraft:blaze_rod
''')
chapter(7,'VII. Меридиан','''
sep|atomic|0|mekanism:electrolytic_separator|Разделение воды|Соберите электролизёр для кислорода и водорода. Предусмотрите отвод обоих продуктов.|4 minecraft:iron_ingot
case|sep|0|mekanismgenerators:fission_reactor_casing|Реакторный зал|Изготовьте корпус реактора деления. До запуска подготовьте контур охлаждения, аварийное отключение и отвод отходов в мире игры.|8 mekanism:ingot_lead
fuel|case|0|mekanismgenerators:fission_fuel_assembly|Топливная сборка|Установите сборки и управляющие стержни. Проверьте подачу воды и отвод пара при минимальной скорости.|4 minecraft:gold_ingot
sun|fuel|0|mekanism:solar_neutron_activator|Под открытым небом|Для солнечного активатора понадобится лист HDPE. В реакционной камере из биотоплива, воды и водорода получите субстрат и этилен. Сжижайте этилен в роторном конденсаторе. Субстрат, жидкий этилен и кислород дадут гранулы HDPE. Обогатите три гранулы в лист. Поставьте активатор под открытым небом и подайте в него отходы реактора.|4 minecraft:glass
prc|sep|1|mekanism:pressurized_reaction_chamber|Камера реакций|Соберите реактор под давлением. Для полониевых гранул потребуются полоний, вода и пыль флюорита.|8 minecraft:redstone
pol|sun prc|0|mekanism:pellet_polonium|Тяжёлое топливо|На одну гранулу нужны 1000 мВ полония, ведро воды и пыль флюорита. Освободите выход для отработанных отходов.|2 minecraft:diamond
crown|pol heart wild ign breath nitro|0|meridian:crown|Корона Меридиана|Зарядите сердце станции в сфере Powah вместе с гранулой, слитком Игниса, дыханием дракона, данью и нитро-кристаллом. Запасите 25 миллионов FE.|1 minecraft:dragon_egg
anti|crown|0|mekanism:pellet_antimatter|После финала|Получите антиматерию в сверхкритическом фазовом сдвигателе или потратьте корону, две гранулы полония и незеритовый блок на альтернативный рецепт.|1 meridian:crown
''')
print(len(ids))

# Supplemental guides preserve the IDs of all legacy quests.
from guides import generate
generate()
