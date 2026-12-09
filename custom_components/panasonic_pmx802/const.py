"""Константы интеграции Panasonic SC-PMX802."""

DOMAIN = "panasonic_pmx802"
PLATFORMS = ["media_player", "select", "number", "switch"]

CONF_DLNA_ENTITY = "dlna_entity"
MAX_FM_PRESETS = 30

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

CD_CONTROLS = {
    "play": "AgABAA==",
    "stop": "AgABAQ==",
    "pause": "AgABAg==",
    "previous": "AgABAw==",
    "next": "AgABBA==",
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
