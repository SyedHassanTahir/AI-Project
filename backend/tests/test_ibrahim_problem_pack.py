"""Schema and invariant tests for Ibrahim Wasim's 5 demo problems (Problems 6-10)."""

import json
import subprocess
import sys
from pathlib import Path

from app.models.problem import ComparisonMode
from app.schemas.problem import ProblemCreate
from app.services.comparator import compare_outputs

PACK_PATH = Path(__file__).resolve().parents[1] / "app" / "seed_data" / "ibrahim_problems.json"
REQUIRED_STARTER_LANGUAGES = {"python", "cpp", "java", "javascript"}


def test_ibrahim_problem_pack_schema_and_counts() -> None:
    data = json.loads(PACK_PATH.read_text(encoding="utf-8"))
    problems = data["problems"]
    assert len(problems) == 5

    modes_seen: set[str] = set()
    for raw in problems:
        payload = ProblemCreate(
            title=raw["title"],
            statement_md=raw["statement_md"],
            input_format=raw["input_format"],
            output_format=raw["output_format"],
            constraints=raw["constraints"],
            difficulty=raw["difficulty"],
            tags=raw["tags"],
            time_limit_ms=raw["time_limit_ms"],
            memory_limit_kb=raw["memory_limit_kb"],
            max_marks=raw["max_marks"],
            comparison_mode=raw["comparison_mode"],
            float_epsilon=raw["float_epsilon"],
            stop_on_first_fail=raw["stop_on_first_fail"],
            count_public_in_score=raw["count_public_in_score"],
            ai_weight_pct=raw["ai_weight_pct"],
            marking_notes=raw["marking_notes"],
            reference_solution_code=raw["reference_solution_code"],
            reference_solution_lang=raw["reference_solution_lang"],
            starter_codes=raw["starter_codes"],
        )
        assert payload.reference_solution_code.strip()
        modes_seen.add(payload.comparison_mode.value)

        starter_langs = {sc.language for sc in payload.starter_codes}
        assert REQUIRED_STARTER_LANGUAGES.issubset(starter_langs)

        cases = raw["test_cases"]
        pub_count = sum(1 for tc in cases if tc["is_public"])
        hid_count = sum(1 for tc in cases if not tc["is_public"])
        assert pub_count >= 2
        assert hid_count >= 8

        seen_inputs = [tc["input_data"] for tc in cases]
        assert len(seen_inputs) == len(set(seen_inputs)), f"Duplicate input in {raw['title']}"

    assert ComparisonMode.FLOAT_TOLERANCE.value in modes_seen


def test_ibrahim_python_reference_solutions_pass_all_cases() -> None:
    data = json.loads(PACK_PATH.read_text(encoding="utf-8"))
    for raw in data["problems"]:
        mode = ComparisonMode(raw["comparison_mode"])
        eps = float(raw.get("float_epsilon", 1e-6))
        ref_code = raw["reference_solution_code"]
        assert raw["reference_solution_lang"] == "python"

        for idx, tc in enumerate(raw["test_cases"], start=1):
            proc = subprocess.run(
                [sys.executable, "-c", ref_code],
                input=tc["input_data"],
                text=True,
                capture_output=True,
                timeout=5,
                check=False,
            )
            assert proc.returncode == 0, (
                f"{raw['title']} case #{idx} crashed: {proc.stderr}"
            )
            result = compare_outputs(proc.stdout, tc["expected_output"], mode, epsilon=eps)
            assert result.passed, (
                f"{raw['title']} case #{idx} failed ({mode.value}): "
                f"expected={tc['expected_output']!r} actual={proc.stdout!r}"
            )
