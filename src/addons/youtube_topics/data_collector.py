"""Overmind DB 데이터 수집 — YouTube 주제 추천용 컨텍스트 수집."""

from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Any

log = logging.getLogger(__name__)

# Overmind 프로젝트 루트 (데이터 소스)
_OVERMIND_ROOT = Path("/Volumes/Core/Vault/\U0001f4bb Projects/Project Overmind")
_DB_DIR = _OVERMIND_ROOT / "db"


def _load_json(path: Path) -> Any:
    """JSON 파일 로드 (에러 시 빈 dict)."""
    if not path.exists():
        log.warning("파일 없음: %s", path)
        return {}
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except Exception as e:
        log.error("JSON 로드 실패 (%s): %s", path.name, e)
        return {}


def _load_jsonl(path: Path, max_lines: int = 50) -> list[dict]:
    """JSONL 파일 로드 (최근 N줄)."""
    if not path.exists():
        log.warning("파일 없음: %s", path)
        return []
    try:
        lines = path.read_text(encoding="utf-8").strip().splitlines()
        result = []
        for line in lines[-max_lines:]:
            try:
                result.append(json.loads(line))
            except json.JSONDecodeError:
                continue
        return result
    except Exception as e:
        log.error("JSONL 로드 실패 (%s): %s", path.name, e)
        return []


def collect_overmind_context() -> dict[str, Any]:
    """Overmind DB에서 주제 추천에 필요한 컨텍스트 수집.

    Returns:
        dict with keys:
            - layer_reports: 레이어 리포트 (macro, equity, kr_equity 등)
            - thesis_candidates: 현재 테시스 후보
            - thesis_history: 과거 테시스 (최근)
            - macro_report: 거시경제 리포트
            - macro_context: 거시경제 컨텍스트
            - consensus: 컨센서스 DB
            - sector_rotation: 섹터 로테이션
    """
    ctx = {}

    # 1. 레이어 리포트 (가장 중요)
    layer_reports = _load_json(_DB_DIR / "layer_reports_latest.json")
    ctx["layer_reports"] = layer_reports

    # 2. 테시스
    ctx["thesis_candidates"] = _load_json(_DB_DIR / "thesis_candidates.json")
    ctx["thesis_history"] = _load_json(_DB_DIR / "thesis_history.json")

    # 3. 거시경제
    ctx["macro_report"] = _load_json(_DB_DIR / "macro_report_latest.json")
    ctx["macro_context"] = _load_json(_DB_DIR / "macro_context.json")

    # 4. 컨센서스
    ctx["consensus"] = _load_jsonl(_DB_DIR / "consensus_db.jsonl", max_lines=30)

    # 5. 섹터 로테이션
    ctx["sector_rotation"] = _load_json(_DB_DIR / "sector_rotation_cache.json")

    log.info("Overmind 컨텍스트 수집 완료")
    return ctx


def summarize_context(ctx: dict[str, Any]) -> str:
    """수집된 컨텍스트를 LLM 프롬프트용으로 요약.

    토큰 절약을 위해 핵심 정보만 추출.
    """
    parts = []

    # 매크로 요약
    macro = ctx.get("macro_report", {})
    if macro:
        parts.append(f"""[매크로]
신호: {macro.get('signal', 'N/A')} | VIX: {macro.get('vix', 'N/A')} | 레짐: {macro.get('regime', 'N/A')}
사이클: {macro.get('cycle_phase', 'N/A')} | 로테이션: {macro.get('rotation_signal', 'N/A')}
신용스프레드 HY: {macro.get('credit_spread_hy', 'N/A')} | IG: {macro.get('credit_spread_ig', 'N/A')}""")

    # 섹터 로테이션
    sr = ctx.get("sector_rotation", {})
    if sr:
        leaders = sr.get("leaders", [])[:3]
        kr_leaders = sr.get("kr_leaders", [])[:3]
        leader_str = ", ".join(f"{l['name']}({l['etf']} +{l.get('return_1m',0)*100:.1f}%)" for l in leaders)
        kr_str = ", ".join(f"{l['name']}(+{l.get('return_1m',0)*100:.1f}%)" for l in kr_leaders)
        parts.append(f"[섹터 로테이션]\nUS 리더: {leader_str}\nKR 리더: {kr_str}\n사이클: {sr.get('cycle_phase', 'N/A')}")

    # 레이어 리포트 핵심 (equity 섹터에서 추천 종목 추출)
    lr = ctx.get("layer_reports", {})

    # 미국 주식 - 키워드로 핵심 추출
    equity = lr.get("equity", "")
    if equity:
        # TOP 8 + 테마 분석 부분만 추출
        top_section = ""
        theme_section = ""
        for section_marker, storage in [("전체 TOP 8", "top_section"), ("시장 테마 분석", "theme_section")]:
            idx = equity.find(section_marker)
            if idx >= 0:
                end_idx = equity.find("*—", idx)
                chunk = equity[idx:end_idx] if end_idx > idx else equity[idx:idx+2000]
                if storage == "top_section":
                    top_section = chunk[:1500]
                else:
                    theme_section = chunk[:2000]

        if top_section:
            parts.append(f"[미국주식 TOP]\n{top_section}")
        if theme_section:
            parts.append(f"[시장 테마]\n{theme_section}")

    # 국내 주식
    kr_eq = lr.get("kr_equity", "")
    if kr_eq:
        # 핵심 부분만
        parts.append(f"[국내주식]\n{kr_eq[:1500]}")

    # 테시스 히스토리
    th = ctx.get("thesis_history", [])
    if isinstance(th, list) and th:
        recent = th[:5]
        thesis_str = "\n".join(
            f"- {t.get('ticker','?')} ({t.get('type','?')}): {t.get('status','?')} "
            f"수익률 {t.get('realized_return',0):.1f}%"
            for t in recent
        )
        parts.append(f"[테시스 히스토리]\n{thesis_str}")

    # 컨센서스
    cons = ctx.get("consensus", [])
    if cons:
        unique_assets = set()
        cons_items = []
        for c in cons:
            asset = c.get("asset", "")
            if asset not in unique_assets:
                unique_assets.add(asset)
                cons_items.append(f"- {asset}: 목표 {c.get('forecast', '?')} ({c.get('confidence', '?')}) - {c.get('source', '?')}")
        if cons_items:
            parts.append(f"[컨센서스]\n" + "\n".join(cons_items[:10]))

    return "\n\n".join(parts)
