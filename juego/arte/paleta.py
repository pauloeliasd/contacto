"""Colores: baño luminoso en blancos, celestes y azules. Cada rampa va de oscuro a claro."""


def _c(*valores: str) -> list[tuple[int, int, int]]:
    return [tuple(bytes.fromhex(v)) for v in valores]


# Contorno general: azul marino en lugar de negro.
NEGRO = (24, 44, 78)
BLANCO = (255, 255, 255)
VACIO = (168, 205, 228)
SOMBRA = (150, 188, 212)
# Texto sobre fondos claros, de más a menos importante, y acentos.
TINTA = _c("16335c", "3d638c", "6f93b3")
AZUL, ROJO, NARANJA, OLIVA = _c("1668b8", "cf2f45", "c9620c", "5d7a12")

LOZA = _c("7fa3bf", "a9c8dd", "cfe3f0", "e6f2f9", "f6fbfe", "ffffff")
CROMO = _c("4f7391", "7fa2bd", "aecbdd", "d6e8f2", "ffffff")
AZULEJO = _c("5f9fc8", "86bfe0", "a9d6ef", "c9e8f8", "eaf7fd", "ffffff")
CELESTE = _c("4a9fd6", "7cc0ea", "a8d8f5", "d3edfb")
HUESO = _c("7d8fa3", "a3b2c1", "c6d2dc", "dfe8ee", "f1f6f9", "ffffff")
VERDE = _c("2f4a1c", "4c6e22", "6d942b", "8fb737", "b3d350", "d6ec83")
CRISTAL = _c("1f4e86", "2f78b8", "4fa3dc", "8accf0", "d2effc", "ffffff")
DEDO = _c("5b2f28", "8d5143", "bb7a64", "dda189", "f0c3ab", "fbdfcd")

# Iris de cada cara: seis personas, dos perros y dos gatos.
IRIS = (
    _c("1d0f08", "3e2210", "6b3f1c", "94602f", "bd8a4e", "e6c48e"),
    _c("120a07", "28160d", "472a18", "694226", "8d603b", "c49a70"),
    _c("0f2018", "1f4330", "35694a", "56906a", "86b88f", "cde6c8"),
    _c("120a07", "2c180d", "4f2d17", "754a26", "9a6b3e", "cfa478"),
    _c("0d1f38", "1c456f", "3173a6", "549fd0", "8ccaec", "d8f1fd"),
    _c("18242f", "33495a", "566f82", "7f99aa", "adc3d0", "e4eff5"),
    _c("1a0c05", "3d1d0a", "6e3712", "99551f", "c4803a", "efc083"),
    _c("0e2440", "20527f", "3f85b8", "6db5de", "a5d9f2", "e3f6fe"),
    _c("1c2608", "3f5410", "6b8a1c", "97b52f", "c3d95c", "eef5a8"),
    _c("0b2044", "174a86", "2a78bd", "4fa2de", "8bcbf2", "d8f0fd"),
    _c("100804", "241308", "40230f", "61391c", "86572f", "bd9264"),
    _c("12202f", "28465f", "44708f", "6b9bb8", "a0c4d8", "e0f0f8"),
    _c("150a04", "321a0a", "5a3214", "835022", "ad7840", "ddb27c"),
    _c("201204", "4c2f0a", "835614", "b38225", "d8ac4c", "f6dc9a"),
    _c("2a2004", "5e490a", "9a7c14", "cbaa28", "e8ce5a", "fbf0b0"),
    _c("0c2414", "1f4f2c", "367c48", "5ba46a", "90cb98", "d8f2d8"),
)

# Bacterias: cuatro tonos planos (sombra, base, luz, brillo).
ROSA = _c("a02c55", "dd5078", "f790a6", "ffe0e4")
DORADO = _c("a8601a", "e59a2a", "fac85c", "fff3c4")
JADE = _c("23704c", "3fa566", "83d08a", "e0fbd0")
MORADO = _c("56348a", "8a5cc4", "bb95e6", "f1e2fc")
ACERO = _c("1d5f86", "3d94bd", "86cdea", "ecfbff")

ESTADO = {"limpio": AZUL, "sucio": OLIVA, "peligroso": NARANJA, "critico": ROJO}

# Matriz de Bayer 4x4: reparte dos tonos en trama, el recurso clásico del pixel art.
_BAYER = (0, 8, 2, 10, 12, 4, 14, 6, 3, 11, 1, 9, 15, 7, 13, 5)


def trama(rampa: list, nivel: float, x: int, y: int) -> tuple[int, int, int]:
    """Tono de la rampa para un nivel fraccionario (0 = el más oscuro)."""
    i = int(nivel + (_BAYER[(y % 4) * 4 + x % 4] + 0.5) / 16)
    return rampa[max(0, min(len(rampa) - 1, i))]
