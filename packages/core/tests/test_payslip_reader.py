"""The payslips are invented, with layouts that payroll software uses."""

import pytest

from patrimonio_core.models import PayslipAmounts, Person
from patrimonio_core.services.payslip_reader import find_person, has_amounts, read_payslip

pytestmark = pytest.mark.unit

AMOUNTS = PayslipAmounts(
    gross_cents=3900_00,
    net_before_taxes_cents=3000_00,
    net_taxable_cents=3200_00,
    withholding_rate=0.1,
)
GROSS, NET = ["gross_cents"], ["net_before_taxes_cents"]
WITHHOLDING = ["net_taxable_cents", "withholding_rate"]

# Amounts with a point, a negative rate, and totals in a table at the end.
WITH_TABLE = """
   BULLETIN DE PAIE                                Période du 01/12/2026 au 31/12/2026
   Date d'entrée : 01/03/2020                      Payé le 02/01/2027
        Eléments de paie                         Base       Taux    A déduire    A payer  Patronales
Salaire de base (Forfait 218 jours)                                              3 850.00
Salaire brut                                                                     3 900.00
Sécurité Sociale plafonnée                   3 900.00     6.9000     269.10         331.50
CSG déduct. de l'impôt sur le revenu         3 831.75     6.8000     260.56
Total des cotisations et contributions                               900.00                 1 500.00
Montant net social                           3 050.00
Net à payer avant impôt sur le revenu                                            3 000.00
Impôt sur le revenu prélevé à la source - PAS 3 200.00  - 10.0000    320.00
             Taux personnalisé
Impôt sur le revenu : cumul PAS annuel       3 840.00
Net payé                                                                         2 680.00

             Jours                 Brut    Plafond S.S.   Net imposable   Ch. patronales
Mensuel      22.00             3 900.00        3 900.00        3 200.00         1 500.00
Annuel      264.00            46 800.00       46 800.00       38 400.00        18 000.00
"""

WITH_CUMULATED_COLUMN = """
                                                               Mois           Cumul
SALAIRE BRUT                                                 3 900,00       46 800,00
NET À PAYER AVANT IMPÔT SUR LE REVENU (en euros)             3 000,00 €
PAS (taux neutre)          3 200,00    10,00 %      320,00
"""

ONE_LINE = """
Total brut            3.900,00 EUR
Net payé avant impôt  3.000,00 EUR
Prélèvement à la source 3.200,00 10,0 320,00 Cumul 3.840,00
"""


def _without(text: str, *fragments: str) -> str:
    return "\n".join(
        line for line in text.splitlines() if not any(fragment in line for fragment in fragments)
    )


@pytest.mark.parametrize("text", [WITH_TABLE, WITH_CUMULATED_COLUMN, ONE_LINE])
def test_amounts_of_the_month(text: str) -> None:
    assert read_payslip(text).amounts == AMOUNTS


@pytest.mark.parametrize(
    ("text", "reason", "fields"),
    [
        ("", "missing", [*GROSS, *NET, *WITHHOLDING]),
        # The net social is not used instead.
        (_without(WITH_TABLE, "avant"), "missing", NET),
        (_without(WITH_TABLE, "PAS"), "missing", WITHHOLDING),
        (WITH_CUMULATED_COLUMN.replace("Cumul", ""), "several", GROSS),
        (WITH_TABLE + ONE_LINE.replace("3.000", "3.100"), "several", NET),
        (WITH_TABLE + "PAS   3 100,00   10,00   310,00", "several", WITHHOLDING),
        # Digits misread.
        (WITH_TABLE.replace("320.00", "820.00"), "contradiction", WITHHOLDING),
        (WITH_TABLE.replace("10.0000", "16.0000"), "contradiction", WITHHOLDING),
        (WITH_TABLE.replace("3 000.00", "8 000.00"), "contradiction", NET),
        (WITH_TABLE.replace("3 900.00", "3 100.00"), "contradiction", ["net_taxable_cents"]),
    ],
)
def test_uncertain_payslips_are_refused(text: str, reason: str, fields: list[str]) -> None:
    reading = read_payslip(text)
    assert reading.amounts is None
    assert reading.problem and (reading.problem.reason, reading.problem.fields) == (reason, fields)


@pytest.mark.parametrize(
    ("text", "expected"),
    [("Net 1 234,56", True), ("Paid on 01.12.2026 at 6.9000", False), ("Rate 10,00 %", False)],
)
def test_what_is_an_amount(text: str, expected: bool) -> None:
    assert has_amounts(text) is expected


@pytest.mark.parametrize(
    ("header", "period"),
    [
        ("Période du 01/12/2026 au 31/12/2026   Entrée le 01/03/2020", "2026-12"),
        ("du 01.02.24 au 29.02.24", "2024-02"),
        ("Bulletin de paie   Décembre 2026\nCongés acquis depuis juin 2026", "2026-12"),
        ("Période : 08/2026", "2026-08"),
        ("BULLETIN DE SALAIRE\nPériode : Octobre 2026", "2026-10"),
        ("Période :   Octobre   2026", "2026-10"),
        # Other dates do not matter next to the period.
        ("Période : Octobre 2026\nCongés du 01/06/2026 au 30/06/2026", "2026-10"),
        ("Période : Octobre 2026\nDate de paie : 03 novembre 2026", "2026-10"),
        ("Période du 1er au 31 octobre 2026\nBulletin de novembre 2026", "2026-10"),
        # Nor are they taken for it.
        ("Date de paie : 03 novembre 2026", None),
        ("Payé le 3 novembre 2026", None),
        ("Congés du 01/06/2026 au 30/06/2026", None),
        ("AOÛT 2026", "2026-08"),
        ("Févr. 2026", "2026-02"),
        ("Période du 26/11/2026 au 25/12/2026", None),  # which of the two?
        ("Novembre 2026   Décembre 2026", None),
        ("Payé le 02/01/2027", None),
        ("", None),
    ],
)
def test_month(header: str, period: str | None) -> None:
    reading = read_payslip(header + ONE_LINE)
    assert reading.amounts == AMOUNTS
    assert reading.period == period


@pytest.mark.parametrize(
    ("line", "rate"),
    [
        ("PAS   6 100,50   - 21,2000   1 293,31", 0.212),
        ("Impôt sur le revenu prélevé à la source   6.100,50   21,20 %   -1.293,31", 0.212),
        ("Impôt sur le revenu prélevé à la source   6 100,50   0,00   0,00", 0.0),
    ],
)
def test_rate(line: str, rate: float) -> None:
    text = f"Salaire brut 7 500,00\nNet à payer avant impôt 5 500,00\n{line}"
    amounts = read_payslip(text).amounts
    assert amounts and (amounts.net_taxable_cents, amounts.withholding_rate) == (6100_50, rate)


@pytest.mark.parametrize(
    ("text", "name"),
    [
        ("Monsieur Bruno SILVA COSTA", "Bruno"),
        ("   Mme  SILVA  Zoé", "Zoé"),
        ("M. BRUNO SILVA\n12 rue Zoé Costa", "Bruno"),
        ("SILVA Bruno\n12 rue des Lilas", "Bruno"),
        ("Madame Ana Maria COSTA", "Ana Costa"),
        ("Madame Ana SILVA", None),  # not the one called Ana Costa
        ("Monsieur Brunoy SILVA", None),
        ("Monsieur Paul SILVA\n12 rue Bruno Costa", None),
        ("Bruno SILVA\nZoé SILVA", None),
        ("Madame, Monsieur,\nBruno SILVA", "Bruno"),
        ("", None),
    ],
)
def test_person(text: str, name: str | None) -> None:
    people = [
        Person(
            id=i,
            name=called,
            gross_cents=1,
            net_before_taxes_cents=1,
            net_taxable_cents=1,
            net_taxable_avg_cents=1,
            withholding_rate=0,
        )
        for i, called in enumerate(("Bruno", "Zoé", "Ana Costa"), 1)
    ]
    found = find_person(text, people)
    assert (found.name if found else None) == name


def test_what_is_certain_in_spite_of_a_problem() -> None:
    gross, net = "Salaire brut   3 900,00", "Net à payer avant impôt   3 000,00"
    pas = "Prélèvement à la source   3 200,00   10,00   320,00"

    reading = read_payslip(f"Période : Octobre 2026\n{gross}\n{pas}")
    assert reading.amounts is None
    assert reading.problem and reading.problem.fields == ["net_before_taxes_cents"]
    assert reading.period == "2026-10"
    assert (reading.certain.gross_cents, reading.certain.net_before_taxes_cents) == (390000, None)
    assert (reading.certain.net_taxable_cents, reading.certain.withholding_rate) == (320000, 0.1)

    misread = read_payslip(f"{gross}\n{net}\n{pas.replace('320,00', '820,00')}").certain
    assert (misread.gross_cents, misread.net_before_taxes_cents) == (390000, 300000)
    assert (misread.net_taxable_cents, misread.withholding_rate) == (None, None)

    # It may be the gross that is wrong.
    apart = read_payslip(f"{gross.replace('3 900', '39 000')}\n{net}\n{pas}").certain
    assert (apart.gross_cents, apart.net_before_taxes_cents, apart.net_taxable_cents) == (None,) * 3
    assert apart.withholding_rate == 0.1
