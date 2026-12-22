# Claude 업데이트 브리핑

Anthropic의 Claude 앱·Claude Code·API 업데이트를 Team 플랜 관점에서 정리하는 사이트입니다.
항목마다 무엇이 바뀌는지, 해설, 할 일을 적습니다. Anthropic의 공식 페이지가 아닙니다.

## 동작 방식

GitHub Actions가 매일 오전 9시(KST)쯤 `scripts/update.py`를 실행합니다.

1. 공식 소스를 읽습니다: [Claude changelog RSS](https://claude.com/changelog/rss.xml),
   [Claude Platform 릴리스 노트](https://platform.claude.com/docs/en/release-notes/overview),
   [Claude Code CHANGELOG](https://github.com/anthropics/claude-code/blob/main/CHANGELOG.md),
   [Anthropic news](https://www.anthropic.com/news).
2. `state/seen.json`에 없는 항목만 골라 Claude API(기본 `claude-opus-5-5`)에 보냅니다.
   새 항목이 없으면 API를 부르지 않고 아무것도 커밋하지 않습니다.
3. Claude가 Team과 관계있는 항목만 `docs/updates.json` 형식으로 정리하고, 나머지는 건너뜁니다.
4. 바뀐 파일을 커밋하고 `docs/`를 GitHub Pages로 배포합니다.

## 설정

- API 키를 저장하지 않습니다. Anthropic Workload Identity Federation으로 GitHub OIDC 토큰을 교환해 인증합니다(워크플로의 `ANTHROPIC_FEDERATION_RULE_ID` 등, 비밀값 아님). 비용은 Team 플랜 월간 API 크레딧을 링크한 Console 조직의 workspace에서 나갑니다.
- 인증만 확인하려면 Actions에서 워크플로를 수동 실행하며 `ping`을 체크합니다.
- 선택: Repository variable 대신 workflow의 `env`에 `BRIEFING_MODEL`, `BRIEFING_MAX_ITEMS`를 넣어 모델과 한 번에 처리할 항목 수를 바꿀 수 있습니다.

## 직접 돌리기

```bash
pip install -r requirements.txt
python scripts/update.py --dry-run   # 새 항목만 보여 주고 아무것도 쓰지 않음
python scripts/update.py             # ANTHROPIC_API_KEY 필요
python scripts/update.py --seed      # 지금 공개된 항목을 모두 '본 것'으로 표시
```

항목을 손으로 고치려면 `docs/updates.json`을 수정해 main에 push하면 바로 배포됩니다.
