"""
Script Generator - 데이터 수집 믹스인

오버마인드 프로젝트의 종목 데이터 및 거시경제 컨텍스트를 수집하는 메서드를 제공합니다.
"""

import json
import logging
from pathlib import Path

log = logging.getLogger(__name__)


class ScriptDataMixin:
    """종목/매크로 데이터 수집 및 포맷팅 메서드 모음.

    ScriptGenerator에 믹스인으로 사용됩니다.
    self.project_root (Path)가 설정되어 있어야 합니다.
    """

    def _collect_stock_data(self, ticker: str) -> str:
        """price_cache에서 종목 실제 데이터를 로드하여 프롬프트용 텍스트로 반환."""
        cache_path = self.project_root / "db" / "price_cache" / f"{ticker}.json"
        if not cache_path.exists():
            # 티커에 .KS 등 접미사 시도
            for suffix in [".KS", ".KQ"]:
                alt = self.project_root / "db" / "price_cache" / f"{ticker}{suffix}.json"
                if alt.exists():
                    cache_path = alt
                    break

        if not cache_path.exists():
            log.warning("종목 캐시 없음: %s", ticker)
            return ""

        try:
            with open(cache_path, encoding="utf-8") as f:
                data = json.load(f)
        except Exception as e:
            log.error("종목 캐시 로드 실패 (%s): %s", ticker, e)
            return ""

        p = data.get("profile", {})
        fin = data.get("financials", {})
        derived = fin.get("derived", {})

        # 서사에 필요한 핵심 데이터만 선별 (6~7개)
        parts = [f"[종목 데이터: {p.get('name', ticker)} ({p.get('ticker', ticker)})]"]

        # 현재가 + 시가총액 (규모감 전달용)
        parts.append(f"현재가: ${p.get('price', 'N/A')} | 시가총액: ${self._fmt_large(p.get('market_cap'))}")

        # Forward PER (미래 실적 전망)
        fwd_pe = p.get('forward_pe')
        if fwd_pe:
            parts.append(f"Forward PER: {fwd_pe}")

        # 최근 20일 모멘텀 (추세)
        mom = p.get('momentum_20d')
        if mom:
            parts.append(f"최근 20일 수익률: {mom}%")

        # 배당 (있으면 한 줄)
        if p.get("dividend_yield"):
            parts.append(f"배당수익률: {p['dividend_yield']}%")

        # 영업이익률 (수익성)
        om = derived.get('operating_margin')
        if om is not None:
            parts.append(f"영업이익률: {self._fmt_pct(om)}")

        # 애널리스트 컨센서스 (한 줄)
        rec = p.get('recommendation_key')
        target = p.get('target_mean_price')
        if rec and target:
            parts.append(f"애널리스트: {rec} (목표가 ${target})")

        return "\n".join(parts)

    def _collect_macro_context(self) -> str:
        """오버마인드 거시경제 + 섹터 컨텍스트를 수집하여 프롬프트용 텍스트로 반환."""
        try:
            from addons.youtube_topics.data_collector import (
                collect_overmind_context,
                summarize_context,
            )
            ctx = collect_overmind_context()
            return summarize_context(ctx)
        except Exception as e:
            log.warning("매크로 컨텍스트 수집 실패: %s", e)
            return ""

    @staticmethod
    def _fmt_large(value) -> str:
        """큰 숫자를 읽기 쉽게 포맷 (예: 155446099968 -> '155.4B')."""
        if not value or not isinstance(value, (int, float)):
            return "N/A"
        if abs(value) >= 1e12:
            return f"{value / 1e12:.1f}T"
        if abs(value) >= 1e9:
            return f"{value / 1e9:.1f}B"
        if abs(value) >= 1e6:
            return f"{value / 1e6:.0f}M"
        return str(value)

    @staticmethod
    def _fmt_pct(value) -> str:
        """비율을 퍼센트로 포맷 (예: 0.091 -> '9.1%')."""
        if value is None:
            return "N/A"
        if isinstance(value, (int, float)):
            if abs(value) < 1:
                return f"{value * 100:.1f}%"
            return f"{value:.1f}%"
        return str(value)
