"""Problem bank, test case CRUD, clone, publish gate, and safe bulk ZIP/JSON/CSV importer."""

import csv
import io
import json
import re
import zipfile
from pathlib import PurePosixPath

from fastapi import HTTPException, status
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session, selectinload

from app.models.problem import (
    Problem,
    ProblemDifficulty,
    ProblemStarterCode,
    ProblemStatus,
    TestCase,
)
from app.models.user import User
from app.schemas.problem import (
    BulkUploadError,
    BulkUploadResult,
    ProblemCreate,
    ProblemStaffSummary,
    ProblemStudentRead,
    ProblemUpdate,
    StarterCodePayload,
    StarterCodeRead,
    TestCaseCreate,
    TestCasePublicRead,
    TestCaseUpdate,
)
from app.services.admin_service import get_or_create_platform_settings
from app.services.audit import record_audit

MAX_ZIP_FILES = 200
MAX_ZIP_UNCOMPRESSED_BYTES = 10 * 1024 * 1024  # 10 MB
MAX_UPLOAD_BYTES = 5 * 1024 * 1024  # 5 MB

MIN_PUBLIC_TESTS_TO_PUBLISH = 2
MIN_HIDDEN_TESTS_TO_PUBLISH = 8


def _slugify(title: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", title.strip().lower()).strip("-")
    return slug[:180] or "problem"


def _unique_slug(db: Session, title: str) -> str:
    base = _slugify(title)
    candidate = base
    suffix = 2
    while db.scalar(select(Problem.id).where(Problem.slug == candidate)) is not None:
        candidate = f"{base}-{suffix}"
        suffix += 1
    return candidate


def _enforce_platform_limits(
    db: Session, *, time_limit_ms: int, memory_limit_kb: int, ref_lang: str | None = None
) -> None:
    platform = get_or_create_platform_settings(db)
    if time_limit_ms > platform.max_time_ms:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=(
                f"Time limit {time_limit_ms}ms exceeds platform maximum "
                f"{platform.max_time_ms}ms."
            ),
        )
    if memory_limit_kb > platform.max_memory_kb:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=(
                f"Memory limit {memory_limit_kb}KB exceeds platform maximum "
                f"{platform.max_memory_kb}KB."
            ),
        )
    if ref_lang and ref_lang not in platform.enabled_languages:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Language '{ref_lang}' is not enabled in platform settings.",
        )


def _upsert_starter_codes(
    db: Session, problem: Problem, payloads: list[StarterCodePayload]
) -> None:
    existing = {sc.language: sc for sc in problem.starter_codes}
    for item in payloads:
        if item.language in existing:
            existing[item.language].code = item.code
        else:
            db.add(
                ProblemStarterCode(
                    problem_id=problem.id, language=item.language, code=item.code
                )
            )


def list_problems_staff(
    db: Session,
    *,
    problem_status: ProblemStatus | None = None,
    difficulty: ProblemDifficulty | None = None,
    tag: str | None = None,
    search: str | None = None,
) -> list[ProblemStaffSummary]:
    """List problems for Teachers/Admins with public & hidden test case counts."""
    stmt = (
        select(Problem)
        .options(selectinload(Problem.test_cases))
        .order_by(Problem.updated_at.desc())
    )
    if problem_status is not None:
        stmt = stmt.where(Problem.status == problem_status)
    if difficulty is not None:
        stmt = stmt.where(Problem.difficulty == difficulty)
    if search:
        pattern = f"%{search.strip().lower()}%"
        stmt = stmt.where(
            or_(func.lower(Problem.title).like(pattern), func.lower(Problem.slug).like(pattern))
        )

    rows = list(db.scalars(stmt).all())
    if tag:
        target = tag.strip().lower()
        rows = [p for p in rows if target in [t.lower() for t in (p.tags or [])]]

    summaries: list[ProblemStaffSummary] = []
    for p in rows:
        pub = sum(1 for tc in p.test_cases if tc.is_public)
        hid = sum(1 for tc in p.test_cases if not tc.is_public)
        summaries.append(
            ProblemStaffSummary(
                id=p.id,
                title=p.title,
                slug=p.slug,
                difficulty=p.difficulty,
                tags=p.tags or [],
                time_limit_ms=p.time_limit_ms,
                memory_limit_kb=p.memory_limit_kb,
                max_marks=p.max_marks,
                status=p.status,
                reference_verified=p.reference_verified,
                public_test_count=pub,
                hidden_test_count=hid,
                updated_at=p.updated_at,
            )
        )
    return summaries


def get_problem_staff(db: Session, problem_id: str) -> Problem:
    """Return full problem with starter codes and ALL test cases (staff only)."""
    problem = db.scalar(
        select(Problem)
        .options(selectinload(Problem.starter_codes), selectinload(Problem.test_cases))
        .where(Problem.id == problem_id)
        .execution_options(populate_existing=True)
    )
    if problem is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Problem not found.")
    return problem


def list_published_problems_student(
    db: Session,
    *,
    difficulty: ProblemDifficulty | None = None,
    search: str | None = None,
) -> list[Problem]:
    """List only published problems for student catalog."""
    stmt = (
        select(Problem)
        .where(Problem.status == ProblemStatus.PUBLISHED)
        .order_by(Problem.title.asc())
    )
    if difficulty is not None:
        stmt = stmt.where(Problem.difficulty == difficulty)
    if search:
        pattern = f"%{search.strip().lower()}%"
        stmt = stmt.where(func.lower(Problem.title).like(pattern))
    return list(db.scalars(stmt).all())


def get_problem_student(db: Session, problem_id: str) -> ProblemStudentRead:
    """Return student-safe published problem DTO.

    Strict isolation (FR-PROB-03): ONLY queries public test cases (`is_public=True`).
    Hidden test cases, marking notes, and reference solutions are never serialized.
    """
    problem = db.scalar(
        select(Problem)
        .options(selectinload(Problem.starter_codes))
        .where(Problem.id == problem_id, Problem.status == ProblemStatus.PUBLISHED)
    )
    if problem is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Problem not found.")

    public_cases = list(
        db.scalars(
            select(TestCase)
            .where(TestCase.problem_id == problem.id, TestCase.is_public.is_(True))
            .order_by(TestCase.order_index.asc())
        ).all()
    )

    return ProblemStudentRead(
        id=problem.id,
        title=problem.title,
        slug=problem.slug,
        statement_md=problem.statement_md,
        input_format=problem.input_format,
        output_format=problem.output_format,
        constraints=problem.constraints,
        difficulty=problem.difficulty,
        tags=problem.tags or [],
        time_limit_ms=problem.time_limit_ms,
        memory_limit_kb=problem.memory_limit_kb,
        max_marks=problem.max_marks,
        comparison_mode=problem.comparison_mode,
        starter_codes=[StarterCodeRead.model_validate(sc) for sc in problem.starter_codes],
        public_test_cases=[TestCasePublicRead.model_validate(tc) for tc in public_cases],
    )


def create_problem(
    db: Session, *, payload: ProblemCreate, actor: User, ip_address: str | None
) -> Problem:
    """Create a draft coding problem after checking Admin global limits."""
    _enforce_platform_limits(
        db,
        time_limit_ms=payload.time_limit_ms,
        memory_limit_kb=payload.memory_limit_kb,
        ref_lang=payload.reference_solution_lang,
    )
    problem = Problem(
        title=payload.title.strip(),
        slug=_unique_slug(db, payload.title),
        statement_md=payload.statement_md,
        input_format=payload.input_format,
        output_format=payload.output_format,
        constraints=payload.constraints,
        difficulty=payload.difficulty,
        tags=payload.tags,
        time_limit_ms=payload.time_limit_ms,
        memory_limit_kb=payload.memory_limit_kb,
        max_marks=payload.max_marks,
        comparison_mode=payload.comparison_mode,
        float_epsilon=payload.float_epsilon,
        stop_on_first_fail=payload.stop_on_first_fail,
        count_public_in_score=payload.count_public_in_score,
        ai_weight_pct=payload.ai_weight_pct,
        marking_notes=payload.marking_notes,
        reference_solution_code=payload.reference_solution_code,
        reference_solution_lang=payload.reference_solution_lang,
        reference_verified=False,
        status=ProblemStatus.DRAFT,
        author_id=actor.id,
    )
    db.add(problem)
    db.flush()

    if payload.starter_codes:
        _upsert_starter_codes(db, problem, payload.starter_codes)

    record_audit(
        db,
        "problem.created",
        actor_id=actor.id,
        target_type="problem",
        target_id=problem.id,
        metadata={"title": problem.title, "slug": problem.slug},
        ip_address=ip_address,
    )
    db.commit()
    return get_problem_staff(db, problem.id)


def update_problem(
    db: Session,
    *,
    problem_id: str,
    payload: ProblemUpdate,
    actor: User,
    ip_address: str | None,
) -> Problem:
    """Update problem metadata, starter codes, or reference solution."""
    problem = get_problem_staff(db, problem_id)
    new_time = payload.time_limit_ms if payload.time_limit_ms is not None else problem.time_limit_ms
    new_mem = (
        payload.memory_limit_kb if payload.memory_limit_kb is not None else problem.memory_limit_kb
    )
    new_ref_lang = (
        payload.reference_solution_lang
        if payload.reference_solution_lang is not None
        else problem.reference_solution_lang
    )
    _enforce_platform_limits(
        db, time_limit_ms=new_time, memory_limit_kb=new_mem, ref_lang=new_ref_lang
    )

    invalidate_verification = False
    updates = payload.model_dump(exclude_unset=True, exclude={"starter_codes"})
    for field, value in updates.items():
        if field in {
            "time_limit_ms",
            "memory_limit_kb",
            "comparison_mode",
            "float_epsilon",
            "reference_solution_code",
            "reference_solution_lang",
        }:
            if getattr(problem, field) != value:
                invalidate_verification = True
        setattr(problem, field, value.strip() if field == "title" and value else value)

    if invalidate_verification:
        problem.reference_verified = False

    if payload.starter_codes is not None:
        _upsert_starter_codes(db, problem, payload.starter_codes)

    record_audit(
        db,
        "problem.updated",
        actor_id=actor.id,
        target_type="problem",
        target_id=problem.id,
        metadata={"fields": sorted(updates.keys()), "verification_reset": invalidate_verification},
        ip_address=ip_address,
    )
    db.commit()
    return get_problem_staff(db, problem.id)


def clone_problem(
    db: Session, *, problem_id: str, actor: User, ip_address: str | None
) -> Problem:
    """Clone an existing problem (with starter codes & test cases) into a new draft."""
    src = get_problem_staff(db, problem_id)
    copy_title = f"{src.title} (Copy)"
    cloned = Problem(
        title=copy_title[:200],
        slug=_unique_slug(db, copy_title),
        statement_md=src.statement_md,
        input_format=src.input_format,
        output_format=src.output_format,
        constraints=src.constraints,
        difficulty=src.difficulty,
        tags=list(src.tags or []),
        time_limit_ms=src.time_limit_ms,
        memory_limit_kb=src.memory_limit_kb,
        max_marks=src.max_marks,
        comparison_mode=src.comparison_mode,
        float_epsilon=src.float_epsilon,
        stop_on_first_fail=src.stop_on_first_fail,
        count_public_in_score=src.count_public_in_score,
        ai_weight_pct=src.ai_weight_pct,
        marking_notes=src.marking_notes,
        reference_solution_code=src.reference_solution_code,
        reference_solution_lang=src.reference_solution_lang,
        reference_verified=False,
        status=ProblemStatus.DRAFT,
        author_id=actor.id,
    )
    db.add(cloned)
    db.flush()

    for sc in src.starter_codes:
        db.add(ProblemStarterCode(problem_id=cloned.id, language=sc.language, code=sc.code))
    for tc in src.test_cases:
        db.add(
            TestCase(
                problem_id=cloned.id,
                is_public=tc.is_public,
                input_data=tc.input_data,
                expected_output=tc.expected_output,
                weight=tc.weight,
                order_index=tc.order_index,
            )
        )

    record_audit(
        db,
        "problem.cloned",
        actor_id=actor.id,
        target_type="problem",
        target_id=cloned.id,
        metadata={"source_problem_id": src.id},
        ip_address=ip_address,
    )
    db.commit()
    return get_problem_staff(db, cloned.id)


def publish_problem(
    db: Session, *, problem_id: str, actor: User, ip_address: str | None
) -> Problem:
    """Validate publish readiness and enforce FR-PROB-08 reference verification gate."""
    problem = get_problem_staff(db, problem_id)
    pub_count = sum(1 for tc in problem.test_cases if tc.is_public)
    hid_count = sum(1 for tc in problem.test_cases if not tc.is_public)

    issues: list[str] = []
    if not problem.statement_md.strip():
        issues.append("Problem statement (Markdown) is required.")
    if pub_count < MIN_PUBLIC_TESTS_TO_PUBLISH:
        issues.append(
            f"At least {MIN_PUBLIC_TESTS_TO_PUBLISH} public test cases required "
            f"(found {pub_count})."
        )
    if hid_count < MIN_HIDDEN_TESTS_TO_PUBLISH:
        issues.append(
            f"At least {MIN_HIDDEN_TESTS_TO_PUBLISH} hidden test cases required "
            f"(found {hid_count})."
        )
    if not problem.reference_solution_code.strip():
        issues.append("A reference solution is required before publishing.")

    if issues:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Problem not ready to publish: " + " ".join(issues),
        )

    if not problem.reference_verified:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=(
                "Reference solution has not been verified against all test cases yet. "
                "The sandboxed runner verification gate (FR-PROB-08) is wired in Phase 3."
            ),
        )

    problem.status = ProblemStatus.PUBLISHED
    record_audit(
        db,
        "problem.published",
        actor_id=actor.id,
        target_type="problem",
        target_id=problem.id,
        ip_address=ip_address,
    )
    db.commit()
    return get_problem_staff(db, problem.id)


def archive_problem(
    db: Session, *, problem_id: str, actor: User, ip_address: str | None
) -> Problem:
    """Archive a problem while preserving historical records."""
    problem = get_problem_staff(db, problem_id)
    problem.status = ProblemStatus.ARCHIVED
    record_audit(
        db,
        "problem.archived",
        actor_id=actor.id,
        target_type="problem",
        target_id=problem.id,
        ip_address=ip_address,
    )
    db.commit()
    return get_problem_staff(db, problem.id)


def delete_problem(
    db: Session, *, problem_id: str, actor: User, ip_address: str | None
) -> None:
    """Delete a draft problem; published/archived problems must remain archived."""
    problem = get_problem_staff(db, problem_id)
    if problem.status != ProblemStatus.DRAFT:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Only draft problems can be deleted. Archive published problems instead.",
        )
    db.delete(problem)
    record_audit(
        db,
        "problem.deleted",
        actor_id=actor.id,
        target_type="problem",
        target_id=problem_id,
        ip_address=ip_address,
    )
    db.commit()


def _next_order_index(db: Session, problem_id: str) -> int:
    current = db.scalar(
        select(func.max(TestCase.order_index)).where(TestCase.problem_id == problem_id)
    )
    return 0 if current is None else int(current) + 1


def add_test_case(
    db: Session,
    *,
    problem_id: str,
    payload: TestCaseCreate,
    actor: User,
    ip_address: str | None,
) -> TestCase:
    """Add a single public or hidden test case and reset reference verification."""
    problem = get_problem_staff(db, problem_id)
    order_idx = (
        payload.order_index
        if payload.order_index is not None
        else _next_order_index(db, problem.id)
    )
    case = TestCase(
        problem_id=problem.id,
        is_public=payload.is_public,
        input_data=payload.input_data,
        expected_output=payload.expected_output,
        weight=payload.weight,
        order_index=order_idx,
    )
    db.add(case)
    problem.reference_verified = False
    record_audit(
        db,
        "problem.test_case_added",
        actor_id=actor.id,
        target_type="problem",
        target_id=problem.id,
        metadata={"is_public": payload.is_public},
        ip_address=ip_address,
    )
    db.commit()
    db.refresh(case)
    return case


def update_test_case(
    db: Session,
    *,
    problem_id: str,
    case_id: str,
    payload: TestCaseUpdate,
    actor: User,
    ip_address: str | None,
) -> TestCase:
    """Update an existing test case and reset reference verification."""
    problem = get_problem_staff(db, problem_id)
    case = db.scalar(
        select(TestCase).where(TestCase.id == case_id, TestCase.problem_id == problem.id)
    )
    if case is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Test case not found.")

    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(case, field, value)
    problem.reference_verified = False
    record_audit(
        db,
        "problem.test_case_updated",
        actor_id=actor.id,
        target_type="test_case",
        target_id=case.id,
        metadata={"problem_id": problem.id},
        ip_address=ip_address,
    )
    db.commit()
    db.refresh(case)
    return case


def delete_test_case(
    db: Session, *, problem_id: str, case_id: str, actor: User, ip_address: str | None
) -> None:
    """Delete a test case and reset reference verification."""
    problem = get_problem_staff(db, problem_id)
    case = db.scalar(
        select(TestCase).where(TestCase.id == case_id, TestCase.problem_id == problem.id)
    )
    if case is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Test case not found.")
    db.delete(case)
    problem.reference_verified = False
    record_audit(
        db,
        "problem.test_case_deleted",
        actor_id=actor.id,
        target_type="test_case",
        target_id=case_id,
        metadata={"problem_id": problem.id},
        ip_address=ip_address,
    )
    db.commit()


def _parse_bool(raw: object, default: bool = False) -> bool:
    if isinstance(raw, bool):
        return raw
    if isinstance(raw, str):
        val = raw.strip().lower()
        if val in {"true", "1", "yes", "public"}:
            return True
        if val in {"false", "0", "no", "hidden", ""}:
            return False
    return default


def _parse_json_cases(raw_bytes: bytes) -> tuple[list[dict[str, object]], list[BulkUploadError]]:
    try:
        data = json.loads(raw_bytes.decode("utf-8-sig"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid JSON file: {exc}",
        ) from exc

    if isinstance(data, dict) and "test_cases" in data:
        data = data["test_cases"]
    if not isinstance(data, list):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="JSON payload must be a list of test case objects (or {\"test_cases\": [...]}).",
        )

    parsed: list[dict[str, object]] = []
    errors: list[BulkUploadError] = []
    for idx, entry in enumerate(data, start=1):
        if (
            not isinstance(entry, dict)
            or "input_data" not in entry
            or "expected_output" not in entry
        ):
            errors.append(
                BulkUploadError(
                    item=f"item #{idx}",
                    reason="Each object must contain 'input_data' and 'expected_output'.",
                )
            )
            continue
        parsed.append(entry)
    return parsed, errors


def _parse_csv_cases(raw_bytes: bytes) -> tuple[list[dict[str, object]], list[BulkUploadError]]:
    try:
        text_data = raw_bytes.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="CSV file must be UTF-8 encoded.",
        ) from exc

    reader = csv.DictReader(io.StringIO(text_data))
    headers = {col.strip().lower() for col in (reader.fieldnames or []) if col}
    if not {"input_data", "expected_output"}.issubset(headers):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="CSV header must include 'input_data' and 'expected_output' columns.",
        )

    parsed: list[dict[str, object]] = []
    errors: list[BulkUploadError] = []
    for line_no, raw_row in enumerate(reader, start=2):
        row = {(k or "").strip().lower(): (v if v is not None else "") for k, v in raw_row.items()}
        parsed.append(
            {
                "input_data": row.get("input_data", ""),
                "expected_output": row.get("expected_output", ""),
                "is_public": row.get("is_public", "false"),
                "weight": row.get("weight", "1.0"),
            }
        )
        if not row.get("expected_output", "").strip():
            errors.append(
                BulkUploadError(item=f"line {line_no}", reason="Warning: empty expected_output.")
            )
    return parsed, [e for e in errors if not e.reason.startswith("Warning:")]


def _is_safe_zip_member(name: str) -> bool:
    if name.startswith("/") or name.startswith("\\") or "\\" in name:
        return False
    parts = PurePosixPath(name).parts
    return ".." not in parts


def _parse_zip_cases(raw_bytes: bytes) -> tuple[list[dict[str, object]], list[BulkUploadError]]:
    try:
        zf = zipfile.ZipFile(io.BytesIO(raw_bytes))
    except zipfile.BadZipFile as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid or corrupted ZIP archive."
        ) from exc

    with zf:
        infos = [info for info in zf.infolist() if not info.is_dir()]
        if len(infos) > MAX_ZIP_FILES:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"ZIP archive contains too many files (max {MAX_ZIP_FILES}).",
            )

        total_size = sum(info.file_size for info in infos)
        if total_size > MAX_ZIP_UNCOMPRESSED_BYTES:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="ZIP uncompressed content exceeds 10 MB limit.",
            )

        inputs: dict[str, bytes] = {}
        outputs: dict[str, bytes] = {}
        errors: list[BulkUploadError] = []

        for info in infos:
            if not _is_safe_zip_member(info.filename):
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"Unsafe path detected inside ZIP archive: {info.filename}",
                )
            posix = PurePosixPath(info.filename)
            if posix.name.lower() == "tests.json":
                return _parse_json_cases(zf.read(info))
            if posix.name.lower() == "tests.csv":
                return _parse_csv_cases(zf.read(info))

            stem = str(posix.with_suffix(""))
            suffix = posix.suffix.lower()
            if suffix == ".in":
                inputs[stem] = zf.read(info)
            elif suffix in {".out", ".ans"}:
                outputs[stem] = zf.read(info)

        parsed: list[dict[str, object]] = []
        for stem in sorted(inputs.keys()):
            if stem not in outputs:
                errors.append(
                    BulkUploadError(item=f"{stem}.in", reason="Missing matching .out or .ans file.")
                )
                continue
            try:
                in_text = inputs[stem].decode("utf-8")
                out_text = outputs[stem].decode("utf-8")
            except UnicodeDecodeError:
                errors.append(BulkUploadError(item=stem, reason="Files must be UTF-8 text."))
                continue
            is_public = "public" in stem.lower() or "sample" in stem.lower()
            parsed.append(
                {
                    "input_data": in_text,
                    "expected_output": out_text,
                    "is_public": is_public,
                    "weight": 1.0,
                }
            )
        return parsed, errors


def bulk_upload_test_cases(
    db: Session,
    *,
    problem_id: str,
    filename: str,
    raw_bytes: bytes,
    actor: User,
    ip_address: str | None,
) -> BulkUploadResult:
    """Import multiple test cases from JSON, CSV, or ZIP archive safely (FR-PROB-07)."""
    if len(raw_bytes) > MAX_UPLOAD_BYTES:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Uploaded file exceeds 5 MB limit.",
        )

    problem = get_problem_staff(db, problem_id)
    lower_name = (filename or "").lower()
    if lower_name.endswith(".json"):
        entries, errors = _parse_json_cases(raw_bytes)
    elif lower_name.endswith(".csv"):
        entries, errors = _parse_csv_cases(raw_bytes)
    elif lower_name.endswith(".zip"):
        entries, errors = _parse_zip_cases(raw_bytes)
    else:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Unsupported file format. Upload a .json, .csv, or .zip file.",
        )

    next_idx = _next_order_index(db, problem.id)
    created_count = 0
    skipped_count = len(errors)

    for idx, entry in enumerate(entries, start=1):
        try:
            weight = float(entry.get("weight", 1.0))
            if weight <= 0 or weight > 1000:
                raise ValueError("weight must be between 0 and 1000")
        except (TypeError, ValueError) as exc:
            errors.append(BulkUploadError(item=f"entry #{idx}", reason=f"Invalid weight: {exc}"))
            skipped_count += 1
            continue

        db.add(
            TestCase(
                problem_id=problem.id,
                is_public=_parse_bool(entry.get("is_public"), default=False),
                input_data=str(entry.get("input_data", "")),
                expected_output=str(entry.get("expected_output", "")),
                weight=weight,
                order_index=next_idx,
            )
        )
        next_idx += 1
        created_count += 1

    if created_count > 0:
        problem.reference_verified = False

    record_audit(
        db,
        "problem.test_cases_bulk_uploaded",
        actor_id=actor.id,
        target_type="problem",
        target_id=problem.id,
        metadata={
            "filename": filename,
            "created_count": created_count,
            "skipped_count": skipped_count,
        },
        ip_address=ip_address,
    )
    db.commit()
    return BulkUploadResult(
        created_count=created_count, skipped_count=skipped_count, errors=errors
    )
