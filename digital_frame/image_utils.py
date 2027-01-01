import math

import pygame
from PIL import Image, ImageOps

IMAGE_EXTENSIONS = (".jpg", ".jpeg", ".png")
# Shows through transparent areas; mid grey keeps both black and white content visible
TRANSPARENCY_BACKGROUND = (128, 128, 128)
EXIF_ORIENTATION = 0x0112


def load_image_with_orientation(source, screen_size):
    """Loads an image (from a file path or file-like object), corrects EXIF orientation.

    Images larger than the screen are reduced while loading to save memory.
    """
    with Image.open(source) as img:
        bx, by = screen_size
        # Orientations 5 to 8 rotate by 90 degrees, which happens after scaling
        if img.getexif().get(EXIF_ORIENTATION) in (5, 6, 7, 8):
            bx, by = by, bx
        scale = min(bx / img.width, by / img.height, 1)
        # Lets the JPEG decoder skip pixels, never going below the requested size
        img.draft("RGB", (math.ceil(img.width * scale), math.ceil(img.height * scale)))
        img = _to_resizable(img)
        img.thumbnail((bx, by))
        img = ImageOps.exif_transpose(img)
        img = _to_rgb(img)
        return pygame.image.fromstring(img.tobytes(), img.size, img.mode)


def _to_resizable(img):
    """Converts modes which cannot be resized smoothly or would be clipped."""
    if img.mode.startswith("I"):
        # 16 bit greyscale: scale to 8 bits, a plain conversion would clip
        return img.convert("I").point(lambda value: value * (1 / 256)).convert("L")
    if img.mode in ("RGB", "L", "RGBA", "LA", "CMYK"):
        # Greyscale and RGB may name one colour as transparent
        return img.convert("RGBA") if "transparency" in img.info else img
    return img.convert("RGBA" if img.has_transparency_data else "RGB")


def _to_rgb(img):
    if img.mode in ("RGBA", "LA"):
        img = img.convert("RGBA")
        background = Image.new("RGBA", img.size, TRANSPARENCY_BACKGROUND)
        return Image.alpha_composite(background, img).convert("RGB")
    return img.convert("RGB")


def aspect_scale(img, bx, by):
    ix, iy = img.get_size()
    if ix > iy:
        scale_factor = bx / float(ix)
        sy = scale_factor * iy
        if sy > by:
            scale_factor = by / float(iy)
            sx = scale_factor * ix
            sy = by
        else:
            sx = bx
    else:
        scale_factor = by / float(iy)
        sx = scale_factor * ix
        if sx > bx:
            scale_factor = bx / float(ix)
            sx = bx
            sy = scale_factor * iy
        else:
            sy = by
    # Extremely wide or tall images must not vanish
    return pygame.transform.scale(img, (max(1, int(sx)), max(1, int(sy))))


def is_image_file(filename):
    return (
        not filename.startswith(".")
        and "." in filename
        and filename.lower().endswith(IMAGE_EXTENSIONS)
    )
