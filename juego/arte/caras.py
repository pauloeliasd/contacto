"""Carga las caras ya generadas (ver herramientas/generar_caras.py). Se pueden reemplazar los PNG."""

from functools import lru_cache
from pathlib import Path

import pygame

CARPETA = Path(__file__).parent / "imagenes"


@lru_cache(maxsize=64)
def imagen(nombre: str, volteada: bool = False) -> pygame.Surface:
    s = pygame.image.load(CARPETA / f"{nombre}.png").convert_alpha()
    return pygame.transform.flip(s, True, False) if volteada else s


@lru_cache(maxsize=32)
def sombra_parpado(cara: int, volteada: bool) -> pygame.Surface:
    """Sombra que párpado y pestañas dejan sobre el ojo."""
    mascara = pygame.mask.from_surface(imagen(f"parpado_{cara}", volteada))
    return mascara.to_surface(setcolor=(30, 24, 44, 78), unsetcolor=(0, 0, 0, 0))
