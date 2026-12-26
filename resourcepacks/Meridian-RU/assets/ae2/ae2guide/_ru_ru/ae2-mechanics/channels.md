---
navigation:
  parent: ae2-mechanics/ae2-mechanics-index.md
  title: "Каналы"
  icon: controller
---

# Каналы

В Applied Energistics 2 [МЭ-сети](me-network-connections.md) используют каналы для подключения [устройств](../ae2-mechanics/devices.md), которым нужны сетевое хранилище и другие сервисы. Каналы похожи на USB-порты компьютера: их количество ограничено. Большинство машин, полноблочных устройств и обычных кабелей пропускают до 8 каналов. Представьте обычный кабель как пучок из восьми отдельных проводов. [Плотные кабели](../items-blocks-machines/cables.md#dense-cable) пропускают до 32 каналов. Ещё два устройства, способных передать 32 канала, — <ItemLink id="me_p2p_tunnel" /> и [квантовый сетевой мост](../items-blocks-machines/quantum_bridge.md). Когда устройство занимает один канал, представьте, что оно забирает один провод из пучка; за ним этот провод уже недоступен.

<GameScene zoom="7" interactive={true}>
  <ImportStructure src="../assets/assemblies/channel_demonstration_1.snbt" />

  <LineAnnotation color="#33ff33" from="1 .4 .7" to="2.4 .4 .7" alwaysOnTop={true}/>
  <LineAnnotation color="#33ff33" from="1 .6 .7" to="2.4 .6 .7" alwaysOnTop={true}/>
  <LineAnnotation color="#33ff33" from="1 .4 .6" to="2.6 .4 .6" alwaysOnTop={true}/>
  <LineAnnotation color="#33ff33" from="1 .6 .6" to="2.6 .6 .6" alwaysOnTop={true}/>
  <LineAnnotation color="#33ff33" from="1 .6 .6" to="2.6 .6 .6" alwaysOnTop={true}/>

  <LineAnnotation color="#33ff33" from="2.4 .6 .7" to="2.4 .6 1.5" alwaysOnTop={true}/>
  <LineAnnotation color="#33ff33" from="2.4 .4 .7" to="2.4 .4 1.5" alwaysOnTop={true}/>
  <LineAnnotation color="#33ff33" from="2.6 .6 .6" to="2.6 .6 1.5" alwaysOnTop={true}/>
  <LineAnnotation color="#33ff33" from="2.6 .4 .6" to="2.6 .4 1.5" alwaysOnTop={true}/>

  <LineAnnotation color="#33ff33" from="2.1 .6 1.5" to="2.4 .6 1.5" alwaysOnTop={true}/>
  <LineAnnotation color="#33ff33" from="2.6 .4 1.5" to="2.9 .4 1.5" alwaysOnTop={true}/>

  <LineAnnotation color="#33ff33" from="2.6 .6 1.5" to="2.6 .9 1.5" alwaysOnTop={true}/>
  <LineAnnotation color="#33ff33" from="2.4 .1 1.5" to="2.4 .4 1.5" alwaysOnTop={true}/>

  <LineAnnotation color="#33ff33" from="1 .6 .4" to="3.5 .6 .4" alwaysOnTop={true}/>
  <LineAnnotation color="#33ff33" from="1 .4 .4" to="3.5 .4 .4" alwaysOnTop={true}/>

  <LineAnnotation color="#33ff33" from="3.5 .6 .4" to="3.5 .9 .4" alwaysOnTop={true}/>
  <LineAnnotation color="#33ff33" from="3.5 .1 .4" to="3.5 .4 .4" alwaysOnTop={true}/>

  <LineAnnotation color="#33ff33" from="1 .6 .3" to="1.5 .6 .3" alwaysOnTop={true}/>
  <LineAnnotation color="#33ff33" from="1 .4 .3" to="1.5 .4 .3" alwaysOnTop={true}/>

  <LineAnnotation color="#33ff33" from="1.5 .6 .3" to="1.5 .9 .3" alwaysOnTop={true}/>
  <LineAnnotation color="#33ff33" from="1.5 .1 .3" to="1.5 .4 .3" alwaysOnTop={true}/>

  <LineAnnotation color="#ff3333" from="3.5 .5 .5" to="5.5 .5 .5" alwaysOnTop={true}>
  Все восемь каналов кабеля заняты, поэтому накопителю не хватает канала.  
  </LineAnnotation>

  <LineAnnotation color="#993333" from="1 .5 .5" to="1.25 .5 .5" alwaysOnTop={true}/>
  <LineAnnotation color="#993333" from="1.5 .5 .5" to="1.75 .5 .5" alwaysOnTop={true}/>
  <LineAnnotation color="#993333" from="2 .5 .5" to="2.25 .5 .5" alwaysOnTop={true}/>
  <LineAnnotation color="#993333" from="2.5 .5 .5" to="2.75 .5 .5" alwaysOnTop={true}/>
  <LineAnnotation color="#993333" from="3 .5 .5" to="3.25 .5 .5" alwaysOnTop={true}/>

  <DiamondAnnotation pos="3.6 0.5 0.5" color="#ff0000">
        Все восемь каналов кабеля заняты, поэтому накопителю не хватает канала.
    </DiamondAnnotation>

  <IsometricCamera yaw="15" pitch="30" />
</GameScene>

Простой способ увидеть, как каналы используются и маршрутизируются через вашу сеть, - это использовать их. [Умные кабели](../items-blocks-machines/cables.md), которые будут отображать на них пути и использование каналов.

Каналы будут потреблять 1⁄128 аэ/т на узел, который они пересекают, это означает, что
Добавление <ItemLink id="controller" /> для одного
Сеть с 8 устройствами и более 96 узлами, которые могут использовать вашу энергию.
снижение энергопотребления, поскольку изменяется распределение каналов.

Заметим, **Шанель не имеет ничего общего с цветом кожи**Весь цвет кабеля делает кабели несоединенными.

<a name="channel-routing" />

## Маршрут канала

При использовании a <ItemLink id="controller" />,
Каналы проходят через 3 ступени. Сначала они проходят кратчайший путь через соседние машины к ближайшему. [нормальный кабель](../items-blocks-machines/cables.md)
Затем они проходят кратчайший путь через этот обычный кабель к ближайшему. [плотный кабель](../items-blocks-machines/cables.md)
Затем они прокладывают кратчайший путь через плотный кабель к кабелю. <ItemLink id="controller" />.
Если кратчайший путь уже исчерпан, то некоторые [устройства](devices.md) не могут получить необходимые каналы, использовать
Цветные кабели, кабельные якоря и туннели в ваших интересах, чтобы убедиться, что ваши каналы идут по пути, который вы хотите.

Например, в этом случае некоторые диски не получают каналы, потому что, хотя в кабеле достаточно емкости, некоторые диски не имеют каналов.
Каналы пытаются пройти кратчайший путь, перегружая одни кабели, оставляя другие пустыми.

<GameScene zoom="4" interactive={true}>
  <ImportStructure src="../assets/assemblies/channel_path_length_issue.snbt" />

  <LineAnnotation color="#33ff33" from="3 .5 1.4" to="0.4 0.5 1.4" alwaysOnTop={true} thickness="0.05"/>
  <LineAnnotation color="#33ff33" from="0.4 .5 1.4" to="0.4 0.5 3.6" alwaysOnTop={true} thickness="0.05"/>
  <LineAnnotation color="#33ff33" from="0.4 0.5 3.6" to="1.4 0.5 3.6" alwaysOnTop={true} thickness="0.05"/>
  <LineAnnotation color="#33ff33" from="1.4 0.5 3.6" to="1.4 0.5 5" alwaysOnTop={true} thickness="0.05"/>

  <LineAnnotation color="#33ff33" from="3 0.5 3.6" to="1.6 0.5 3.6" alwaysOnTop={true} thickness="0.05"/>
  <LineAnnotation color="#33ff33" from="1.6 0.5 3.6" to="1.6 0.5 5" alwaysOnTop={true} thickness="0.05"/>

  <LineAnnotation color="#ff3333" from="3 .5 1.6" to="0.6 .5 1.6" alwaysOnTop={true} thickness="0.05"/>
  <LineAnnotation color="#ff3333" from="0.6 .5 1.6" to="0.6 .5 3.4" alwaysOnTop={true} thickness="0.05"/>
  <LineAnnotation color="#ff3333" from="0.6 .5 3.4" to="1.4 .5 3.4" alwaysOnTop={true} thickness="0.05"/>

  <LineAnnotation color="#ff3333" from="3 .5 3.4" to="1.6 .5 3.4" alwaysOnTop={true} thickness="0.05"/>

  <BoxAnnotation color="#dddddd" min="1.2 0.2 3.2" max="1.8 0.8 3.8" alwaysOnTop={true} thickness="0.05">
        Более 8 каналов пытаются пройти через него, поэтому некоторые из них отрезаны.
  </BoxAnnotation>

  <IsometricCamera yaw="90" pitch="90" />

</GameScene>

Это можно исправить, более тщательно ограничивая пути, по которым могут идти каналы. Сети должны быть древовидными (или кустарниковыми).
Петли и двусмысленные траектории каналов должны быть сведены к минимуму.

<GameScene zoom="4" interactive={true}>
  <ImportStructure src="../assets/assemblies/channel_path_length_issue_fix.snbt" />

  <LineAnnotation color="#33ff33" from="3 .5 1.4" to="0.4 0.5 1.4" alwaysOnTop={true} thickness="0.05"/>
  <LineAnnotation color="#33ff33" from="0.4 .5 1.4" to="0.4 0.5 5.6" alwaysOnTop={true} thickness="0.05"/>
  <LineAnnotation color="#33ff33" from="0.4 0.5 5.6" to="1 0.5 5.6" alwaysOnTop={true} thickness="0.05"/>

  <LineAnnotation color="#33ff33" from="3 0.5 3.6" to="1.6 0.5 3.6" alwaysOnTop={true} thickness="0.05"/>
  <LineAnnotation color="#33ff33" from="1.6 0.5 3.6" to="1.6 0.5 5" alwaysOnTop={true} thickness="0.05"/>

  <IsometricCamera yaw="90" pitch="90" />

</GameScene>

## Ad-Hoc сети

Сеть без a <ItemLink id="controller" />
Считается Ad-Hoc, и может поддерживать до 8 каналов с помощью устройств.
После того, как вы превысите 8 устройств, канал сети, использующий устройства, отключится.
Вы можете либо удалить устройства, либо добавить <ItemLink id="controller" />.

В отличие от контролируемых сетей, [Умные кабели](../items-blocks-machines/cables.md) в специальных сетях будет отображаться номер
Каналы, используемые по всей сети, вместо количества каналов, проходящих через этот конкретный кабель.

При использовании специальных сетей каждое устройство будет
использовать сеть 1 канала, это сильно отличается от того, как <ItemLink id="controller" /> Распределение каналов на основе
Самый короткий маршрут.

## Дизайн

Как уже упоминалось ранее, в [маршрутизация канала](channels.md#channel-routing)Лучше всего проектировать свою сеть в древовидной структуре, с плотными кабелями, разветвляющимися от контроллера, обычными кабелями.
отклоняясь от плотного и [устройства](../ae2-mechanics/devices.md) в кластерах по 8 или менее на обычных кабелях.

Вот пример того, чего не следует делать:

Следуя траекториям канала,

1. Немедленно выйдя из контроллера вправо, мы узким местом на 8 каналов, потому что привод действует как обычный кабель.
Однако, поскольку мы не используем интеллектуальный кабель, мы не можем видеть, сколько каналов используется. 8 каналов осталось.
2. Водитель берет канал.
Осталось 7 каналов.
3. До терминалов доходят 2 канала.
Осталось 5 каналов.
4. Продолжая вправо, интерфейс берет другой канал.
Осталось 4 канала.
5. 1 канал переходит к провайдеру шаблонов.
Осталось 3 канала.
6. Продолжая направо, 1 канал идет вверх к импортному автобусу.
Осталось 2 канала.
7. Кластер провайдеров шаблонов, питающих ассемблеры, получает только 2 канала, поэтому 2 провайдера не получают каналы.

В конечном счете, ошибка заключается в том, что каналы узкие места и не думать о том, как каналы будут распределены.

<GameScene zoom="4" interactive={true}>
  <ImportStructure src="../assets/assemblies/bad_network_structure.snbt" />

<LineAnnotation color="#33ff33" from="6.5 .5 1.5" to="6 .5 1.5" alwaysOnTop={true} thickness="0.4">
  32 канала
</LineAnnotation>

<LineAnnotation color="#33ff33" from="6 .5 1.5" to="5.5 .5 1.5" alwaysOnTop={true} thickness="0.2">
  8 каналов
</LineAnnotation>

<LineAnnotation color="#33ff33" from="5.5 .5 1.5" to="5.5 1.5 1.5" alwaysOnTop={true} thickness="0.1">
  2 канала
</LineAnnotation>

<LineAnnotation color="#33ff33" from="5.5 .5 1.5" to="5.5 .3 1.5" alwaysOnTop={true} thickness="0.071">
  1 канал
</LineAnnotation>

<LineAnnotation color="#33ff33" from="5.5 1.5 1.5" to="5.5 2.5 1.5" alwaysOnTop={true} thickness="0.071">
  1 канал
</LineAnnotation>

<LineAnnotation color="#33ff33" from="5.5 2.5 1.5" to="5.5 2.5 1.1" alwaysOnTop={true} thickness="0.071">
  1 канал
</LineAnnotation>

<LineAnnotation color="#33ff33" from="5.5 .5 1.5" to="4.5 .5 1.5" alwaysOnTop={true} thickness="0.158">
  5 каналов
</LineAnnotation>

<LineAnnotation color="#33ff33" from="4.5 .5 1.5" to="4.5 .3 1.5" alwaysOnTop={true} thickness="0.071">
  1 канал
</LineAnnotation>

<LineAnnotation color="#33ff33" from="4.5 .5 1.5" to="4.5 1.5 1.5" alwaysOnTop={true} thickness="0.071">
  1 канал
</LineAnnotation>

<LineAnnotation color="#33ff33" from="4.5 .5 1.5" to="3.5 .5 1.5" alwaysOnTop={true} thickness="0.122">
  3 канала
</LineAnnotation>

<LineAnnotation color="#33ff33" from="3.5 .5 1.5" to="3.5 2.5 1.5" alwaysOnTop={true} thickness="0.071">
  1 канал
</LineAnnotation>

<LineAnnotation color="#33ff33" from="3.5 2.5 1.5" to="3.7 2.5 1.5" alwaysOnTop={true} thickness="0.071">
  1 канал
</LineAnnotation>

<LineAnnotation color="#33ff33" from="3.5 .5 1.5" to="1.5 .5 1.5" alwaysOnTop={true} thickness="0.1">
  2 канала
</LineAnnotation>

<LineAnnotation color="#33ff33" from="1.5 0.5 1.5" to="1.5 0.3 1.5" alwaysOnTop={true} thickness="0.071">
  1 канал
</LineAnnotation>

<LineAnnotation color="#33ff33" from="1.5 0.5 1.5" to="0.5 0.5 1.5" alwaysOnTop={true} thickness="0.071">
  1 канал
</LineAnnotation>

<LineAnnotation color="#33ff33" from="0.5 0.5 1.5" to="0.5 0.5 0.5" alwaysOnTop={true} thickness="0.071">
  1 канал
</LineAnnotation>

<LineAnnotation color="#ff3333" from="0.5 1.5 1.5" to="0.5 1.3 1.5" alwaysOnTop={true} thickness="0.071">
  Нет каналов
</LineAnnotation>

<LineAnnotation color="#ff3333" from="1.5 1.5 0.5" to="1.5 1.3 0.5" alwaysOnTop={true} thickness="0.071">
  Нет каналов
</LineAnnotation>

  <IsometricCamera yaw="195" pitch="30" />
</GameScene>

---

Вот пример хорошей структуры:

<GameScene zoom="2.5" interactive={true}>
  <ImportStructure src="../assets/assemblies/treelike_network_structure.snbt" />

    <BoxAnnotation color="#dddddd" min="6.9 0 4.9" max="9.1 4 7.1" thickness="0.05">
        Обратите внимание, что поставщики шаблонов находятся в отдельных группах по 8.
    </BoxAnnotation>

    <BoxAnnotation color="#dddddd" min="5 4 4" max="8 5 5" thickness="0.05">
        Два обычных кабеля, полных каналов, соединенных вместе, означают, что вам нужен плотный кабель.
    </BoxAnnotation>

    <BoxAnnotation color="#dddddd" min="5 0 13" max="8 1 14" thickness="0.05">
        Различные цвета кабеля используются для предотвращения соединения соседних кабелей.
    </BoxAnnotation>


  <IsometricCamera yaw="315" pitch="30" />
</GameScene>

## Режимы канала

AE2 10.0.0 для Minecraft 1.18 представляет новые возможности для изменения поведения каналов AE2 в вашем мире.
В общем разделе есть новая опция конфигурации (`channels`) который контролирует эту опцию и новую внутриигровую
Команда для операторов, чтобы изменить режим и конфигурацию изнутри игры. `/ae2 channelmode <mode>`
изменить его и `/ae2 channelmode` чтобы показать текущий режим. Когда режим будет изменен в игре, все существующие сетки будут
Перезагрузите и используйте новый режим немедленно.

Это воскресает и улучшает опцию, которая была доступна в Minecraft 1.12, и вводит лучшие варианты.
Игроки, которые просто хотят немного более спокойного игрового процесса, но не хотят, чтобы механика была полностью удалена.

В следующей таблице перечислены доступные режимы как в файле конфигурации, так и в команде.

| настройка    | Описание                                                                                                                                                                                                                               |
| ---------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `default`  | Стандартный режим с пропускной способностью каналов кабельных и специальных сетей, как описано на этом веб-сайте.                                                                                                                           |
| `x2`       | Вся пропускная способность каналов удвоена (16 на обычном кабеле, 64 на плотном кабеле, специальные сети поддерживают 16 каналов).                                                                                                                           |
| `x3`       | Все пропускные способности каналов утроены (24 на обычном кабеле, 92 на плотном кабеле, специальные сети поддерживают 24 канала).                                                                                                                           |
| `x4`       | Все возможности канала увеличены в четыре раза (32 на обычном кабеле, 128 на плотном кабеле, специальные сети поддерживают 32 канала).                                                                                                                       |
| `infinite` | Все ограничения канала сняты. Контроллеры по-прежнему снижают энергопотребление сетей *значительно*Умные кабели будут переключаться только между полностью выключенными (не перевозимыми каналами) и полностью включенными (1 или более каналов). |
