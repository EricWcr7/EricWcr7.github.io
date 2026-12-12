"""Tests for build_cv's transform of a CV's spec. Fixtures are synthetic; none of them is real CV content.

Run with: python3 -m unittest discover -s scripts
"""

import copy
import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import build_cv

RESEARCH = {
    "title": "Research Experience",
    "entries": [
        {
            "heading": "**Widget Studies, Example University**, Springfield",
            "dates": "Sep. 2099 – Present",
            "bullets": ["An example research bullet about widgets"],
        }
    ],
}

FIXTURE = {
    "title": "Example Person - CV",
    "author": "Example Person",
    "name": "Example Person",
    "contact": [
        {"text": "Springfield"},
        {"text": "+1 (555) 010-0199"},
        {"text": "someone@example.com", "link": "mailto:someone@example.com"},
        {"text": "Website", "link": "https://example.com/"},
    ],
    "sections": [
        {
            "title": "Education",
            "entries": [
                {
                    "heading": "**Example University**, Springfield",
                    "dates": "Sep. 2098 – Jun. 2102 (Expected)",
                    "bullets": [
                        "**Example Degree**: Example Studies",
                        "**GPA**: 9.99 (Fall 2098 – Winter 2099)",
                        "**Relevant Courses**: Example Studies",
                    ],
                }
            ],
        },
        {"title": "Skills", "lines": ["**Example Skills**: Widgets, Gadgets"]},
        RESEARCH,
        {
            "title": "Work Experience",
            "entries": [
                {
                    "heading": "**Example Role, Example Corp.**",
                    "dates": "May – Aug. 2100",
                    "bullets": ["Worked somewhere."],
                }
            ],
        },
    ],
}

FIXTURE_HASH = build_cv.research_fingerprint(RESEARCH)
GPA_LINE = "**GPA**: 9.99 (Fall 2098 – Winter 2099)"


def fixture() -> dict:
    return copy.deepcopy(FIXTURE)


make_web_copy = build_cv.make_web_copy  # the real function; MainTests replaces the module's name


def web_copy(spec: dict = FIXTURE) -> dict:
    return make_web_copy(spec, expected_research_sha256=FIXTURE_HASH)


def education(spec: dict) -> dict:
    return spec["sections"][0]["entries"][0]


def work(spec: dict) -> dict:
    return spec["sections"][3]["entries"][0]


class MakeWebCopyTests(unittest.TestCase):
    def test_removes_phone_and_keeps_the_other_contact_items(self) -> None:
        out = web_copy()
        self.assertEqual(
            [item["text"] for item in out["contact"]], ["Springfield", "someone@example.com", "Website"]
        )

    def test_removes_gpa_line_and_keeps_neighbouring_lines(self) -> None:
        out = web_copy()
        self.assertEqual(
            education(out)["bullets"],
            ["**Example Degree**: Example Studies", "**Relevant Courses**: Example Studies"],
        )

    def test_changes_nothing_else(self) -> None:
        expected = fixture()
        del expected["contact"][1]
        education(expected)["bullets"].remove(GPA_LINE)
        self.assertEqual(web_copy(), expected)

    def test_leaves_its_input_alone(self) -> None:
        spec = fixture()
        web_copy(spec)
        self.assertEqual(spec, FIXTURE)

    def test_research_bullet_edit_fails(self) -> None:
        spec = fixture()
        spec["sections"][2]["entries"][0]["bullets"][0] = "An example research bullet about gadgets"
        with self.assertRaisesRegex(build_cv.BuildError, "research section changed"):
            web_copy(spec)

    def test_missing_research_section_fails(self) -> None:
        spec = fixture()
        del spec["sections"][2]
        with self.assertRaisesRegex(build_cv.BuildError, 'one "Research Experience" section, found 0'):
            web_copy(spec)

    def test_two_research_sections_fail(self) -> None:
        spec = fixture()
        spec["sections"].append(copy.deepcopy(RESEARCH))
        with self.assertRaisesRegex(build_cv.BuildError, 'one "Research Experience" section, found 2'):
            web_copy(spec)

    def test_missing_phone_fails(self) -> None:
        spec = fixture()
        del spec["contact"][1]
        with self.assertRaisesRegex(build_cv.BuildError, "phone number in the contact line, found 0"):
            web_copy(spec)

    def test_two_phones_fail(self) -> None:
        spec = fixture()
        spec["contact"].append({"text": "555-010-0123"})
        with self.assertRaisesRegex(build_cv.BuildError, "phone number in the contact line, found 2"):
            web_copy(spec)

    def test_phone_number_written_out_elsewhere_fails(self) -> None:
        spec = fixture()
        work(spec)["bullets"][0] = "Worked somewhere. Phone 555-010-0199."
        with self.assertRaisesRegex(build_cv.BuildError, "phone number is still present"):
            web_copy(spec)

    def test_phone_number_in_a_link_fails(self) -> None:
        spec = fixture()
        spec["contact"][3]["link"] = "https://example.com/call/5550100199"
        with self.assertRaisesRegex(build_cv.BuildError, "phone number is still present"):
            web_copy(spec)

    def test_missing_gpa_line_fails(self) -> None:
        spec = fixture()
        education(spec)["bullets"].remove(GPA_LINE)
        with self.assertRaisesRegex(build_cv.BuildError, "one GPA line, found 0"):
            web_copy(spec)

    def test_two_gpa_lines_fail(self) -> None:
        spec = fixture()
        education(spec)["bullets"].append(GPA_LINE)
        with self.assertRaisesRegex(build_cv.BuildError, "one GPA line, found 2"):
            web_copy(spec)

    def test_relabelled_gpa_line_fails(self) -> None:
        spec = fixture()
        education(spec)["bullets"][1] = "**Grade Point Average**: 9.99 (Fall 2098 – Winter 2099)"
        with self.assertRaisesRegex(build_cv.BuildError, "one GPA line, found 0"):
            web_copy(spec)

    def test_gpa_line_without_a_value_fails(self) -> None:
        spec = fixture()
        education(spec)["bullets"][1] = "**GPA**: see transcript"
        with self.assertRaisesRegex(build_cv.BuildError, "no GPA value"):
            web_copy(spec)

    def test_gpa_mentioned_elsewhere_fails(self) -> None:
        spec = fixture()
        work(spec)["bullets"][0] = "Worked somewhere with a strong GPA."
        with self.assertRaisesRegex(build_cv.BuildError, "GPA mention"):
            web_copy(spec)

    def test_gpa_value_left_elsewhere_fails(self) -> None:
        spec = fixture()
        spec["sections"][1]["lines"][0] = "**Example Skills**: Widgets, averaging 9.99"
        with self.assertRaisesRegex(build_cv.BuildError, "GPA value"):
            web_copy(spec)


class RunBuilderTests(unittest.TestCase):
    def fake_builder(self, tmp: str, body: str) -> Path:
        path = Path(tmp) / "resume_docx.py"
        path.write_text(body, encoding="utf-8")
        return path

    def test_returns_what_the_builder_printed(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            builder = self.fake_builder(tmp, "import sys\nprint(' '.join(sys.argv[1:]))\n")
            self.assertEqual(build_cv.run_builder(builder, "dump", "cv.docx"), "dump cv.docx\n")

    def test_failure_raises_build_error(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            builder = self.fake_builder(tmp, "import sys\nsys.exit('resume_docx: the PDF has 3 pages, not 2')\n")
            with self.assertRaisesRegex(build_cv.BuildError, "check failed:\n.*3 pages"):
                build_cv.run_builder(builder, "check", "cv.docx", "cv.pdf")

    def test_missing_builder_raises_build_error(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaisesRegex(build_cv.BuildError, "dump failed"):
                build_cv.run_builder(Path(tmp) / "missing.py", "dump", "cv.docx")

    def test_dump_that_is_not_json_raises_build_error(self) -> None:
        with mock.patch.object(build_cv, "run_builder", return_value="not a spec"):
            with self.assertRaisesRegex(build_cv.BuildError, "did not print a spec"):
                build_cv.dump_spec(Path("resume_docx.py"), Path("cv.docx"))


class ExportPdfTests(unittest.TestCase):
    def test_builds_exports_and_checks_before_saving(self) -> None:
        calls = []

        def fake_builder(builder: Path, command: str, *args: str) -> str:
            calls.append((command, args))
            if command == "pdf":
                Path(args[1]).write_text("pdf", encoding="utf-8")
            return ""

        with tempfile.TemporaryDirectory() as tmp, mock.patch.object(
            build_cv, "run_builder", side_effect=fake_builder
        ):
            output = Path(tmp) / "nested" / "cv.pdf"
            build_cv.export_pdf(FIXTURE, Path("resume_docx.py"), output)
            self.assertEqual(output.read_text(encoding="utf-8"), "pdf")
        self.assertEqual([command for command, _ in calls], ["build", "pdf", "check"])
        self.assertEqual(calls[2][1][2:], ("--pages", "2", "--author", "Example Person"))

    def test_failed_check_saves_nothing(self) -> None:
        def fake_builder(builder: Path, command: str, *args: str) -> str:
            if command == "pdf":
                Path(args[1]).write_text("pdf", encoding="utf-8")
            if command == "check":
                raise build_cv.BuildError("the PDF has 3 pages, not 2")
            return ""

        with tempfile.TemporaryDirectory() as tmp, mock.patch.object(
            build_cv, "run_builder", side_effect=fake_builder
        ):
            output = Path(tmp) / "cv.pdf"
            with self.assertRaises(build_cv.BuildError):
                build_cv.export_pdf(FIXTURE, Path("resume_docx.py"), output)
            self.assertFalse(output.exists())


class MainTests(unittest.TestCase):
    def run_main(self, tmp: Path, *extra: str) -> tuple[Path, Path]:
        default, legacy = tmp / "new.pdf", tmp / "old.pdf"

        def fake_export(spec: dict, builder: Path, output: Path) -> None:
            output.write_text("pdf", encoding="utf-8")

        with mock.patch.object(build_cv, "DEFAULT_OUTPUT", default), mock.patch.object(
            build_cv, "LEGACY_OUTPUT", legacy
        ), mock.patch.object(build_cv, "make_web_copy", side_effect=web_copy), mock.patch.object(
            build_cv, "run_builder", return_value=json.dumps(FIXTURE)
        ), mock.patch.object(build_cv, "export_pdf", side_effect=fake_export) as export, mock.patch(
            "builtins.print"
        ):
            self.assertEqual(build_cv.main(["cv.docx", "--builder", "resume_docx.py", *extra]), 0)
        self.exported = export.call_args.args[0]
        return default, legacy

    def test_default_output_is_copied_to_legacy_name(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            default, legacy = self.run_main(Path(tmp).resolve())
            self.assertEqual(legacy.read_text(encoding="utf-8"), "pdf")

    def test_other_output_is_not_copied(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            other = Path(tmp).resolve() / "other.pdf"
            default, legacy = self.run_main(Path(tmp).resolve(), "-o", str(other))
            self.assertTrue(other.exists())
            self.assertFalse(legacy.exists())

    def test_exports_the_web_copy_not_the_source(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            self.run_main(Path(tmp).resolve())
        self.assertEqual(self.exported, web_copy())

    def test_builder_failure_is_reported(self) -> None:
        with mock.patch.object(
            build_cv, "run_builder", side_effect=build_cv.BuildError("resume_docx.py dump failed")
        ), mock.patch("builtins.print") as printed:
            self.assertEqual(build_cv.main(["cv.docx", "--builder", "resume_docx.py"]), 1)
        self.assertIn("dump failed", printed.call_args.args[0])


if __name__ == "__main__":
    unittest.main()
