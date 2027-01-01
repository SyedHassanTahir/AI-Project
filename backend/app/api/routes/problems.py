"""Problem Bank and Test Case API routes with strict RBAC & hidden-test isolation."""

from fastapi import APIRouter, Depends, File, Query, Request, UploadFile, status
from sqlalchemy.orm import Session

from app.core.deps import (
    get_client_ip,
    get_current_user,
    get_llm_client,
    get_runner_client,
    require_staff,
    verify_csrf,
)
from app.db.session import get_db
from app.models.problem import ProblemDifficulty, ProblemStatus
from app.models.user import User
from app.schemas.auth import MessageResponse
from app.schemas.problem import (
    BulkUploadResult,
    ProblemCreate,
    ProblemStaffRead,
    ProblemStaffSummary,
    ProblemStudentRead,
    ProblemStudentSummary,
    ProblemUpdate,
    TestCaseCreate,
    TestCaseStaffRead,
    TestCaseUpdate,
)
from app.services import ai_service, execution, problem_service
from app.services.ai_service import LLMClient
from app.services.execution import RunnerClient

router = APIRouter(prefix="/api/v1/problems", tags=["problems"])


# --- Student-safe endpoints (NEVER return hidden tests, marking notes, or ref solutions) ---


@router.get("/student/catalog", response_model=list[ProblemStudentSummary])
def student_problem_catalog(
    difficulty: ProblemDifficulty | None = Query(default=None),
    search: str | None = Query(default=None),
    _user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[ProblemStudentSummary]:
    """List published problems for students (zero hidden test data)."""
    problems = problem_service.list_published_problems_student(
        db, difficulty=difficulty, search=search
    )
    return [ProblemStudentSummary.model_validate(p) for p in problems]


@router.get("/student/{problem_id}", response_model=ProblemStudentRead)
def student_problem_detail(
    problem_id: str,
    _user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ProblemStudentRead:
    """Return a published problem with public examples ONLY (FR-PROB-03)."""
    return problem_service.get_problem_student(db, problem_id)


# --- Teacher / Admin staff endpoints ---


@router.get("", response_model=list[ProblemStaffSummary])
def list_problems(
    status_filter: ProblemStatus | None = Query(default=None, alias="status"),
    difficulty: ProblemDifficulty | None = Query(default=None),
    tag: str | None = Query(default=None),
    search: str | None = Query(default=None),
    _staff: User = Depends(require_staff),
    db: Session = Depends(get_db),
) -> list[ProblemStaffSummary]:
    """List all problems in the Question Bank (Teacher/Admin only)."""
    return problem_service.list_problems_staff(
        db,
        problem_status=status_filter,
        difficulty=difficulty,
        tag=tag,
        search=search,
    )


@router.post("", response_model=ProblemStaffRead, status_code=status.HTTP_201_CREATED)
def create_problem(
    payload: ProblemCreate,
    request: Request,
    staff: User = Depends(require_staff),
    _csrf: object = Depends(verify_csrf),
    db: Session = Depends(get_db),
) -> ProblemStaffRead:
    """Create a new draft coding problem (Teacher/Admin only)."""
    problem = problem_service.create_problem(
        db, payload=payload, actor=staff, ip_address=get_client_ip(request)
    )
    return ProblemStaffRead.model_validate(problem)


@router.get("/{problem_id}", response_model=ProblemStaffRead)
def get_problem(
    problem_id: str,
    _staff: User = Depends(require_staff),
    db: Session = Depends(get_db),
) -> ProblemStaffRead:
    """Get full problem details including hidden tests & reference solution (Teacher/Admin only)."""
    problem = problem_service.get_problem_staff(db, problem_id)
    return ProblemStaffRead.model_validate(problem)


@router.patch("/{problem_id}", response_model=ProblemStaffRead)
def update_problem(
    problem_id: str,
    payload: ProblemUpdate,
    request: Request,
    staff: User = Depends(require_staff),
    _csrf: object = Depends(verify_csrf),
    db: Session = Depends(get_db),
) -> ProblemStaffRead:
    """Edit problem fields, starter code, or reference solution (Teacher/Admin only)."""
    problem = problem_service.update_problem(
        db,
        problem_id=problem_id,
        payload=payload,
        actor=staff,
        ip_address=get_client_ip(request),
    )
    return ProblemStaffRead.model_validate(problem)


@router.delete("/{problem_id}", response_model=MessageResponse)
def delete_problem(
    problem_id: str,
    request: Request,
    staff: User = Depends(require_staff),
    _csrf: object = Depends(verify_csrf),
    db: Session = Depends(get_db),
) -> MessageResponse:
    """Delete a draft problem (Teacher/Admin only)."""
    problem_service.delete_problem(
        db, problem_id=problem_id, actor=staff, ip_address=get_client_ip(request)
    )
    return MessageResponse(message="Draft problem deleted.")


@router.post(
    "/{problem_id}/clone", response_model=ProblemStaffRead, status_code=status.HTTP_201_CREATED
)
def clone_problem(
    problem_id: str,
    request: Request,
    staff: User = Depends(require_staff),
    _csrf: object = Depends(verify_csrf),
    db: Session = Depends(get_db),
) -> ProblemStaffRead:
    """Clone a problem into a new reusable draft (FR-PROB-09)."""
    problem = problem_service.clone_problem(
        db, problem_id=problem_id, actor=staff, ip_address=get_client_ip(request)
    )
    return ProblemStaffRead.model_validate(problem)


@router.post("/{problem_id}/verify-reference")
def verify_reference(
    problem_id: str,
    request: Request,
    staff: User = Depends(require_staff),
    _csrf: object = Depends(verify_csrf),
    db: Session = Depends(get_db),
    runner_client: RunnerClient = Depends(get_runner_client),
) -> dict[str, object]:
    """Execute reference solution against ALL test cases (FR-PROB-08)."""
    problem = problem_service.get_problem_staff(db, problem_id)
    return execution.verify_reference_solution(
        db,
        problem=problem,
        runner_client=runner_client,
        actor=staff,
        ip_address=get_client_ip(request),
    )


@router.post("/{problem_id}/ai-test-assistant/propose")
def propose_ai_test_cases(
    problem_id: str,
    count: int = Query(default=3, ge=1, le=10),
    _staff: User = Depends(require_staff),
    _csrf: object = Depends(verify_csrf),
    db: Session = Depends(get_db),
    llm_client: LLMClient = Depends(get_llm_client),
    runner_client: RunnerClient = Depends(get_runner_client),
) -> dict[str, object]:
    """Propose candidate edge-case inputs; expected outputs come from reference solution."""
    problem = problem_service.get_problem_staff(db, problem_id)
    if not problem.reference_solution_code.strip():
        from fastapi import HTTPException

        raise HTTPException(
            status_code=400,
            detail="Add a reference solution before using the AI Test Case Assistant.",
        )
    proposals = ai_service.propose_edge_case_tests(
        problem=problem,
        llm_client=llm_client,
        runner_client=runner_client,
        requested_count=count,
    )
    return {"proposed_cases": proposals}


@router.post("/{problem_id}/publish", response_model=ProblemStaffRead)
def publish_problem(
    problem_id: str,
    request: Request,
    staff: User = Depends(require_staff),
    _csrf: object = Depends(verify_csrf),
    db: Session = Depends(get_db),
) -> ProblemStaffRead:
    """Publish a problem after checking counts & FR-PROB-08 reference verification."""
    problem = problem_service.publish_problem(
        db, problem_id=problem_id, actor=staff, ip_address=get_client_ip(request)
    )
    return ProblemStaffRead.model_validate(problem)


@router.post("/{problem_id}/archive", response_model=ProblemStaffRead)
def archive_problem(
    problem_id: str,
    request: Request,
    staff: User = Depends(require_staff),
    _csrf: object = Depends(verify_csrf),
    db: Session = Depends(get_db),
) -> ProblemStaffRead:
    """Archive a problem (Teacher/Admin only)."""
    problem = problem_service.archive_problem(
        db, problem_id=problem_id, actor=staff, ip_address=get_client_ip(request)
    )
    return ProblemStaffRead.model_validate(problem)


@router.post(
    "/{problem_id}/test-cases",
    response_model=TestCaseStaffRead,
    status_code=status.HTTP_201_CREATED,
)
def add_test_case(
    problem_id: str,
    payload: TestCaseCreate,
    request: Request,
    staff: User = Depends(require_staff),
    _csrf: object = Depends(verify_csrf),
    db: Session = Depends(get_db),
) -> TestCaseStaffRead:
    """Add a single public or hidden test case (Teacher/Admin only)."""
    case = problem_service.add_test_case(
        db,
        problem_id=problem_id,
        payload=payload,
        actor=staff,
        ip_address=get_client_ip(request),
    )
    return TestCaseStaffRead.model_validate(case)


@router.patch("/{problem_id}/test-cases/{case_id}", response_model=TestCaseStaffRead)
def update_test_case(
    problem_id: str,
    case_id: str,
    payload: TestCaseUpdate,
    request: Request,
    staff: User = Depends(require_staff),
    _csrf: object = Depends(verify_csrf),
    db: Session = Depends(get_db),
) -> TestCaseStaffRead:
    """Update a test case (Teacher/Admin only)."""
    case = problem_service.update_test_case(
        db,
        problem_id=problem_id,
        case_id=case_id,
        payload=payload,
        actor=staff,
        ip_address=get_client_ip(request),
    )
    return TestCaseStaffRead.model_validate(case)


@router.delete("/{problem_id}/test-cases/{case_id}", response_model=MessageResponse)
def delete_test_case(
    problem_id: str,
    case_id: str,
    request: Request,
    staff: User = Depends(require_staff),
    _csrf: object = Depends(verify_csrf),
    db: Session = Depends(get_db),
) -> MessageResponse:
    """Delete a test case (Teacher/Admin only)."""
    problem_service.delete_test_case(
        db,
        problem_id=problem_id,
        case_id=case_id,
        actor=staff,
        ip_address=get_client_ip(request),
    )
    return MessageResponse(message="Test case deleted.")


@router.post("/{problem_id}/test-cases/bulk-upload", response_model=BulkUploadResult)
async def bulk_upload_test_cases(
    problem_id: str,
    request: Request,
    file: UploadFile = File(...),
    staff: User = Depends(require_staff),
    _csrf: object = Depends(verify_csrf),
    db: Session = Depends(get_db),
) -> BulkUploadResult:
    """Bulk upload test cases from JSON, CSV, or ZIP (Teacher/Admin only)."""
    raw_bytes = await file.read()
    return problem_service.bulk_upload_test_cases(
        db,
        problem_id=problem_id,
        filename=file.filename or "",
        raw_bytes=raw_bytes,
        actor=staff,
        ip_address=get_client_ip(request),
    )
