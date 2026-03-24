"""YouTube Topics Addon — 유튜브 주제 추천 에드온.

Overmind 데이터 + YouTube 트렌드 기반으로 매일 아침 유튜브 주제를 추천합니다.

사용법:
    python -m addons.youtube_topics.addon
"""

from .addon import run_youtube_topics

__all__ = ["run_youtube_topics"]
