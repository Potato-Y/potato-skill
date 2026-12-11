# potato-skill

AI 에이전트에 설치할 수 있는 플러그인을 모아 둔 마켓플레이스 저장소입니다.

## 플러그인 목록

| 플러그인                             | 설명                                                                        | 포함된 스킬                          |
| ------------------------------------ | --------------------------------------------------------------------------- | ------------------------------------ |
| [herdr-review](plugins/herdr-review) | 여러 모델이 herdr로 같은 변경 사항을 리뷰하고, 그 결과를 검증하여 합칩니다. | `herdr-review`, `setup-herdr-review` |
| [multi-review](plugins/multi-review) | 현재 세션의 환경에 맞는 방법으로 여러 모델을 호출하여 같은 변경 사항을 리뷰하고, 그 결과를 검증하여 합칩니다. | `multi-review`, `setup-multi-review` |

## 설치

### Claude Code

```
/plugin marketplace add Potato-Y/potato-skill
/plugin install herdr-review@potato-skill
/plugin install multi-review@potato-skill
```

플러그인 스킬은 네임스페이스가 붙기 때문에 `/herdr-review:herdr-review`, `/herdr-review:setup-herdr-review`, `/multi-review:multi-review`, `/multi-review:setup-multi-review`로 실행합니다.

### Grok Build

```
grok plugin marketplace add Potato-Y/potato-skill
grok plugin install herdr-review@potato-skill --trust
grok plugin install multi-review@potato-skill --trust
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

[plugins."multi-review@potato-skill"]
enabled = true
```

## herdr-review 사용 전 준비

- herdr-core의 `hc` CLI가 설치되어 있어야 합니다.
- 먼저 `setup-herdr-review`로 리뷰에 사용할 툴, 모델, effort, 리뷰 스킬을 정하고, 각 툴의 실행 방법을 확인합니다. 설정은 `~/.claude/rules/herdr-review.md`에 저장됩니다.
- 리뷰어로 쓰는 툴은 claude, codex, grok에 한정되지 않습니다. 터미널에서 대화형으로 실행되는 CLI 에이전트라면 어떤 툴이든 사용할 수 있습니다.

## multi-review 사용 전 준비

- multi-review는 실행할 때 현재 세션의 환경을 확인하고, 리뷰어마다 다음 순서로 호출 방법을 고릅니다.
  1. 터미널: 세션이 herdr, orca, tmux 같은 터미널·에이전트 관리 환경 안에서 실행 중이면 그 환경에서 리뷰어를 띄웁니다.
  2. headless: `claude -p`, `grok -p`처럼 UI 없이 한 번 실행하고 끝나는 모드입니다.
  3. 서브에이전트: 현재 호스트(Claude Code, Codex, Grok Build 등)가 직접 실행할 수 있는 모델입니다.
- 어느 방법으로도 호출할 수 없는 리뷰어는 다른 모델로 대체하지 않고 건너뛴 뒤 이유를 알립니다.
- 먼저 `setup-multi-review`로 리뷰어를 정하고, 현재 환경에서 쓸 수 있는 모든 호출 방법을 셀프 테스트합니다. 통과한 방법만 `~/.claude/rules/multi-review.md`에 저장되며, 다른 환경에서 다시 실행하면 그 환경에서 쓸 수 있는 방법이 추가됩니다.

## 저장소 구조

```
.claude-plugin/marketplace.json     # Claude Code, Grok Build용 마켓플레이스
.agents/plugins/marketplace.json    # Codex용 마켓플레이스
plugins/<플러그인>/
├── .claude-plugin/plugin.json      # Claude Code, Grok Build용 매니페스트
├── plugin.json                     # Codex용 매니페스트
└── skills/<스킬>/SKILL.md
```

## 플러그인 추가 방법

1. `plugins/<플러그인>/` 아래에 두 매니페스트와 `skills/` 디렉터리를 만듭니다.
2. `.claude-plugin/marketplace.json`과 `.agents/plugins/marketplace.json`의 `plugins` 배열에 항목을 추가합니다.
3. `claude plugin validate .`과 `grok plugin validate plugins/<플러그인>`으로 검증합니다.
