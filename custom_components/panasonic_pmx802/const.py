"""Константы интеграции Panasonic SC-PMX802."""
import base64

DOMAIN = "panasonic_pmx802"
PLATFORMS = ["media_player", "select", "number", "switch", "sensor"]

CONF_DLNA_ENTITY = "dlna_entity"
CONF_CAST_ENTITY = "cast_entity"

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

# Внутренние байты входов и их media_slot для SetControl
SOURCE_CONTROL_CONFIG = {
    "CD": (0x00, 0x01),
    "USB": (0x01, 0x01),
    "Bluetooth": (0x02, 0x00),
    "FM": (0x05, 0x00),
    "DAB+": (0x07, 0x00),
}

# Коды кнопок транспорта для SetControl (0x02, src_byte, media_slot, action_byte)
CONTROL_ACTIONS = {
    "play": 0x00,
    "pause": 0x00,
    "stop": 0x01,
    "next": 0x02,
    "previous": 0x03,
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

MAX_FM_PRESETS = 30

# Нейтральные подписи по умолчанию для первых 9 FM-пресетов
DEFAULT_FM_LABELS = {
    1: "1: FM 1",
    2: "2: FM 2",
    3: "3: FM 3",
    4: "4: FM 4",
    5: "5: FM 5",
    6: "6: FM 6",
    7: "7: FM 7",
    8: "8: FM 8",
    9: "9: FM 9",
}

def build_fm_preset_code(index: int) -> str:
    """Генерирует Base64-код для FM-пресета 1..30 (0x02, 0x05, 0x00, index)."""
    return base64.b64encode(bytes([0x02, 0x05, 0x00, index])).decode("ascii")

FM_PRESETS = {
    label: build_fm_preset_code(idx) for idx, label in DEFAULT_FM_LABELS.items()
}

# Ячейки общего избранного Fav 1–9 (однобайтовые индексы 1..9 для SetFavPlay / GetFavListInfo)
FAVORITE_PRESETS = {
    "1: Favorite 1": "AQ==",
    "2: Favorite 2": "Ag==",
    "3: Favorite 3": "Aw==",
    "4: Favorite 4": "BA==",
    "5: Favorite 5": "BQ==",
    "6: Favorite 6": "Bg==",
    "7: Favorite 7": "Bw==",
    "8: Favorite 8": "CA==",
    "9: Favorite 9": "CQ==",
}
