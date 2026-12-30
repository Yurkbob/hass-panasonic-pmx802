Panasonic SC-PMX802 для Home Assistant

Кастомная интеграция для локального управления музыкальным центром Panasonic SC-PMX802 (и совместимыми моделями серии PMX на базе StreamSDK / AllJoyn) в Home Assistant без использования облачных сервисов.
Интеграция объединяет проприетарный локальный API Panasonic (panaext:set/alljoyn) со стандартным рендерером DLNA Digital Media Renderer в единую сущность медиаплеера и набор органов управления звуком.

Возможности

• Управление питанием и входами (media_player): включение/выключение (Standby), переключение всех 9 источников (CD, USB, Bluetooth, FM, DAB+, PC, Optical, Network, AUX).
• Управление воспроизведением:
	• Прямое управление транспортом (Play/Pause, Stop, Next, Previous) на физических входах (CD, USB, Bluetooth, DAB+) через проприетарную команду SetControl.
	• Переключение сохранённых радиостанций кнопками Next / Previous в режиме FM.
	• Регулировка громкости, Mute и стриминг аудио через связанную сущность dlna_dmr.
• Настройка 30 FM-станций через интерфейс (Options Flow):
	• Задание названий для всех 30 ячеек памяти FM-тюнера прямо в UI без правки файлов.
	• Автоимпорт частот из памяти PMX-802: считывание сохранённых частот (1..30) с устройства в один клик (GetFolderMusicInfo).
	• Автозаполнение названий из RDS: автоматическое дописывание RDS-имени радиостанции в список при первом прослушивании.
	• Автоматическое определение активной FM-станции в списке при переключении с физического пульта.
• Избранное (select — Избранное Fav 1–9): запуск ячеек общего избранного (SetFavPlay) с автоматической загрузкой названий интернет-радиостанций и FM-пресетов из памяти устройства (GetFavListInfo + favoritesList).
• Настройки звука и эквалайзера:
	• Выбор пресета эквалайзера (FLAT, HEAVY, SOFT, CLEAR, VOCAL, MANUAL).
	• Двусторонняя регулировка тембра Bass и Treble (-4..+4).
	• Переключатели D.Bass, Surround, High-Res Re-Master и Dimmer (яркость дисплея).
	* **Ночное ограничение максимальной громкости:** настраиваемая защита по расписанию (например, с 23:00 до 09:00 не выше уровня `12` по шкале PMX-802 / `24%` в HA), срабатывающая как при движении ползунка в интерфейсе, так и при регулировке громкости с физического пульта или смартфона.


Подробная инструкция по чистой установке и переносу


Этап 1. Подготовка музыкального центра и роутера

1. Закрепите статический IP-адрес на роутере (DHCP Reservation):
	• В настройках роутера привяжите MAC-адрес Panasonic SC-PMX802 к постоянному локальному IP-адресу (например, 192.168.1.69), так как интеграция обращается к центру напрямую по IP.
2. Включите быстрый сетевой старт (Network Standby) на самом центре:
	• Без этого параметра при переходе в Standby центр обесточит Wi-Fi/Ethernet-модуль, и Home Assistant не сможет его включить или опросить.
	• На пульте или панели PMX-802: нажмите SETUP → выберите Network Standby → установите ON.


Этап 2. Установка компонента в Home Assistant

1. Откройте HACS → Интеграции → три точки в правом верхнем углу → Пользовательские репозитории.
2. Вставьте URL репозитория 'https://github.com/Yurkbob/hass-panasonic-pmx802' и выберите категорию Интеграция.
3. Установите Panasonic SC-PMX802 и выполните полный перезапуск Home Assistant (Настройки → Система → Перезагрузить), чтобы загрузились файлы компонента и переводы интерфейса.

Этап 3. Первичная настройка интеграции (строго по порядку)

1. Сначала добавьте стандартную интеграцию DLNA Digital Media Renderer:
	• Перейдите в Настройки → Устройства и службы.
	• Home Assistant автоматически обнаружит Panasonic SC-PMX802 как DLNA-устройство — нажмите Настроить (если автообнаружение не сработало, нажмите Добавить интеграцию → DLNA Digital Media Renderer).
	• Примечание: этот шаг обязателен, так как через DLNA-сущность работают регулировка громкости, Mute и метаданные сетевого плеера.
2. Затем добавьте интеграцию Panasonic SC-PMX802:
	• Перейдите в Настройки → Устройства и службы → Добавить интеграцию → Panasonic SC-PMX802.
	• Укажите постоянный IP-адрес устройства и выберите созданную на предыдущем шаге сущность DLNA Media Player.

Этап 4. Импорт FM-станций (1–30) и включение авто-RDS

1. Откройте Настройки → Устройства и службы → Panasonic SC-PMX802 и нажмите кнопку Настроить (шестерёнка).
2. Включите переключатель «Заполнить частоты из памяти PMX-802 (шаг 1)» и нажмите Отправить — форма обновится и подставит все сохранённые в тюнере центра частоты (1: 89.50 MHz .. 30).
3. Убедитесь, что включена опция «Автоматически добавлять названия из RDS при первом прослушивании» (при желании можно сразу дописать названия станций вручную) и нажмите Отправить второй раз для сохранения.

Особенности при переносе на новый сервер Home Assistant

• При переносе через стандартный бэкап Home Assistant все настройки (включая список 30 FM-станций) переносятся автоматически, если IP-адрес центра и имя связанной DLNA-сущности остались прежними.
• При чистой настройке на новом сервере пройдите Этапы 2–4: все 30 FM-пресетов и названия ячеек Избранное Fav 1–9 подтянутся из памяти самого музыкального центра автоматически.
• Если на новом сервере устройству назначена другая комната (не «Гостиная»), обновите префикс entity_id в YAML-коде вашей карточки Lovelace.

Пример карточки Lovelace

yaml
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
  - type: horizontal-stack
    cards:
      - type: button
        icon: mdi:disc
        name: CD
        tap_action:
          action: perform-action
          perform_action: media_player.select_source
          data:
            source: CD
          target:
            entity_id: media_player.gostinaia_panasonic_sc_pmx802
      - type: button
        icon: mdi:radio
        name: FM
        tap_action:
          action: perform-action
          perform_action: media_player.select_source
          data:
            source: FM
          target:
            entity_id: media_player.gostinaia_panasonic_sc_pmx802
      - type: button
        icon: mdi:bluetooth
        name: BT
        tap_action:
          action: perform-action
          perform_action: media_player.select_source
          data:
            source: Bluetooth
          target:
            entity_id: media_player.gostinaia_panasonic_sc_pmx802
      - type: button
        icon: mdi:audio-video
        name: Optical
        tap_action:
          action: perform-action
          perform_action: media_player.select_source
          data:
            source: Optical
          target:
            entity_id: media_player.gostinaia_panasonic_sc_pmx802
      - type: button
        icon: mdi:lan
        name: Net
        tap_action:
          action: perform-action
          perform_action: media_player.select_source
          data:
            source: Network
          target:
            entity_id: media_player.gostinaia_panasonic_sc_pmx802
  - type: entities
    show_header_toggle: false
    entities:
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
Используйте код с осторожностью.

Техническая документация

Подробное описание архитектуры компонента, логики работы файлов и таблица проприетарных кодов управления AllJoyn приведены в файле ARCHITECTURE.md.
