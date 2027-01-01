
Panasonic SC-PMX802 для Home Assistant

Кастомная интеграция для полного локального управления музыкальным центром Panasonic SC-PMX802 (и совместимыми моделями серии PMX на базе StreamSDK / AllJoyn) без облачных сервисов.
Интеграция объединяет локальный HTTP-мост AllJoyn со стандартными сущностями DLNA DMR и Google Cast в единый медиаплеер и панель управления звуком.

Основные возможности

• Единый медиаплеер: управление питанием, всеми 9 входами, кнопками транспорта на физических носителях (CD, USB, Bluetooth, DAB+), громкостью, а также отображение названий треков, радиостанций и обложек из DLNA, Google Cast и интернет-радио Airable.

• Умная настройка и автопоиск сущностей: проверка доступности центра по IP-адресу при добавлении и автоматическое определение связанных плееров dlna_dmr и cast.

• Ограничение громкости по расписанию: защита от случайного превышения громкости в заданные часы (например, 23:00–09:00, не выше уровня 12/50 или 24% в HA) — срабатывает как при движении ползунка в интерфейсе, так и при регулировке с пульта или смартфона.

• 30 FM-пресетов и авто-RDS: настройка всех 30 ячеек памяти тюнера через интерфейс с импортом частот из памяти центра в один клик и автоматическим добавлением названий станций из RDS при первом прослушивании.

• Избранное, сенсор источника и DSP: быстрый запуск ячеек Fav 1–9 с автозагрузкой названий станций, сенсор активного источника, режимы эквалайзера, ползунки тембра Bass/Treble (-4..+4) и переключатели D.Bass, Surround, High-Res Re-Master и Dimmer.


Установка и настройка

Подготовка устройства и сети
1. Закрепите статический IP-адрес (DHCP Reservation) для музыкального центра в настройках роутера.
2. Включите режим Network Standby на самом центре (SETUP → Network Standby → ON), чтобы он оставался доступен по сети в выключенном состоянии.
   
Шаг 1. Установка через HACS
1. Откройте HACS → Интеграции → три точки в правом верхнем углу → Пользовательские репозитории.
2. Добавьте URL вашего репозитория с категорией Интеграция, установите компонент и перезапустите Home Assistant.
   
Шаг 2. Добавление и настройка
1. Убедитесь, что в Home Assistant уже добавлена встроенная интеграция DLNA Digital Media Renderer (и при желании Google Cast) для вашего центра.
2. Перейдите в Настройки → Устройства и службы → Добавить интеграцию → Panasonic SC-PMX802.
3. Введите IP-адрес центра — мастер проверит подключение и на следующем шаге автоматически подставит найденные сущности DLNA и Google Cast.
4. Нажмите Настроить в карточке интеграции, чтобы импортировать частоты FM-станций (1–30) из памяти устройства, включить автозаполнение имён из RDS или настроить ночное ограничение громкости.


### Пример карточки Lovelace
type: vertical-stack
cards:
  - type: media-control
    entity: media_player.gostinaia_panasonic_sc_pmx802
  - type: horizontal-stack
    cards:
      - type: button
        icon: mdi:skip-previous
        name: Пред.
        tap_action:
          action: perform-action
          perform_action: media_player.media_previous_track
          target:
            entity_id: media_player.gostinaia_panasonic_sc_pmx802
      - type: button
        icon: mdi:play-pause
        name: Play/Pause
        tap_action:
          action: perform-action
          perform_action: media_player.media_play_pause
          target:
            entity_id: media_player.gostinaia_panasonic_sc_pmx802
      - type: button
        icon: mdi:stop
        name: Стоп
        tap_action:
          action: perform-action
          perform_action: media_player.media_stop
          target:
            entity_id: media_player.gostinaia_panasonic_sc_pmx802
      - type: button
        icon: mdi:skip-next
        name: След.
        tap_action:
          action: perform-action
          perform_action: media_player.media_next_track
          target:
            entity_id: media_player.gostinaia_panasonic_sc_pmx802
  - type: entities
    show_header_toggle: false
    entities:
      - entity: sensor.gostinaia_panasonic_sc_pmx802_istochnik
        name: Источник
      - entity: select.gostinaia_panasonic_sc_pmx802_izbrannoe_fav
        name: Избранное (Fav)
      - entity: select.gostinaia_panasonic_sc_pmx802_fm_stantsiia
        name: FM Станция
      - entity: select.gostinaia_panasonic_sc_pmx802_ekvalaizer
        name: Эквалайзер
      - entity: number.gostinaia_panasonic_sc_pmx802_nizkie_bass
        name: Низкие (Bass)
      - entity: number.gostinaia_panasonic_sc_pmx802_vysokie_treble
        name: Высокие (Treble)
      - entity: switch.gostinaia_panasonic_sc_pmx802_d_bass
        name: D.Bass
      - entity: switch.gostinaia_panasonic_sc_pmx802_surround
        name: Surround
      - entity: switch.gostinaia_panasonic_sc_pmx802_high_res_re_master
        name: High-Res Re-Master
      - entity: switch.gostinaia_panasonic_sc_pmx802_dimmer_ekran
        name: Dimmer (Экран)
