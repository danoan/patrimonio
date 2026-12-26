"""What the tab of the household shows, in the settings."""

from patrimonio_core.services.payslips import averaged
from patrimonio_web_client.api import ApiClient


def household_context(api: ApiClient) -> dict[str, object]:
    people, payslips = api.people(), api.payslips()
    return {
        "people": people,
        "payslips": payslips,
        "names": {p.person.id: p.person.name for p in people},
        # person id -> how many payslips their average is made of
        "averaged": {p.person.id: len(averaged(payslips, p.person.id)) for p in people},
    }
