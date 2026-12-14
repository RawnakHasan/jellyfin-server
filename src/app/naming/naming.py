import unicodedata

MAX_COMPONENT_BYTES = 255


def sanitize_component(value: str, suffix: str = "") -> str:
    """Sanitize a filename component for SMB/NFS-friendly Linux paths."""
    text = unicodedata.normalize("NFC", value)
    text = " ".join(text.split())
    text = text.replace(": ", " - ")
    text = text.replace("/", "-").replace("\\", "-")
    text = text.translate(str.maketrans("", "", "?*\"<>|"))
    text = " ".join(text.split()).strip(" ")
    if text.endswith(".") and not text.endswith("..."):
        text = text.rstrip(". ")

    suffix_bytes = len(suffix.encode("utf-8"))
    available = MAX_COMPONENT_BYTES - suffix_bytes
    if available < 1:
        raise ValueError("suffix is longer than the maximum component length")

    encoded = text.encode("utf-8")
    if len(encoded) + suffix_bytes <= MAX_COMPONENT_BYTES:
        return text + suffix

    truncated = encoded[:available]
    while truncated:
        try:
            text = truncated.decode("utf-8").strip(" .")
            break
        except UnicodeDecodeError:
            truncated = truncated[:-1]
    return text.rstrip(" .") + suffix


def _provider_tag(provider_ids: dict[str, str | int] | None) -> str:
    if not provider_ids:
        return ""
    for provider in ("tmdb", "imdb", "tvdb"):
        if provider in provider_ids:
            return f" [{provider}id-{provider_ids[provider]}]"
    return ""


def movie_folder_name(
    title: str,
    year: int | None,
    provider_ids: dict[str, str | int] | None = None,
) -> str:
    title_part = sanitize_component(title)
    suffix = f" ({year})" if year is not None else ""
    suffix += _provider_tag(provider_ids)
    return sanitize_component(title_part, suffix)


def movie_file_name(
    title: str,
    year: int | None,
    version: str | None = None,
    placeholder: str = "disc",
) -> str:
    title_part = sanitize_component(title)
    suffix = f" ({year})" if year is not None else ""
    if version:
        suffix += f" - {sanitize_component(version)}"
    suffix += placeholder_extension(placeholder)
    return sanitize_component(title_part, suffix)


def show_folder_name(
    title: str,
    year: int | None,
    provider_ids: dict[str, str | int] | None = None,
) -> str:
    title_part = sanitize_component(title)
    suffix = f" ({year})" if year is not None else ""
    suffix += _provider_tag(provider_ids)
    return sanitize_component(title_part, suffix)


def season_folder_name(season: int) -> str:
    return f"Season {season:02d}"


def episode_file_name(
    show_title: str,
    season: int,
    episode: int,
    *,
    end_episode: int | None = None,
    part: int | None = None,
    episode_title: str | None = None,
    include_episode_title: bool = False,
    placeholder: str = "disc",
) -> str:
    title = sanitize_component(show_title)
    episode_width = 2 if episode <= 99 and (end_episode is None or end_episode <= 99) else 3
    if end_episode is not None:
        episode_width = max(episode_width, len(str(end_episode)))
    code = f"S{season:02d}E{episode:0{episode_width}d}"
    if end_episode is not None:
        code += f"-E{end_episode:0{episode_width}d}"

    suffix = f" {code}"
    if part is not None:
        suffix += f" Part {part}"
    elif include_episode_title and episode_title:
        suffix += f" - {sanitize_component(episode_title)}"
    suffix += placeholder_extension(placeholder)
    return sanitize_component(title, suffix)


def placeholder_extension(style: str = "disc") -> str:
    styles = {
        "disc": ".disc",
        "disc_dvd": ".dvd.disc",
        "disc_bluray": ".bluray.disc",
        "empty_mkv": ".mkv",
    }
    if style not in styles:
        raise ValueError(f"Unknown placeholder style: {style}")
    return styles[style]
