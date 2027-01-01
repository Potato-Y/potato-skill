# herdr-review

여러 모델이 herdr로 같은 변경 사항을 리뷰하고, 그 결과를 검증하여 합치는 플러그인입니다. 리뷰어마다 별도의 herdr 터미널에서 실행됩니다.

[전체 스킬 목록으로 돌아가기](../../README.md)

## 포함된 스킬

| 스킬 | 설명 |
| --- | --- |
| `herdr-review` | 설정된 리뷰어들을 실행하고, 발견한 문제를 실제 코드와 대조하여 검증한 뒤 심각도별로 정리합니다. |
| `setup-herdr-review` | 리뷰에 사용할 툴, 모델, effort, 리뷰 스킬을 정하고, 셀프 테스트를 통과한 리뷰어만 저장합니다. |

## 설치

### Claude Code

```
/plugin marketplace add Potato-Y/potato-skill
/plugin install herdr-review@potato-skill
```

플러그인 스킬은 네임스페이스가 붙기 때문에 `/herdr-review:herdr-review`, `/herdr-review:setup-herdr-review`로 실행합니다.

### Grok Build

```
grok plugin marketplace add Potato-Y/potato-skill
grok plugin install herdr-review@potato-skill --trust
```

Grok Build는 Claude Code와 같은 `.claude-plugin/` 파일을 읽습니다.

### Codex

```
codex plugin marketplace add Potato-Y/potato-skill
```

마켓플레이스를 추가한 뒤 ChatGPT 데스크톱 앱에서 플러그인을 설치하거나, `.codex/config.toml`에 다음 내용을 추가하여 활성화합니다.

```toml
[plugins."herdr-review@potato-skill"]
enabled = true
```

### Antigravity CLI

```
agy plugin install https://github.com/Potato-Y/potato-skill/tree/main/plugins/herdr-review
```

`herdr-review@potato-skill`처럼 마켓플레이스 이름을 붙이는 형식은 지원하지 않습니다. 설치 결과는 `agy plugin list`로 확인합니다.

## 사용 전 준비

- herdr-core의 `hc` CLI가 설치되어 있어야 합니다.
- 먼저 `setup-herdr-review`로 리뷰에 사용할 툴, 모델, effort, 리뷰 스킬을 정하고, 각 툴의 실행 방법을 확인합니다. 설정은 `~/.claude/rules/herdr-review.md`에 저장됩니다.
- 리뷰어로 쓰는 툴은 claude, codex, grok에 한정되지 않습니다. 터미널에서 대화형으로 실행되는 CLI 에이전트라면 어떤 툴이든 사용할 수 있습니다.

## 사용 방법

- 사용자가 직접 호출할 때만 실행됩니다. 예: `/herdr-review:herdr-review 마지막 커밋`
- 리뷰 대상으로 커밋하지 않은 변경 사항, 마지막 커밋, 브랜치, 커밋 범위(`A..B`), 경로를 지정할 수 있습니다. 지정하지 않으면 커밋하지 않은 변경 사항을 리뷰하고, 그런 변경 사항이 없으면 마지막 커밋을 리뷰합니다.
- 리뷰는 일회용 워크트리에서 진행하고, 끝나면 워크트리를 정리합니다. 리뷰 보고서는 `~/.herdr-review/reports`에 남습니다.
- `.env`나 키 파일처럼 비밀 정보가 들어 있을 수 있는 파일은 리뷰 대상에서 제외하고, 제외한 파일을 알려줍니다.
- 저장한 리뷰어 설정을 지우고 기본값으로 되돌리려면 `/herdr-review:setup-herdr-review reset`을 실행합니다.
