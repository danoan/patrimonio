"""What the tabs of the settings show."""

from patrimonio_core.models import HouseholdSettings
from patrimonio_core.services.payslips import averaged
from patrimonio_web_client.api import ApiClient


def settings_context(household: HouseholdSettings) -> dict[str, object]:
    """For `partials/_settings_form.html`."""
    return {
        "pfu": household.pfu,
        "fixed_expense_tag": household.fixed_expense_tag or "",
        "exceptional_tag": household.exceptional_tag or "",
    }


def household_context(api: ApiClient) -> dict[str, object]:
    """For the tab of the household."""
    people, payslips = api.people(), api.payslips()
    return {
        "people": people,
        "payslips": payslips,
        "names": {p.person.id: p.person.name for p in people},
        # person id -> how many payslips their average is made of
        "averaged": {p.person.id: len(averaged(payslips, p.person.id)) for p in people},
    }
