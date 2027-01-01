import time
from typing import IO, Any
from urllib import request
from urllib.error import HTTPError

import pygame

from digital_frame.image_utils import aspect_scale, load_image_with_orientation

ONLINE_CHECK_TIMEOUT = 10
QUIT_POLL_INTERVAL = 0.1
MESSAGE_MARGIN = 20
MESSAGE_MAX_LENGTH = 500


class QuitRequested(BaseException):
    """The window was closed or the process got SIGTERM.

    Not an Exception, so that the handlers which keep the slideshow running let it pass.
    """


def check_quit() -> None:
    """Processes pending events and raises QuitRequested if one asks to quit."""
    if any(event.type == pygame.QUIT for event in pygame.event.get()):
        raise QuitRequested


def wait(seconds: float) -> None:
    """Sleeps while still reacting to quit events."""
    end = time.monotonic() + seconds
    while True:
        check_quit()
        remaining = end - time.monotonic()
        if remaining <= 0:
            return
        time.sleep(min(QUIT_POLL_INTERVAL, remaining))


def internet_on(domain: str) -> bool:
    try:
        with request.urlopen(domain, timeout=ONLINE_CHECK_TIMEOUT):
            return True
    # Any HTTP reply, even an error status, shows that the host is reachable
    except HTTPError:
        return True
    # URLError is an OSError, but a read timeout is raised as a bare TimeoutError
    except OSError as err:
        print(err)
        return False


def wrap_text(font: pygame.font.Font, text: str, width: int) -> list[str]:
    """Splits text into lines which fit the width, breaking long words if needed."""
    lines = [""]
    for word in text.split():
        candidate = f"{lines[-1]} {word}".lstrip()
        if font.size(candidate)[0] <= width:
            lines[-1] = candidate
            continue
        if lines[-1]:
            lines.append("")
        for char in word:
            if lines[-1] and font.size(lines[-1] + char)[0] > width:
                lines.append("")
            lines[-1] += char
    return lines


def show_message(
    screen: pygame.Surface, font: pygame.font.Font, options: dict[str, Any], message: str
) -> None:
    check_quit()
    screen.fill("black")
    lines = wrap_text(font, message[:MESSAGE_MAX_LENGTH], options["width"] - 2 * MESSAGE_MARGIN)
    line_height = font.get_linesize()
    lines = lines[: max(1, options["height"] // line_height)]
    top = (options["height"] - line_height * len(lines)) / 2
    for number, line in enumerate(lines):
        surface = font.render(line, True, (255, 255, 255))
        center = (options["width"] / 2, top + line_height * (number + 0.5))
        screen.blit(surface, surface.get_rect(center=center))
    pygame.display.flip()


def handle_error(
    screen: pygame.Surface, font: pygame.font.Font, options: dict[str, Any], e: Exception
) -> None:
    print(e)
    show_message(screen, font, options, "Error: " + repr(e))


def display_image(
    screen: pygame.Surface, options: dict[str, Any], image_source: str | IO[bytes], label: str
) -> None:
    check_quit()
    screen.fill("black")
    img = load_image_with_orientation(image_source, (options["width"], options["height"]))
    img = aspect_scale(img, options["width"], options["height"])
    imgrect = img.get_rect()
    imgrect.center = (options["width"] / 2, options["height"] / 2)
    screen.blit(img, imgrect)
    pygame.display.flip()
    print(f"Showing: {label}")
    wait(options["image_duration"])
