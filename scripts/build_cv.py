#!/usr/bin/env python3
"""Build the public web copy of the General CV.

The General CV is a Word document. The web copy differs from it in exactly two ways:

1. the phone number is removed from the contact line;
2. the GPA line is removed from the education section.

Every edit must match exactly once, so a change in the CV's structure stops the
build instead of silently publishing something unintended. The research section
is published as written, but the build stops whenever it changes, so new
research wording is reviewed before it goes public.

The CV's own builder, resume_docx.py, does the document work through its
command line: `dump` reads the CV, `build` writes the web copy as a Word
document, `pdf` exports it with Microsoft Word, and `check` passes only if the
PDF has two pages and the same words, title, author, and links as the web copy.
The builder needs python-docx, PyMuPDF, and Microsoft Word for Mac.

When built to the default output, the PDF is written to assets/Eric-Wang-CV.pdf
and copied to assets/Yi-Fan-Eric-Wang-CV.pdf, the earlier name, so links to it
keep working.

Usage: python3 scripts/build_cv.py PATH/TO/CV.docx --builder PATH/TO/resume_docx.py [-o OUTPUT.pdf]
"""

from __future__ import annotations

import argparse
import copy
import hashlib
import json
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ASSETS = Path(__file__).resolve().parent.parent / "assets"
DEFAULT_OUTPUT = ASSETS / "Eric-Wang-CV.pdf"
LEGACY_OUTPUT = ASSETS / "Yi-Fan-Eric-Wang-CV.pdf"
PAGES = 2

# Fingerprint of the source CV's research section (see research_fingerprint).
# When that section changes, the build stops so the new wording can be reviewed
# before it is published; then update this value.
EXPECTED_RESEARCH_SHA256 = "7964fc7128aba743f9cdbd1974938c0aeb4677b2bf55b1f9e4ba7eb138addda5"
RESEARCH_TITLE = "Research Experience"

PHONE = re.compile(r"\+?[\d\s().-]+")
GPA_BULLET = re.compile(r"\*\*GPA\*\*:")
GPA_VALUE = re.compile(r"\d+\.\d+")


class BuildError(Exception):
    """The source CV no longer has the structure this build expects."""


def digits_of(text: str) -> str:
    return re.sub(r"\D", "", text)


def is_phone(item: dict) -> bool:
    """Whether a contact item is a phone number and nothing else."""
    return "link" not in item and PHONE.fullmatch(item["text"]) is not None and len(digits_of(item["text"])) >= 7


def research_fingerprint(section: dict) -> str:
    """SHA-256 of a research section: its title, headings, dates, and bullets."""
    canonical = json.dumps(section, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def all_text(spec: dict) -> list[str]:
    """Every piece of text and every link the document carries."""
    parts = [spec["title"], spec.get("author", ""), spec["name"]]
    for item in spec["contact"]:
        parts += [item["text"], item.get("link", "")]
    for section in spec["sections"]:
        parts += [section["title"], *section.get("lines", [])]
        for entry in section.get("entries", []):
            parts += [entry["heading"], entry.get("dates", ""), *entry.get("bullets", [])]
    return parts


def make_web_copy(spec: dict, expected_research_sha256: str = EXPECTED_RESEARCH_SHA256) -> dict:
    """Return the web copy of a CV's spec, as resume_docx.py dumps it."""
    web = copy.deepcopy(spec)

    phones = [item for item in web["contact"] if is_phone(item)]
    if len(phones) != 1:
        raise BuildError(f"expected exactly one phone number in the contact line, found {len(phones)}")
    web["contact"] = [item for item in web["contact"] if item is not phones[0]]
    phone_tail = digits_of(phones[0]["text"])[-7:]

    gpa_lines = [
        (entry, bullet)
        for section in web["sections"]
        for entry in section.get("entries", [])
        for bullet in entry.get("bullets", [])
        if GPA_BULLET.match(bullet)
    ]
    if len(gpa_lines) != 1:
        raise BuildError(f"expected exactly one GPA line, found {len(gpa_lines)}")
    gpa_entry, gpa_line = gpa_lines[0]
    gpa_value = GPA_VALUE.search(gpa_line)
    if gpa_value is None:
        raise BuildError("the GPA line has no GPA value")
    gpa_entry["bullets"].remove(gpa_line)

    research = [section for section in web["sections"] if section["title"] == RESEARCH_TITLE]
    if len(research) != 1:
        raise BuildError(f'expected exactly one "{RESEARCH_TITLE}" section, found {len(research)}')
    actual = research_fingerprint(research[0])
    if actual != expected_research_sha256:
        raise BuildError(
            f"research section changed (fingerprint {actual}). Review the new research wording "
            "for public use, then set EXPECTED_RESEARCH_SHA256 in scripts/build_cv.py to this value."
        )

    for text in all_text(web):
        if phone_tail in digits_of(text):
            raise BuildError("the phone number is still present")
        if "gpa" in text.lower():
            raise BuildError("a GPA mention is still present")
        if gpa_value.group() in text:
            raise BuildError("the GPA value is still present")
    return web


def run_builder(builder: Path, *args: str) -> str:
    """Run one resume_docx.py command and return what it printed."""
    result = subprocess.run(
        [sys.executable, "-I", str(builder), *args],
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=False,
    )
    if result.returncode != 0:
        raise BuildError(f"resume_docx.py {args[0]} failed:\n{(result.stdout + result.stderr).strip()}")
    return result.stdout


def dump_spec(builder: Path, source: Path) -> dict:
    """Return the spec of the CV, as resume_docx.py dumps it."""
    output = run_builder(builder, "dump", str(source))
    try:
        return json.loads(output)
    except ValueError as error:
        raise BuildError(f"resume_docx.py dump did not print a spec: {error}") from None


def export_pdf(spec: dict, builder: Path, output: Path) -> None:
    """Write the web copy as a Word document, export its PDF with Word, check the PDF, and save it."""
    with tempfile.TemporaryDirectory() as tmp:
        spec_path, docx, pdf = (Path(tmp) / name for name in ("cv.json", "cv.docx", "cv.pdf"))
        spec_path.write_text(json.dumps(spec, ensure_ascii=False), encoding="utf-8")
        run_builder(builder, "build", str(spec_path), str(docx))
        run_builder(builder, "pdf", str(docx), str(pdf))
        author = ["--author", spec["author"]] if "author" in spec else []
        run_builder(builder, "check", str(docx), str(pdf), "--pages", str(PAGES), *author)
        output.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(pdf, output)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Build the public web copy of the General CV.")
    parser.add_argument("source", type=Path, help="path to the General CV .docx file")
    parser.add_argument("--builder", type=Path, required=True, help="path to the CV's builder, resume_docx.py")
    parser.add_argument("-o", "--output", type=Path, default=DEFAULT_OUTPUT, help="PDF to write")
    args = parser.parse_args(argv)

    try:
        spec = make_web_copy(dump_spec(args.builder, args.source))
        export_pdf(spec, args.builder, args.output)
        if args.output.resolve() == DEFAULT_OUTPUT:
            shutil.copyfile(args.output, LEGACY_OUTPUT)
    except (BuildError, OSError) as error:
        print(f"build_cv: {error}", file=sys.stderr)
        return 1
    print(f"Wrote {args.output} ({PAGES} pages)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
