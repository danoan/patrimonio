"""Read a payslip in PDF on this computer: its text or, if it is scanned, OCR.

To see what is read from a file, without saving anything:

    python -m patrimonio_web_api.payslip_pdf FILE
"""

import logging
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

from patrimonio_core.models import PayslipProblem, PayslipReading
from patrimonio_core.money import fmt_eur, fmt_pct
from patrimonio_core.services.payslip_reader import MAX_BYTES, has_amounts, read_payslip

logger = logging.getLogger(__name__)

_MAX_PAGES = 4
_SECONDS = 30  # for each program


def _run(*command: str, stdin: bytes = b"") -> str:
    result = subprocess.run(command, input=stdin, capture_output=True, check=True, timeout=_SECONDS)
    return result.stdout.decode("utf-8", errors="replace")


def _ocr(pdf: bytes) -> str:
    # The English data reads the same digits, and accents do not matter.
    language = "fra" if "fra" in _run("tesseract", "--list-langs").split() else "eng"
    with TemporaryDirectory() as folder:
        _run(
            *("pdftoppm", "-r", "300", "-gray", "-png", "-l", str(_MAX_PAGES)),
            *("-", f"{folder}/page"),
            stdin=pdf,
        )
        return "\n".join(
            _run(
                *("tesseract", str(page), "-", "-l", language, "--psm", "6"),
                *("-c", "preserve_interword_spaces=1"),
            )
            for page in sorted(Path(folder).iterdir())
        )


def read_pdf(pdf: bytes) -> PayslipReading:
    if len(pdf) > MAX_BYTES:
        return PayslipReading(problem=PayslipProblem(reason="too_large"))
    if b"%PDF-" not in pdf[:1024]:
        return PayslipReading(problem=PayslipProblem(reason="not_pdf"))
    try:
        text = _run("pdftotext", "-layout", "-l", str(_MAX_PAGES), "-", "-", stdin=pdf)
        if not has_amounts(text):
            text = _ocr(pdf)
    except FileNotFoundError as exc:
        logger.error("Not installed, and needed to read payslips: %s", exc.filename)
        return PayslipReading(problem=PayslipProblem(reason="no_reader"))
    except (subprocess.CalledProcessError, subprocess.TimeoutExpired) as exc:
        logger.warning("%s could not read a payslip", exc.cmd[0])
        return PayslipReading(problem=PayslipProblem(reason="unreadable"))
    return read_payslip(text)


def main() -> None:
    if len(sys.argv) != 2:
        sys.exit("Usage: python -m patrimonio_web_api.payslip_pdf FILE")
    try:
        reading = read_pdf(Path(sys.argv[1]).read_bytes())
    except OSError as exc:
        sys.exit(f"Error: {exc}")
    if reading.amounts is None:
        problem = reading.problem
        sys.exit(f"Refused: {problem.reason} {', '.join(problem.fields)}" if problem else "Refused")
    sys.stdout.write(f"{'month':<18}{reading.period or 'not found':>14}\n")
    for field, value in reading.amounts.model_dump().items():
        shown = fmt_pct(value, 2) if field == "withholding_rate" else fmt_eur(value)
        sys.stdout.write(f"{field.removesuffix('_cents'):<18}{shown:>14}\n")


if __name__ == "__main__":
    main()
