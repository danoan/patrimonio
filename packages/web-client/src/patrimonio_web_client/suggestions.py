"""Values already in use, offered while typing (`partials/_suggestions.html`)."""

from patrimonio_web_client.api import ApiClient


def suggestions(api: ApiClient) -> dict[str, object]:
    return {"known_categories": api.categories(), "known_tags": api.settings().available_tags}
