"""Tags are kept as one text, separated by commas."""


def split_tags(tags: str | None) -> set[str]:
    return {tag.strip() for tag in (tags or "").split(",") if tag.strip()}
