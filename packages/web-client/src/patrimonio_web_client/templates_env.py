from datetime import datetime
from pathlib import Path

from fastapi.templating import Jinja2Templates
from jinja2 import pass_context
from jinja2.runtime import Context

from patrimonio_core.money import cents_to_input, fmt_eur, fmt_pct, fmt_usd
from patrimonio_core.services.ledger import is_resolved
from patrimonio_web_client.flows import flow_of, signed_eur
from patrimonio_web_client.history import maker, sentence
from patrimonio_web_client.i18n import SUPPORTED_LOCALES, resolve_locale, translate

templates = Jinja2Templates(directory=Path(__file__).parent / "templates")
templates.env.filters["eur"] = fmt_eur
templates.env.filters["usd"] = fmt_usd
templates.env.filters["pct"] = fmt_pct
templates.env.filters["cents_to_input"] = cents_to_input
templates.env.filters["signed_eur"] = signed_eur


def local_time(moment: str) -> str:
    """A stored moment (ISO, in UTC) in the time zone of this computer, to the minute."""
    return datetime.fromisoformat(moment).astimezone().strftime("%Y-%m-%d %H:%M")


templates.env.filters["local_time"] = local_time
templates.env.filters["sentence"] = sentence  # type: ignore[assignment]
templates.env.filters["maker"] = maker  # type: ignore[assignment]


@pass_context
def t(context: Context, key: str, **kwargs: object) -> str:
    return translate(current_locale(context), key, **kwargs)


@pass_context
def current_locale(context: Context) -> str:
    return resolve_locale(context["request"].cookies.get("locale"))


templates.env.globals["t"] = t  # type: ignore[arg-type]
templates.env.globals["translate"] = translate  # type: ignore[arg-type]
templates.env.globals["supported_locales"] = SUPPORTED_LOCALES  # type: ignore[assignment]
templates.env.globals["current_locale"] = current_locale  # type: ignore[arg-type]
templates.env.globals["flow_of"] = flow_of  # type: ignore[arg-type]
templates.env.globals["is_resolved"] = is_resolved  # type: ignore[arg-type]
