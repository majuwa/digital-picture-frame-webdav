import sys
import time
from typing import Any
from urllib.parse import urlsplit

import pygame

from digital_frame.config import load_config
from digital_frame.display import (
    QuitRequested,
    display_image,
    handle_error,
    internet_on,
    show_message,
    wait,
)
from digital_frame.sources import ImageSource, WebDavSource, create_source

RETRY_DELAY = 5


def check_online_address(address: object) -> str | None:
    """Returns an error message if the address is not a usable URL, else None."""
    if isinstance(address, str):
        parts = urlsplit(address)
        if parts.scheme in ("http", "https") and parts.netloc:
            return None
    return (
        f"Configuration error: online_check_address {address!r} must be a full URL "
        "starting with http:// or https://, e.g. http://192.168.178.1"
    )


def run_slideshow(
    screen: pygame.Surface, font: pygame.font.Font, options: dict[str, Any], source: ImageSource
) -> None:
    """Shows the images of the source over and over until QuitRequested is raised."""
    while True:
        try:
            found = False
            for image_source, label in source.iter_images():
                found = True
                try:
                    display_image(screen, options, image_source, label)
                except Exception as e:  # noqa: BLE001 - keep the slideshow running
                    handle_error(screen, font, options, e)
                    wait(RETRY_DELAY)
            if not found:
                print("No images found")
                show_message(screen, font, options, "No images found")
                wait(RETRY_DELAY)
        except Exception as e:  # noqa: BLE001 - keep the slideshow running
            handle_error(screen, font, options, e)
            wait(RETRY_DELAY)


def main() -> None:
    config_file_path = sys.argv[1] if len(sys.argv) > 1 else "config.json"
    options = load_config(config_file_path)
    if options is None:
        sys.exit(1)

    if "online_check_address" in options:
        error = check_online_address(options["online_check_address"])
        if error:
            print(error)
            sys.exit(1)

    source = create_source(options)
    # With cached images there is something to show before the network is up
    has_cache = isinstance(source, WebDavSource) and source.has_cached_images()

    if "online_check_address" in options and not has_cache:
        while not internet_on(options["online_check_address"]):
            time.sleep(2)

    pygame.init()
    screen = pygame.display.set_mode((options["width"], options["height"]))
    pygame.mouse.set_visible(False)
    font = pygame.font.Font(None, 36)

    try:
        run_slideshow(screen, font, options, source)
    except QuitRequested:
        print("Quit requested, exiting")
    finally:
        pygame.quit()


if __name__ == "__main__":
    main()
