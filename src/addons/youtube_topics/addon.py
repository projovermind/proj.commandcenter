"""YouTube Topics Addon -- 메인 실행 파일.

매일 아침 7시(KST) 실행:
    cd "/Volumes/Core/Vault/hivemind/\U0001f4bb Projects/CommandCenter/src"
    python -m addons.youtube_topics.addon
"""

from __future__ import annotations

import argparse
import logging
import sys
from datetime import datetime
from pathlib import Path

# Ensure CommandCenter/src is on sys.path
_SRC_DIR = str(Path(__file__).resolve().parent.parent.parent)
if _SRC_DIR not in sys.path:
    sys.path.insert(0, _SRC_DIR)

# Initialize utils (adds Overmind src to sys.path)
import utils  # noqa: F401

import yaml

log = logging.getLogger(__name__)

_ADDON_DIR = Path(__file__).resolve().parent
_CONFIG_PATH = _ADDON_DIR / "config.yaml"


def load_config() -> dict:
    """설정 로드."""
    if not _CONFIG_PATH.exists():
        return {}
    with open(_CONFIG_PATH, encoding="utf-8") as f:
        return yaml.safe_load(f) or {}


def run_youtube_topics(
    channel_id: str | None = None,
    dry_run: bool = False,
    skip_youtube: bool = False,
) -> dict:
    """YouTube 주제 추천 파이프라인.

    Args:
        channel_id: Discord 채널 (None → config)
        dry_run: True면 Discord 전송 스킵
        skip_youtube: True면 YouTube 검색 스킵 (기본 스코어 사용)

    Returns:
        실행 결과 dict
    """
    from .data_collector import collect_overmind_context, summarize_context
    from .topic_scorer import generate_topics, score_topics
    from .discord_sender import format_message, send_to_discord

    config = load_config()
    yt_config = config.get("youtube_topics", {})

    _channel_id = channel_id or yt_config.get("discord_channel", "1478998563617902663")
    model = yt_config.get("model", "gpt-4o-mini")
    today = datetime.now().strftime("%Y-%m-%d")

    result = {
        "date": today,
        "topics_generated": 0,
        "youtube_scored": 0,
        "discord_sent": False,
        "errors": [],
    }

    summary = ""
    raw_topics = {}
    scored = {}
    message = ""

    # 1. Overmind 데이터 수집
    try:
        log.info("1단계: Overmind 데이터 수집...")
        ctx = collect_overmind_context()
        summary = summarize_context(ctx)
        log.info("컨텍스트 요약 길이: %d자", len(summary))
    except Exception as e:
        log.error("1단계 실패 (데이터 수집): %s", e, exc_info=True)
        result["errors"].append(f"데이터수집: {e}")

    # 2. LLM으로 주제 생성
    try:
        log.info("2단계: LLM 주제 생성 (model=%s)...", model)
        raw_topics = generate_topics(summary, model=model)
        total_topics = sum(len(v) for v in raw_topics.values() if isinstance(v, list))
        result["topics_generated"] = total_topics
        log.info("주제 생성 완료: %d개", total_topics)
        if total_topics == 0:
            result["errors"].append("LLM이 주제를 생성하지 못함")
    except Exception as e:
        log.error("2단계 실패 (주제 생성): %s", e, exc_info=True)
        result["errors"].append(f"주제생성: {e}")
        raw_topics = {"hot_theme": [], "kr_pick": [], "us_pick": [], "contrarian": []}
        result["topics_generated"] = 0

    # 3. YouTube 스코어링
    try:
        if skip_youtube:
            log.info("3단계: YouTube 스코어링 스킵 (--skip-youtube)")
            from .topic_scorer import TopicRecommendation
            for cat, topic_list in raw_topics.items():
                if not isinstance(topic_list, list):
                    continue
                scored[cat] = [
                    TopicRecommendation(
                        category=cat,
                        title=t.get("title", ""),
                        search_query=t.get("search_query", ""),
                    )
                    for t in topic_list
                ]
        else:
            log.info("3단계: YouTube 스코어링...")
            scored = score_topics(raw_topics, youtube_delay=1.0)
            result["youtube_scored"] = sum(len(v) for v in scored.values())
            log.info("YouTube 스코어링 완료: %d개", result["youtube_scored"])
    except Exception as e:
        log.error("3단계 실패 (YouTube 스코어링): %s", e, exc_info=True)
        result["errors"].append(f"YouTube스코어링: {e}")
        # 스코어링 실패 시 기본 스코어로 진행
        from .topic_scorer import TopicRecommendation
        for cat, topic_list in raw_topics.items():
            if not isinstance(topic_list, list) or cat in scored:
                continue
            scored[cat] = [
                TopicRecommendation(
                    category=cat,
                    title=t.get("title", ""),
                    search_query=t.get("search_query", ""),
                )
                for t in topic_list
            ]

    # 4. 메시지 포맷팅
    try:
        message = format_message(scored, today)
        log.info("메시지 포맷팅 완료 (%d자)", len(message))
    except Exception as e:
        log.error("4단계 실패 (메시지 포맷팅): %s", e, exc_info=True)
        result["errors"].append(f"메시지포맷팅: {e}")

    # 에러 요약 첨부
    if result["errors"]:
        error_note = "\n\n⚠️ **일부 단계 오류 발생**\n" + "\n".join(f"- {e}" for e in result["errors"])
        message = (message + error_note) if message else error_note.strip()

    # 콘솔 출력
    if message:
        print("\n" + "=" * 50)
        print(message)
        print("=" * 50)

    # 5. Discord 전송
    if not dry_run:
        try:
            log.info("5단계: Discord 전송 (채널=%s)...", _channel_id)
            if message:
                sent = send_to_discord(message, _channel_id)
                result["discord_sent"] = sent
                if not sent:
                    result["errors"].append("Discord 전송 실패")
            else:
                # 메시지 생성 완전 실패 시 에러 알림만 전송
                err_msg = (
                    f"⚠️ **YouTube Topics 파이프라인 실패** ({today})\n"
                    + "\n".join(f"- {e}" for e in result["errors"])
                )
                send_to_discord(err_msg, _channel_id)
        except Exception as e:
            log.error("5단계 실패 (Discord 전송): %s", e, exc_info=True)
            result["errors"].append(f"Discord전송: {e}")
    else:
        log.info("DRY RUN — Discord 전송 스킵")

    # 로그 저장
    try:
        _save_log(result, message, scored, yt_config)
    except Exception as e:
        log.error("로그 저장 실패: %s", e)

    return result


def _save_log(result: dict, message: str, scored: dict, config: dict) -> None:
    """실행 결과 로그 저장."""
    log_cfg = config.get("logging", {})
    if not log_cfg.get("save_results", True):
        return

    log_dir = Path(__file__).resolve().parent.parent.parent.parent / log_cfg.get("results_path", "logs/youtube_topics")  # CommandCenter/logs/youtube_topics
    log_dir.mkdir(parents=True, exist_ok=True)

    import json
    log_path = log_dir / f"{result['date']}.json"
    log_data = {
        **result,
        "message": message,
        "topics": {
            cat: [{"title": t.title, "query": t.search_query,
                    "competition": t.competition_score, "volume": t.search_volume_score,
                    "yt_estimated": t.yt_estimated, "google_trend": t.google_trend,
                    "naver_suggest": t.naver_suggest}
                   for t in topics]
            for cat, topics in scored.items()
        },
    }
    try:
        log_path.write_text(json.dumps(log_data, ensure_ascii=False, indent=2), encoding="utf-8")
        log.info("로그 저장: %s", log_path)
    except Exception as e:
        log.warning("로그 저장 실패: %s", e)


def main():
    """CLI 진입점."""
    parser = argparse.ArgumentParser(description="유튜브 주제 추천 에드온")
    parser.add_argument("--dry-run", action="store_true", help="Discord 전송 스킵")
    parser.add_argument("--skip-youtube", action="store_true", help="YouTube 검색 스킵")
    parser.add_argument("--channel", type=str, help="Discord 채널 ID 오버라이드")
    parser.add_argument("--verbose", "-v", action="store_true", help="상세 로깅")
    args = parser.parse_args()

    level = logging.DEBUG if args.verbose else logging.INFO
    logging.basicConfig(
        level=level,
        format="%(asctime)s [%(levelname)s] %(name)s — %(message)s",
    )

    result = run_youtube_topics(
        channel_id=args.channel,
        dry_run=args.dry_run,
        skip_youtube=args.skip_youtube,
    )

    print(f"\n=== 실행 결과 ===")
    print(f"날짜: {result['date']}")
    print(f"주제 생성: {result['topics_generated']}개")
    print(f"YouTube 스코어: {result['youtube_scored']}개")
    print(f"Discord 전송: {'✅' if result['discord_sent'] else '❌ 스킵/실패'}")
    if result["errors"]:
        print(f"오류: {result['errors']}")

    return 0 if not result["errors"] else 1


if __name__ == "__main__":
    sys.exit(main())
