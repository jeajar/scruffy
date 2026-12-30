"""Shared image helpers for Radarr/Sonarr/Seerr payloads."""

TMDB_IMAGES = "https://image.tmdb.org/t/p"
POSTER_SIZE = "w342"
BACKDROP_SIZE = "w780"


def _extract_image_url(images: list[dict], cover_type: str, size: str) -> str | None:
    url = next(
        (
            img["remoteUrl"]
            for img in images
            if img.get("coverType") == cover_type and img.get("remoteUrl")
        ),
        None,
    )
    # Originals are several MB; other hosts have no equivalent size switch
    return url and url.replace(f"{TMDB_IMAGES}/original/", f"{TMDB_IMAGES}/{size}/")


def extract_poster_url(images: list[dict]) -> str | None:
    """Get the poster's remote URL from a Radarr/Sonarr `images` list, if present."""
    return _extract_image_url(images, "poster", POSTER_SIZE)


def extract_backdrop_url(images: list[dict]) -> str | None:
    """Get the backdrop's remote URL from a Radarr/Sonarr `images` list, if present."""
    return _extract_image_url(images, "fanart", BACKDROP_SIZE)
