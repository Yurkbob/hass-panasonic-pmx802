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

# Внутренние байты входов для команды SetControl (из p033t.a / p034u.a)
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

# Коды кнопок транспорта для SetControl (0x02, source_byte, 0x00, action_byte)
CONTROL_ACTIONS = {
    "play": 0x01,
    "pause": 0x02,
    "stop": 0x03,
    "next": 0x04,
    "previous": 0x05,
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

FM_PRESETS = {
    "1: 89.5 Kalina FM": "AgUAAQ==",
    "2: 90.8 Relax FM": "AgUAAg==",
    "3: 98.0 Chocolate": "AgUAAw==",
    "4: 88.7 Humor FM": "AgUABA==",
    "5: 89.5 FM": "AgUABQ==",
    "6: 89.9 FM": "AgUABg==",
    "7: 90.3 Avtoradio": "AgUABw==",
    "8: 90.8 Relax FM": "AgUACA==",
    "9: 91.2 Sputnik": "AgUACQ==",
}
