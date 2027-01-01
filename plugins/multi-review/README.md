# multi-review

현재 세션의 환경에 맞는 방법으로 여러 모델을 호출하여 같은 변경 사항을 리뷰하고, 그 결과를 검증하여 합치는 플러그인입니다. herdr가 없는 환경에서도 사용할 수 있습니다.

[전체 스킬 목록으로 돌아가기](../../README.md)

## 포함된 스킬

| 스킬 | 설명 |
| --- | --- |
| `multi-review` | 리뷰어마다 터미널, headless, 서브에이전트 중 사용할 수 있는 방법을 골라 실행하고, 발견한 문제를 검증한 뒤 심각도별로 정리합니다. |
| `setup-multi-review` | 리뷰어를 정하고 현재 환경에서 쓸 수 있는 호출 방법을 셀프 테스트하여, 통과한 방법만 저장합니다. |

## 설치

### Claude Code

```
/plugin marketplace add Potato-Y/potato-skill
/plugin install multi-review@potato-skill
```

플러그인 스킬은 네임스페이스가 붙기 때문에 `/multi-review:multi-review`, `/multi-review:setup-multi-review`로 실행합니다.

### Grok Build

```
grok plugin marketplace add Potato-Y/potato-skill
grok plugin install multi-review@potato-skill --trust
```

Grok Build는 Claude Code와 같은 `.claude-plugin/` 파일을 읽습니다.

### Codex

```
codex plugin marketplace add Potato-Y/potato-skill
```

마켓플레이스를 추가한 뒤 ChatGPT 데스크톱 앱에서 플러그인을 설치하거나, `.codex/config.toml`에 다음 내용을 추가하여 활성화합니다.

```toml
[plugins."multi-review@potato-skill"]
enabled = true
```

### Antigravity CLI

```
agy plugin install https://github.com/Potato-Y/potato-skill/tree/main/plugins/multi-review
```

`multi-review@potato-skill`처럼 마켓플레이스 이름을 붙이는 형식은 지원하지 않습니다. 설치 결과는 `agy plugin list`로 확인합니다.

## 사용 전 준비

- multi-review는 실행할 때 현재 세션의 환경을 확인하고, 리뷰어마다 다음 순서로 호출 방법을 고릅니다.
  1. 터미널: 세션이 herdr, orca, tmux 같은 터미널·에이전트 관리 환경 안에서 실행 중이면 그 환경에서 리뷰어를 띄웁니다.
  2. headless: `claude -p`, `grok -p`처럼 UI 없이 한 번 실행하고 끝나는 모드입니다.
  3. 서브에이전트: 현재 호스트(Claude Code, Codex, Grok Build 등)가 직접 실행할 수 있는 모델입니다.
- 어느 방법으로도 호출할 수 없는 리뷰어는 다른 모델로 대체하지 않고 건너뛴 뒤 이유를 알립니다.
- 먼저 `setup-multi-review`로 리뷰어를 정하고, 현재 환경에서 쓸 수 있는 모든 호출 방법을 셀프 테스트합니다. 통과한 방법만 `~/.claude/rules/multi-review.md`에 저장되며, 다른 환경에서 다시 실행하면 그 환경에서 쓸 수 있는 방법이 추가됩니다.

## 사용 방법

- 사용자가 직접 호출할 때만 실행됩니다. 예: `/multi-review:multi-review 마지막 커밋`
- 리뷰 대상으로 커밋하지 않은 변경 사항, 마지막 커밋, 브랜치, 커밋 범위(`A..B`), 경로를 지정할 수 있습니다. 지정하지 않으면 커밋하지 않은 변경 사항을 리뷰하고, 그런 변경 사항이 없으면 마지막 커밋을 리뷰합니다.
- 리뷰는 일회용 워크트리에서 진행하고, 끝나면 워크트리를 정리합니다. 리뷰 보고서는 `~/.multi-review/reports`에 남습니다.
- `.env`나 키 파일처럼 비밀 정보가 들어 있을 수 있는 파일은 리뷰 대상에서 제외하고, 제외한 파일을 알려줍니다.
- 저장한 리뷰어 설정을 지우고 기본값으로 되돌리려면 `/multi-review:setup-multi-review reset`을 실행합니다.
