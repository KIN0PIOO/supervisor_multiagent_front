"""Supervisor 에이전트 tool 정의.

@tool 함수들은 모듈 레벨에서 직접 정의됩니다.
graph.py에서 init()으로 레지스트리와 콜백을 주입한 뒤
run_data_migration / run_sql_conversion / run_sql_tuning 을 바로 사용합니다.
"""

from langchain_core.tools import tool

# ── 공유 상태 (graph.py의 poll_node가 매 사이클마다 갱신) ────────────────────
_mig_registry: dict = {}
_sql_registry: dict = {}
_tuning_registry: dict = {}

_cb: dict = {}  # 실행 콜백 (init()으로 주입)


def init(
    mig_increment_batch,
    mig_process_job,
    sql_increment_batch,
    sql_process_job,
    tune_process_job,
    logger,
) -> None:
    """graph.py의 build_supervisor_graph()가 호출하여 콜백을 등록한다."""
    _cb["mig_inc"] = mig_increment_batch
    _cb["mig_proc"] = mig_process_job
    _cb["sql_inc"] = sql_increment_batch
    _cb["sql_proc"] = sql_process_job
    _cb["tune_proc"] = tune_process_job
    _cb["logger"] = logger


def get_registries() -> tuple[dict, dict, dict]:
    """poll_node가 레지스트리 참조를 얻어 갱신할 때 사용한다."""
    return _mig_registry, _sql_registry, _tuning_registry


# ── Tool 정의 ─────────────────────────────────────────────────────────────────

@tool
def run_data_migration(map_id: int) -> str:
    """데이터 이관 작업 1건을 실행합니다. map_id로 작업을 지정합니다."""
    job = _mig_registry.get(map_id)
    if job is None:
        return f"ERROR: map_id={map_id} 를 현재 사이클에서 찾을 수 없습니다."
    try:
        _cb["mig_inc"](map_id)
        _cb["mig_proc"](job)
        _cb["logger"].info(f"[DataMigrationTool] map_id={map_id} 완료")
        return f"DataMigration map_id={map_id} 완료"
    except Exception as exc:
        _cb["logger"].error(f"[DataMigrationTool] map_id={map_id} 오류: {exc}")
        return f"ERROR: map_id={map_id} 실패 — {exc}"


@tool
def run_sql_conversion(row_id: str) -> str:
    """SQL 변환 작업 1건을 실행합니다. row_id로 작업을 지정합니다."""
    job = _sql_registry.get(row_id)
    if job is None:
        return f"ERROR: row_id={row_id} 를 현재 사이클에서 찾을 수 없습니다."
    try:
        _cb["sql_inc"](row_id)
        _cb["sql_proc"](job)
        _cb["logger"].info(f"[SqlConversionTool] row_id={row_id} 완료")
        return f"SqlConversion row_id={row_id} 완료"
    except Exception as exc:
        _cb["logger"].error(f"[SqlConversionTool] row_id={row_id} 오류: {exc}")
        return f"ERROR: row_id={row_id} 실패 — {exc}"


@tool
def run_sql_tuning(row_ids: list) -> str:
    """SQL 튜닝 작업을 실행합니다. row_ids 목록으로 대상 작업들을 지정합니다."""
    results = []
    for row_id in row_ids:
        job = _tuning_registry.get(str(row_id))
        if job is None:
            results.append(f"row_id={row_id} 없음")
            continue
        try:
            _cb["sql_inc"](row_id)
            _cb["tune_proc"](job)
            results.append(f"row_id={row_id} 완료")
        except Exception as exc:
            _cb["logger"].error(f"[SqlTuningTool] row_id={row_id} 오류: {exc}")
            results.append(f"row_id={row_id} 실패 — {exc}")
    return "SqlTuning 결과: " + " | ".join(results)
