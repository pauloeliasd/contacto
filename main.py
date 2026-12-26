"""Contacto. Uso: python main.py [--semilla N] [--debug] [--nombre X] [--crear | --unirse IP]"""

import argparse

import pygame

from juego.app import App
from juego.balance import LIENZO


def main() -> None:
    opciones = argparse.ArgumentParser(description="Contacto")
    opciones.add_argument("--semilla", type=int, help="repite siempre la misma partida")
    opciones.add_argument("--debug", action="store_true", help="muestra colisiones y activa las teclas F1 a F4")
    opciones.add_argument("--nombre", default="", help="tu nombre en el cooperativo")
    red = opciones.add_mutually_exclusive_group()
    red.add_argument("--crear", action="store_true", help="abre directamente una sala cooperativa")
    red.add_argument("--unirse", metavar="IP", help="entra a la sala de esa dirección")
    args = opciones.parse_args()

    pygame.display.init()
    pygame.display.set_caption("Contacto")
    # SCALED amplía el lienzo a la ventana y convierte sola la posición del mouse.
    pantalla = pygame.display.set_mode(LIENZO, pygame.SCALED | pygame.RESIZABLE, vsync=1)
    app, reloj = App(args.semilla, args.debug), pygame.time.Clock()
    app.textos["nombre"] = args.nombre[:10]
    if args.crear or args.unirse:
        app.pantalla = "cooperativo"
        if args.crear:
            app.crear()
        else:
            app.textos["direccion"] = args.unirse
            app.unirse()
    while True:
        for e in pygame.event.get():
            if e.type == pygame.QUIT:
                app.cerrar()
                pygame.quit()
                return
            # En un trackpad, un clic con otro dedo apoyado llega como clic derecho: al apuntar también dispara.
            if e.type == pygame.MOUSEBUTTONDOWN and (e.button == 1 or e.button == 3 and app.apuntando):
                app.bajar(e.pos)
            elif e.type == pygame.MOUSEMOTION:
                app.mover(e.pos)
            elif e.type == pygame.MOUSEBUTTONUP and (e.button == 1 or e.button == 3 and app.presionado):
                app.subir(e.pos)
            elif e.type == pygame.MOUSEWHEEL:
                app.rueda(e.precise_y or e.y)
            elif e.type == pygame.TEXTINPUT:
                app.escribir(e.text)
            elif e.type == pygame.KEYDOWN and e.key == pygame.K_f and not app.escribiendo:
                pygame.display.toggle_fullscreen()
            elif e.type == pygame.KEYDOWN:
                app.tecla(e.key)
            elif e.type == pygame.KEYUP:
                app.soltar_tecla(e.key)
            elif e.type == pygame.WINDOWFOCUSLOST:
                app.perder_foco()
        app.actualizar(reloj.tick(60) / 1000)
        app.dibujar(pantalla)
        # Al apuntar, la mira reemplaza al cursor.
        if pygame.mouse.get_visible() == app.apuntando:
            pygame.mouse.set_visible(not app.apuntando)
        pygame.display.flip()


if __name__ == "__main__":
    main()
