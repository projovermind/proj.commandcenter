"""Discord 전송 — YouTube 주제 추천 메시지."""

from __future__ import annotations

import json
import logging
import time
import urllib.request
import urllib.error
from typing import Optional

from .topic_scorer import TopicRecommendation

log = logging.getLogger(__name__)


def _load_bot_token() -> str:
    """Overmind 봇 토큰 로드 (secrets.json)."""
    try:
        import json as _json
        from pathlib import Path
        _overmind_root = Path("/Volumes/Core/Vault/\U0001f4bb Projects/Project Overmind")
        secrets_path = _overmind_root / "src" / "config" / "secrets.json"
        if secrets_path.exists():
            data = _json.loads(secrets_path.read_text(encoding="utf-8"))
            return data.get("overmind_bot_token", "")
    except Exception as e:
        log.warning("봇 토큰 로드 실패: %s", e)
    return ""


def format_message(
    topics: dict[str, list[TopicRecommendation]],
    date_str: str,
) -> str:
    """Discord 메시지 포맷팅."""
    lines = [f"📺 **오늘의 유튜브 주제 추천** ({date_str})\n"]

    # 카테고리 매핑
    category_config = [
        ("hot_theme", "🔥 오늘의 핫 시황 → 수혜종목"),
        ("kr_pick", "🇰🇷 국내 수혜종목 TOP"),
        ("us_pick", "🇺🇸 미국 수혜종목 TOP"),
        ("contrarian", "🔄 역발상"),
    ]

    for cat_key, cat_label in category_config:
        cat_topics = topics.get(cat_key, [])
        if not cat_topics:
            continue

        lines.append(f"\n**{cat_label}**")
        for i, t in enumerate(cat_topics, 1):
            detail = f"G:{t.google_trend} N:{t.naver_suggest}" if hasattr(t, "google_trend") else ""
            lines.append(
                f"{i}. {t.title} ⚔️{t.competition_score} 🔍{t.search_volume_score} `{detail}`"
            )
            if hasattr(t, "beneficiaries") and t.beneficiaries:
                lines.append(f"   → {', '.join(t.beneficiaries)}")

    lines.append("\n> ⚔️ 경쟁률 (높을수록 블루오션) | 🔍 복합검색량 (YT+Google+Naver)")
    lines.append("> G=구글트렌드(0~100) | N=네이버 자동완성수")
    lines.append("> *Powered by Project Overmind*")

    return "\n".join(lines)


def send_to_discord(
    message: str,
    channel_id: str,
    token: Optional[str] = None,
) -> bool:
    """Discord로 메시지 전송."""
    _token = token or _load_bot_token()
    if not _token:
        log.warning("봇 토큰 없음 — Discord 전송 스킵")
        return False

    url = f"https://discord.com/api/v10/channels/{channel_id}/messages"
    headers = {
        "Authorization": f"Bot {_token}",
        "Content-Type": "application/json",
        "User-Agent": "DiscordBot (Overmind-YouTubeTopics, 1.0)",
    }

    # 2000자 제한
    if len(message) > 2000:
        message = message[:1997] + "..."

    payload = json.dumps({"content": message}).encode("utf-8")
    req = urllib.request.Request(url, data=payload, headers=headers, method="POST")

    for attempt in range(3):
        try:
            with urllib.request.urlopen(req, timeout=15) as resp:
                log.info("Discord 전송 성공 (채널=%s)", channel_id)
                return True
        except urllib.error.HTTPError as e:
            if e.code == 429:
                retry_after = float(e.headers.get("Retry-After", "5"))
                log.warning("Discord 429 rate limit — %.1fs 대기 (시도 %d/3)", retry_after, attempt + 1)
                time.sleep(retry_after + 0.5)
                continue
            err_body = e.read()[:300]
            log.error("Discord HTTP 에러: %s — %s", e, err_body)
            return False
        except Exception as e:
            log.error("Discord 전송 실패: %s", e)
            return False

    log.error("Discord 전송 실패 (3회 재시도 후)")
    return False
