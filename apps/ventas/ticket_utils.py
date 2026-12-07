"""
Utilidades para el ticket térmico de 80mm.

- imagen_a_marcador: convierte una imagen (logo) a blanco y negro y la devuelve
  como etiqueta [IMG:ancho_bytes,alto,base64] que el servicio de impresión local
  transforma en un gráfico ESC/POS. La conversión se hace acá para que el
  servicio de impresión no necesite librerías de imágenes.
- logo_marcador: arma la etiqueta con el logo de la empresa, o None si no hay
  logo o falla algo (el ticket se imprime igual, sin logo).
"""
import base64
import logging

logger = logging.getLogger(__name__)

# 384 puntos = 48 mm a 203 dpi: queda centrado y liviano en papel de 80 mm.
ANCHO_MAX = 384
ALTO_MAX = 160


def imagen_a_marcador(archivo, ancho_max=ANCHO_MAX, alto_max=ALTO_MAX):
    from PIL import Image

    img = Image.open(archivo)
    img.load()

    # Las transparencias se pasan a fondo blanco (si no, saldrían negras).
    if img.mode in ("RGBA", "LA", "P"):
        img = img.convert("RGBA")
        fondo = Image.new("RGBA", img.size, (255, 255, 255, 255))
        fondo.alpha_composite(img)
        img = fondo
    img = img.convert("L")
    img.thumbnail((ancho_max, alto_max))

    ancho, alto = img.size
    ancho_bytes = (ancho + 7) // 8
    # Lienzo blanco de ancho múltiplo de 8, para no dejar franjas negras al costado.
    lienzo = Image.new("L", (ancho_bytes * 8, alto), 255)
    lienzo.paste(img, (0, 0))

    bn = lienzo.convert("1")  # tramado Floyd-Steinberg: conserva los grises
    # En modo "1" el bit 1 es blanco; en ESC/POS el bit 1 es punto negro.
    datos = bytes(b ^ 0xFF for b in bn.tobytes())
    return f"[IMG:{ancho_bytes},{alto},{base64.b64encode(datos).decode('ascii')}]"


def logo_marcador(config):
    try:
        if not getattr(config, "logo", None):
            return None
        with config.logo.open("rb") as archivo:
            return imagen_a_marcador(archivo)
    except Exception:
        logger.exception("No se pudo preparar el logo para el ticket")
        return None
