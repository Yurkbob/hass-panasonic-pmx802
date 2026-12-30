# Panasonic SC-PMX802 для Home Assistant

Кастомная интеграция для локального управления музыкальным центром **Panasonic SC-PMX802** (и совместимыми моделями серии PMX на базе StreamSDK / AllJoyn) в Home Assistant.

Интеграция объединяет проприетарный локальный API Panasonic (`panaext:set/alljoyn`) со стандартным рендерером **DLNA Digital Media Renderer** в единую сущность медиаплеера и набор органов управления звуком.

## Возможности

* **Управление питанием и входами (`media_player`):** включение/выключение (Standby), переключение всех 9 источников (`CD`, `USB`, `Bluetooth`, `FM`, `DAB+`, `PC`, `Optical`, `Network`, `AUX`).
* **Управление воспроизведением:**
  * Прямое управление транспортом (`Play/Pause`, `Stop`, `Next`, `Previous`) на физических входах (`CD`, `USB`, `Bluetooth`, `DAB+`) через проприетарную команду `SetControl`.
  * Переключение сохранённых радиостанций кнопками `Next` / `Previous` в режиме `FM`.
  * Регулировка громкости, Mute и стриминг аудио через связанную сущность `dlna_dmr`.
* **Избранное (`select` — Избранное Fav 1–9):** запуск ячеек общего избранного (`SetFavPlay`) с автоматической загрузкой названий интернет-радиостанций и FM-пресетов из памяти устройства (`GetFavListInfo` + `favoritesList`).
* **FM-станции (`select` — FM Станция):** быстрый выбор пресетов FM (1–9) и отображение частоты / RDS-названия.
* **Настройки звука и эквалайзера:**
  * Выбор пресета эквалайзера (`FLAT`, `HEAVY`, `SOFT`, `CLEAR`, `VOCAL`, `MANUAL`).
  * Двусторонняя регулировка тембра **Bass** и **Treble** (`-4..+4`).
  * Переключатели **D.Bass**, **Surround**, **High-Res Re-Master** и **Dimmer** (яркость дисплея).

## Установка через HACS

1. Откройте **HACS → Интеграции → три точки в правом верхнем углу → Пользовательские репозитории**.
2. Добавьте URL репозитория `https://github.com` и выберите категорию **Интеграция**.
3. Установите **Panasonic SC-PMX802** и перезапустите Home Assistant.

## Настройка

1. Убедитесь, что музыкальный центр подключён к локальной сети и добавлен через стандартную интеграцию **DLNA Digital Media Renderer** (для управления громкостью).
2. Перейдите в **Настройки → Устройства и службы → Добавить интеграцию → Panasonic SC-PMX802**.
3. Укажите статический IP-адрес центра и выберите соответствующую сущность `media_player` от DLNA DMR.

## Пример карточки Lovelace

```yaml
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
```
