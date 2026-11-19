---
tags: [backup]
updated: 2026-11-14
risk: "🟡"
---
# CommandCenter — 백업 체크리스트

> CommandCenter
> 공통 규칙·전체 현황: [[_백업 체크리스트]]

**위험도 🟡** — 원격은 있으나 미커밋/비밀값/데이터 챙길 것이 있다

## 1. 코드
- github `projovermind/proj.commandcenter` — 미커밋 403건

## 2. 비밀값 (git 밖 — 따로 챙길 것)
- 없음

## 3. 데이터 (다시 못 만드는 것)
- 없음

## 4. 실행 환경 (복구할 때 다시 걸어야 하는 것)
- 상시 서비스 없음

## 5. 백업 안 해도 되는 것
- `node_modules/`, `.next/`, `dist/`, `build/`, `venv/`, `__pycache__/` — 다시 설치·빌드
- `._*`, `.DS_Store`

## 백업 전 점검
```bash
cd "/Volumes/Core/Vault/hivemind/💻 Projects/CommandCenter"
git status --short | wc -l          # 0 이 아니면 커밋하거나 .gitignore
git log --oneline @{u}..HEAD        # 비어 있어야 함 (미푸시 없음)
ls -la .env* 2>/dev/null            # 비밀값 → /Volumes/Core/_backups/<프로젝트>/secrets/ 에 사본
```
