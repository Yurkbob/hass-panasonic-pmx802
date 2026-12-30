"""Константы интеграции Panasonic SC-PMX802."""

DOMAIN = "panasonic_pmx802"
PLATFORMS = ["media_player", "select", "number", "switch"]

CONF_DLNA_ENTITY = "dlna_entity"

SOURCES = {
    "CD": "AgA=",
    "USB": "AgE=",
    "Bluetooth": "AgI=",
    "FM": "AgU=",
    "DAB+": "Agc=",
    "PC": "Agk=",
    "Optical": "AhI=",
    "Network": "AhQ=",
    "AUX": "Ah4=",
}
REVERSE_SOURCES = {v: k for k, v in SOURCES.items()}

# Внутренние байты входов для команды SetControl
SOURCE_CONTROL_BYTES = {
    "CD": 0x00,
    "USB": 0x01,
    "Bluetooth": 0x02,
    "FM": 0x05,
    "DAB+": 0x07,
    "PC": 0x09,
    "Optical": 0x12,
    "Network": 0x14,
    "AUX": 0x1E,
}

# Подтверждённые коды кнопок транспорта для SetControl (0x02, source_byte, 0x00, action_byte)
CONTROL_ACTIONS = {
    "stop": 0x01,
    "play": 0x02,
    "pause": 0x02,
    "previous": 0x03,
    "next": 0x04,
}

EQ_MODES = ["FLAT", "HEAVY", "SOFT", "CLEAR", "VOCAL", "MANUAL"]
EQ_PRESET_MAP = {
    "FLAT": "AA==",
    "HEAVY": "AQ==",
    "SOFT": "Ag==",
    "CLEAR": "Aw==",
    "VOCAL": "BA==",
}
EQ_INDEX_MAP = {0: "FLAT", 1: "HEAVY", 2: "SOFT", 3: "CLEAR", 4: "VOCAL", 5: "MANUAL"}

# Ячейки общего избранного (Fav 1..9) для SetFavPlay (однобайтовые индексы 1..9)
FM_PRESETS = {
    "Fav 1": "AQ==",
    "Fav 2": "Ag==",
    "Fav 3": "Aw==",
    "Fav 4": "BA==",
    "Fav 5": "BQ==",
    "Fav 6": "Bg==",
    "Fav 7": "Bw==",
    "Fav 8": "CA==",
    "Fav 9": "CQ==",
}
