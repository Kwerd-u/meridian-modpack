"""Expert progression: deliberately planar production spine and unlocked practice lanes.

The quest identity (quest, task, reward ID) is independent of page placement.
A stage's final quest unlocks the following stage; side lanes never gate the spine.
Recipe gates are independently installed through KubeJS, not through quest completion flags.
"""
import hashlib,json
from pathlib import Path

def source_id(key,kind):
    return '43'+hashlib.sha256(f'meridian-expert/{key}/{kind}'.encode()).hexdigest()[:14].upper()

def arrange(root,code,lang,records):
    plan=json.loads((root/'pack/expert-plan.json').read_text(encoding='utf-8'))
    by_key={q['key']:q for q in records}
    if len(by_key)!=len(records):raise ValueError('duplicate authored quest keys')
    for row in plan.get('new_quests',[]):
        k=row['key'];assert k not in by_key
        q={'id':source_id(k,'quest'),'key':k,'task':source_id(k,'task'),'item':row['item'],
           'reward':source_id(k,'reward'),'reward_item':'minecraft:bread','reward_count':2}
        by_key[k]=q
        lang[f'quest.{q["id"]}.title']=row['title']
        lang[f'quest.{q["id"]}.quest_desc']=[row['guide']]
    # Replace obsolete instructions about the seven old independent chapters and changed recipes.
    notes={
      'gen':'Рецепт сборки изменён: два медных слитка заменены медной пластиной Create и медной катушкой Immersive Engineering. Получите их в главе I, затем собирайте тепловой генератор Mekanism.',
      'orb':'В нижнем центральном слоте рецепта сферы теперь нужен наполненный сплав Mekanism, а не диэлектрический стержень. Это первая связь двух FE-технологий.',
      'imb':'В центральный слот камеры насыщения добавлена энергизированная сталь Powah. Сначала получите её в сфере, затем разверните магическую лабораторию.',
      'blank':'Рецепт на 4 осмиевых заготовки: осмий, андезитовый сплав, медная катушка IE, самоцвет источника, энергизированная сталь Powah и эссенция манипуляции Ars. Теперь нужна работа камеры насыщения с пьедесталами и банкой Source.',
      'coil':'Партия из 2 катушек в сфере Powah: матрица, наполненный сплав, самоцвет источника, магическая эссенция Iron’s Spells, настроенный самоцвет Occultism и праймалит Primal Magick. 80 000 FE. Сфера принимает шесть компонентов; это узел, связывающий обе промышленные и три магические ветви.',
      'charge':'В пустой центральный слот зарядника AE2 добавлена штампованная матрица. После сборки зарядите настоящий кварц от FE.',
      'ins':'В центр высекателя AE2 добавлена катушка источника. Прессы ищите в метеоритах; процессоры получаются штатным высеканием.',
      'drive':'В центр МЭ-накопителя добавлен рунный процессор Меридиана. Подключите приёмщик энергии и кабели; процессор не заменяет ячейку.',
      '10.controller':'Один угловой блок контроллера заменён рунным процессором. Укажите каналы по каждой грани, не объединяйте несовместимые пути.',
      '10.provider':'В пустом центральном слоте поставщика шаблонов теперь рунный процессор. Формы блока и кабельного устройства конвертируются, но обе требуют первоначального крафта поставщика.',
      '15.controller':'В одном кварцевом слоте контроллера ящиков теперь логический процессор AE2. Создайте связанный склад и подключите его шиной хранения.',
      '15.router':'Один угловой слиток железа заменён логическим процессором AE2. Партия по-прежнему даёт четыре маршрутизатора.',
      '15.xnet':'В нижнем центральном слоте контроллера XNet теперь логический процессор AE2. Создайте канал передачи предметов между двумя сундуками.',
      '14.pity':'Две угловые позиции базового корпуса теперь требуют рунный процессор AE2/Меридиана и стальной компонент Immersive Engineering. Корпус связывает цифровую фабрику с промышленной.',
      '14.advanced':'Для продвинутого корпуса в камере растворения используйте простой корпус, два пластика, два незеритовых лома, два золотых слитка, алмазную шестерню и 500 мВ розовой слизи. Розовую слизь даёт Mob Slaughter Factory. JEI показывает точные слоты.',
      'precision':'Экспертный механизм точности больше не получается обычным крафтом из золотого листа. Положите катушку источника на линию Create и пропустите через развёртыватели с малой шестернёй, большой шестернёй и железным самородком. Повторите пять циклов; получите два механизма без случайного брака. Используйте ленту, фильтр и возврат незавершённых деталей.',
      '08.prec_line':'Тот же экспертный рецепт из катушки источника: три развёртывателя, пять циклов; два готовых механизма. Обычный золотой лист больше не является исходной деталью.',
      'lens':'На верстаке соедините занит Эфира, настроенный самоцвет, праймалит, катушку, стекло, пластик Industrial Foregoing логический процессор AE2 и гироскопический механизм Aeronautics. Получите две линзы; одну отложите для солнечного активатора.',
      'prc':'В одном верхнем слоте стального слитка камеры реакций теперь пластик Industrial Foregoing. Используйте эту машину для HDPE и полония; не смешивайте химические линии.',
      'case':'В один свободный угол корпуса реактора добавлен рунный процессор. Рецепт даёт четыре корпуса; заранее рассчитайте запас процессоров и свинца.',
      'sun':'В центральном нижнем слоте активатора вместо бронзового слитка теперь линза Эфира. Проверьте подачу радиоактивных отходов и отвод полония.',
      'heart':'Для сердца нужны ровно девять компонентов: линза, рунный процессор, механизм точности, продвинутый корпус Industrial Foregoing, атомный сплав, ниотик-кристалл, ячейка Source Ars Énergistique 1К, химическая ячейка Applied Mekanistics 1К и звезда Незера. Проверьте каждую производственную ветку перед сборкой.',
      '11.reactor':'В одном углу стартового блока реактора Powah вместо уранинита теперь рунный процессор. При повышении уровня используются предыдущие корпуса; не путайте его с реактором деления Mekanism.',
    }
    # Keep tutorial details; put the new recipe first so stale alternative text cannot be mistaken for the current recipe.
    replace={'blank','coil','precision','08.prec_line','lens','heart'}
    for k,note in notes.items():
        q=by_key[k];key=f'quest.{q["id"]}.quest_desc'
        if k in replace:lang[key]=[note]
        else:lang[key]=[note]+lang[key]
    assigned=set();chapters={};ordered=[];main_keys=[];previous=None
    def title(q):return lang[f'quest.{q["id"]}.title']
    def put(k,ch,deps,x,y,track):
        if k not in by_key or k in assigned:raise ValueError(f'unknown or repeated expert quest: {k}')
        q=by_key[k];q.update(chapter=ch,deps=[by_key[d]['id'] for d in deps],x=round(float(x),1),y=round(float(y),1),track=track)
        assigned.add(k);chapters.setdefault(ch,[]).append(q);ordered.append(q)
        return q
    for ch,stage in enumerate(plan['main'],1):
        keys=stage['path'].split();assert keys
        lang[f'chapter.{code(ch)}.title']=stage['title']
        for i,k in enumerate(keys):
            # Eight columns, alternating rows. Only the immediately previous quest is visible.
            col=i%8 if i//8%2==0 else 7-i%8
            q=put(k,ch,[previous] if previous else [],col*2.7,(i//8)*3.2,'main')
            desc=lang[f'quest.{q["id"]}.quest_desc']
            header=f'&6Основной маршрут · этап {ch}/{len(plan["main"])} · шаг {i+1}/{len(keys)}&r'
            if previous:
                pq=by_key[previous];header+='\nПредыдущий шаг: '+title(pq)+'.'
            if i==len(keys)-1:
                if ch<len(plan['main']):header+='\nЗавершение этапа открывает '+plan['main'][ch]['title']+'.'
                else:header+='\nФинальный этап.'
                q['checkpoint']=True
            else:header+='\nСледующий шаг: '+title(by_key[keys[i+1]])+'.'
            lang[f'quest.{q["id"]}.quest_desc']=[header]+desc
            previous=k;main_keys.append(k)
    for ch,stage in enumerate(plan['side'],len(plan['main'])+1):
        lang[f'chapter.{code(ch)}.title']=stage['title']
        for lane_index,lane in enumerate(stage['lanes']):
            anchor=lane['unlock']
            if anchor not in main_keys:raise ValueError(f'optional track must attach to main: {anchor}')
            keys=lane['path'].split();previous=anchor
            for i,k in enumerate(keys):
                q=put(k,ch,[previous],i*2.7,lane_index*3.2,'optional')
                header=f'&aПрактикум · {lane["title"]} · {i+1}/{len(keys)}&r\nОткрывается после: {title(by_key[anchor])}. Эта ветка не обязательна для короны.'
                desc=lang[f'quest.{q["id"]}.quest_desc']
                lang[f'quest.{q["id"]}.quest_desc']=[header]+desc
                previous=k
    if assigned!=set(by_key):raise ValueError('unassigned quests: '+', '.join(sorted(set(by_key)-assigned)))
    return chapters,ordered,main_keys
