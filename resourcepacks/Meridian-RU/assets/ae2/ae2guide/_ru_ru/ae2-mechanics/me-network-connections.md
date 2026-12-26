---
navigation:
  parent: ae2-mechanics/ae2-mechanics-index.md
  title: "Сетевые подключения"
  icon: fluix_glass_cable
---

# Сетевые подключения

## Что означает «сеть»?

«Сеть» — это группа [устройства](../ae2-mechanics/devices.md) Связанные блоками, которые могут проходить [каналы](../ae2-mechanics/channels.md),
как [кабели](../items-blocks-machines/cables.md) или полноразмерных машин и [устройства](../ae2-mechanics/devices.md). 
(<ItemLink id="charger" />, <ItemLink id="interface" />, <ItemLink id="drive" />и т.д.
Технически, один кабель — это сеть.

## Еще один плюс в позиционировании устройства

Для [устройства](../ae2-mechanics/devices.md) которые имеют определенную сетевую функцию (например, <ItemLink id="interface" />
толкать и вытягивать из [сетевое хранилище](../ae2-mechanics/import-export-storage.md), a <ItemLink id="level_emitter" />
чтение содержимого сетевого хранилища, а <ItemLink id="drive" /> Сетевой склад и т.д.
Физическое положение устройства не имеет значения.

Опять же, **Физическое положение устройства не имеет значения**Все, что имеет значение, это то, что устройство подключено к сети
(и, конечно, к какой сети он подключен).

## Сетевые подключения

Простой способ определения того, что подключено к сети, - это использование <ItemLink id="network_tool" />Он покажет все
компонент в сети, так что если вы видите вещи, которые вы не должны или не видите вещи, которые вы должны, у вас есть проблема.

Например, это 2 отдельные сети.

<GameScene zoom="6" background="transparent">
  <ImportStructure src="../assets/assemblies/2_networks_1.snbt" />

  <BoxAnnotation color="#915dcd" min="0 0 0" max="1 2 2">
        Сеть 1
  </BoxAnnotation>

<BoxAnnotation color="#5CA7CD" min="2 0 0" max="3 2 2">
        Сеть 2
  </BoxAnnotation>

  <IsometricCamera yaw="195" pitch="30" />
</GameScene>

Это также 2 отдельные сети, потому что <ItemLink id="quartz_fiber" /> акции [энергия](../ae2-mechanics/energy.md)
без обеспечения сетевого подключения.

<GameScene zoom="6" background="transparent">
  <ImportStructure src="../assets/assemblies/2_networks_2.snbt" />

  <BoxAnnotation color="#915dcd" min="0 0 0" max="1 2 2">
        Сеть 1
  </BoxAnnotation>

  <BoxAnnotation color="#5CA7CD" min="1.3 0 0" max="3 2 2">
        Сеть 2
  </BoxAnnotation>

  <IsometricCamera yaw="195" pitch="30" />
</GameScene>

Однако это всего лишь 1 сеть, а не 2 отдельных. [квантовый мост](../items-blocks-machines/quantum_bridge.md) вести себя как
беспроводной [плотный кабель](../items-blocks-machines/cables.md#dense-cable)Таким образом, оба конца находятся в одной сети.

<GameScene zoom="4" background="transparent">
  <ImportStructure src="../assets/assemblies/actually_1_network.snbt" />

  <BoxAnnotation color="#915dcd" min="0 0 0" max="7 3 3">
        Все 1 сеть
  </BoxAnnotation>

  <IsometricCamera yaw="195" pitch="30" />
</GameScene>

Это всего лишь 1 сеть. [кабель](../items-blocks-machines/cables.md) Цвет не имеет ничего общего с сетевыми соединениями, кроме кабелей разных цветов.
Все цвета соединяются с кабелями Fluix (или «нецветными»).

<GameScene zoom="6" background="transparent">
  <ImportStructure src="../assets/assemblies/actually_1_network_2.snbt" />

  <BoxAnnotation color="#915dcd" min="0 0 0" max="4 2 2">
        Все 1 сеть
  </BoxAnnotation>

  <IsometricCamera yaw="195" pitch="30" />
</GameScene>

## Подключение в контексте подсетей

[Подсети](../ae2-mechanics/subnetworks.md) использование сетевых соединений (и, в частности, **NOT** быть подключенным
ограничить то, что [устройства](../ae2-mechanics/devices.md) иметь доступ к другим устройствам.

Вся подсеть на самом деле является отдельной сетью.

Например, возьмем [Автоматическая руда Fortuner](../example-setups/ore-fortuner.md)Здесь есть 3 отдельные сети,
Все они служат определенной цели в установке.

<GameScene zoom="6" interactive={true}>
  <ImportStructure src="../assets/assemblies/ore_fortuner.snbt" />

  <BoxAnnotation color="#915dcd" min="0 0 2" max="3 1 3">
        Сеть 1, действует как подсеть трубы, ограничивает доступ к импортной шине, поэтому она «хранит» рудоблоки через сеть.
        Формирование плоскостей.
  </BoxAnnotation>

  <BoxAnnotation color="#5CA7CD" min="0 0 0" max="3 1 1">
        Сеть 2, действует как другая подсеть трубы, ограничивает то, к чему имеют доступ самолеты уничтожения, чтобы они хранили
        рудные куски в бочке, а не в вашей основной сети. Также это означает, что они не используют никаких каналов в стволе.
        Основная сеть.
  </BoxAnnotation>

  <BoxAnnotation color="#82CD5C" min="2 0 1" max="4 1 2">
        Сеть 3, основная сеть со всем вашим хранилищем и крафтом на ней. Просто здесь, чтобы поставлять энергию, действительно, и конкретно
        *не* Подключение к 2 подсетям.
  </BoxAnnotation>

  <IsometricCamera yaw="195" pitch="30" />
</GameScene>

## Связи в контексте P2P

Один из вариантов [Туннель P2P](../items-blocks-machines/p2p_tunnels.md) движение [каналы](channels.md) Вместо предметов или жидкостей
или сигнал из красного камня, и это почему-то сбивает людей с толку. Сеть, на которой установлен туннель, не имеет ничего общего с сетью.
Сеть туннель несет. *может* Будьте одной и той же сетью, но они не должны быть, и обычно не являются.

<GameScene zoom="6" background="transparent">
  <ImportStructure src="../assets/assemblies/p2p_channels_network_connection.snbt" />

  <BoxAnnotation color="#915dcd" min="0 0 0" max="1.98 2 1">
        Сеть 1, которая перевозится (обычно ваша основная сеть)
  </BoxAnnotation>

  <BoxAnnotation color="#5CA7CD" min="2.02 0 0" max="3.98 1 1">
        Сеть 2, сеть, работающая в туннелях ME P2P (как правило) *не* Ваша основная сеть
  </BoxAnnotation>

  <BoxAnnotation color="#915dcd" min="4.02 0 0" max="6 1 1">
        Сеть 1, которая перевозится (обычно ваша основная сеть)
  </BoxAnnotation>

  <IsometricCamera yaw="195" pitch="30" />
</GameScene>

## Меньше интуитивных связей

В данном случае это всего лишь 1 сеть, так как <ItemLink id="pattern_provider" />Будучи полноблоковым устройством, действует как
кабель, а также <ItemLink id="inscriber" /> Схожие действия. Таким образом, сетевое соединение проходит через
Поставщик и автор.

<GameScene zoom="6" background="transparent">
  <ImportStructure src="../assets/assemblies/pattern_provider_network_connection_1.snbt" />

  <BoxAnnotation color="#915dcd" min="0 0 0" max="4 2 2">
        Все 1 сеть
  </BoxAnnotation>

  <IsometricCamera yaw="195" pitch="30" />
</GameScene>

Чтобы предотвратить это (полезно для многих систем автопроизводства, включающих в себя: [подсети](../ae2-mechanics/subnetworks.md)),
Вы можете щелкнуть правой кнопкой мыши провайдера с <ItemLink id="certus_quartz_wrench" /> Чтобы сделать его направленным, в этом случае он
Не пропускайте каналы через одну сторону.

<Row gap="40">
<GameScene zoom="6" background="transparent">
  <ImportStructure src="../assets/assemblies/pattern_provider_network_connection_2.snbt" />

  <BoxAnnotation color="#915dcd" min="0 0 0" max="1.98 2 2">
        Сеть 1
  </BoxAnnotation>

  <BoxAnnotation color="#5CA7CD" min="2.02 0 0" max="4 2 2">
        Сеть 2
  </BoxAnnotation>

  <IsometricCamera yaw="195" pitch="30" />
</GameScene>

<GameScene zoom="6" background="transparent">
  <ImportStructure src="../assets/assemblies/pattern_provider_directional_connection.snbt" />

  <BoxAnnotation color="#ee3333" min="1 .3 .3" max="1.3 .7 .7">
        Посмотрите, как кабель не соединяется
  </BoxAnnotation>

  <IsometricCamera yaw="255" pitch="30" />
</GameScene>
</Row>

Другие части, которые не обеспечивают направленные сетевые соединения, являются наиболее распространенными. [подгруппа](../ae2-mechanics/cable-subparts.md)
[устройства](../ae2-mechanics/devices.md) как <ItemLink id="import_bus" />Сес, <ItemLink id="storage_bus" />ses и
<ItemLink id="cable_interface" />s.

<GameScene zoom="6" background="transparent">
  <ImportStructure src="../assets/assemblies/subpart_no_connection.snbt" />
  <IsometricCamera yaw="195" pitch="30" />
</GameScene>
