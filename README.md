# potato-skill

AI 에이전트에 설치할 수 있는 플러그인을 모아 둔 마켓플레이스 저장소입니다.

## 플러그인 목록

| 플러그인                             | 설명                                                                        | 포함된 스킬                          |
| ------------------------------------ | --------------------------------------------------------------------------- | ------------------------------------ |
| [herdr-review](plugins/herdr-review) | 여러 모델이 herdr로 같은 변경 사항을 리뷰하고, 그 결과를 검증하여 합칩니다. | `herdr-review`, `setup-herdr-review` |
| [multi-review](plugins/multi-review) | 현재 세션의 환경에 맞는 방법으로 여러 모델을 호출하여 같은 변경 사항을 리뷰하고, 그 결과를 검증하여 합칩니다. | `multi-review`, `setup-multi-review` |
| [simple-doc](plugins/simple-doc) | 요청한 결과를 공유하기 쉬운 반응형 HTML 문서로 작성합니다. 본문은 OpenUI로 렌더링하고, 좌측에 목차 트리를 제공합니다. 인터넷 연결 없이 열리는 문서도 만들 수 있습니다. | `simple-doc`, `simple-doc-offline` |

## 설치

### Claude Code

```
/plugin marketplace add Potato-Y/potato-skill
/plugin install herdr-review@potato-skill
/plugin install multi-review@potato-skill
/plugin install simple-doc@potato-skill
```

플러그인 스킬은 네임스페이스가 붙기 때문에 `/herdr-review:herdr-review`, `/herdr-review:setup-herdr-review`, `/multi-review:multi-review`, `/multi-review:setup-multi-review`, `/simple-doc:simple-doc`, `/simple-doc:simple-doc-offline`으로 실행합니다.

### Grok Build

```
grok plugin marketplace add Potato-Y/potato-skill
grok plugin install herdr-review@potato-skill --trust
grok plugin install multi-review@potato-skill --trust
grok plugin install simple-doc@potato-skill --trust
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

[plugins."simple-doc@potato-skill"]
enabled = true
```

### Antigravity CLI

저장소의 플러그인을 한 번에 모두 설치합니다.

```
agy plugin install https://github.com/Potato-Y/potato-skill
```

하나만 설치하려면 해당 플러그인 디렉터리의 URL을 지정합니다.

```
agy plugin install https://github.com/Potato-Y/potato-skill/tree/main/plugins/simple-doc
```

`simple-doc@potato-skill`처럼 마켓플레이스 이름을 붙이는 형식은 지원하지 않습니다. 설치 결과는 `agy plugin list`로 확인합니다.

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

## simple-doc 사용 방법

- 사용자가 직접 호출할 때만 실행됩니다. 예: `/simple-doc:simple-doc 이 저장소의 설치 방법을 팀 공유용 문서로 정리해줘`
- 결과는 기본적으로 단일 `.html` 파일입니다. 항목별로 파일을 나눠 달라고 요청하면 인덱스 파일과 항목별 파일로 나누어 서로 연결합니다.
- 이미지가 필요하면 HTML에 내장할지, 별도 파일로 분리할지 먼저 묻습니다. AI 에이전트가 읽을 문서라면 분리하는 방식을 추천합니다.
- 분리한 이미지와 첨부 파일은 HTML과 같은 위치의 `<문서 이름>-asset/` 폴더에 저장합니다. 예: `search-test.html`은 `search-test-asset/`을 사용합니다. 문서를 옮기거나 공유할 때는 이 폴더도 함께 전달해야 합니다.
- 문서를 업데이트하면서 더 이상 사용하지 않게 된 파일은 `-asset` 폴더에서 제거하고, 제거한 파일을 알려줍니다.
- 레이아웃 프리셋은 `doc`(기본), `sections`(긴 문서), `tabs`(탭 분할), `multi`(파일 분할) 네 가지이며, 모두 같은 스타일을 공유합니다.
- 다크/라이트 모드는 시스템 설정을 따르며, 사이드바의 아이콘 버튼으로 바꿀 수 있습니다. 고른 모드는 브라우저에 저장됩니다.
- 좌측 목차는 모든 항목이 펼쳐진 상태로 표시되며, PC에서도 사이드바의 버튼으로 접고 상단의 목차 버튼으로 다시 열 수 있습니다.
- 본문은 OpenUI 브라우저 번들(약 900KB, CDN에서 버전 고정과 무결성 검증 후 로드)로 렌더링하므로, 문서를 열 때 인터넷 연결이 필요합니다. 연결 없이 열어야 하는 문서는 아래의 `simple-doc-offline`으로 만듭니다. HTML 파일 자체는 수십 KB 수준이며, 이미지를 내장하면 그만큼 커집니다.
- 빌드가 끝나면 Chrome, Chromium 또는 Edge로 페이지를 열어 콘솔 오류, 내용이 비어 있는 블록, 휴대폰(390px)과 데스크톱 너비에서 가로로 넘치는 요소를 자동으로 검사합니다. 브라우저가 없으면 검사를 건너뛰고 문서는 그대로 만듭니다.
- Python 3가 필요합니다.

### simple-doc-offline

- 인터넷 연결 없이 열리는 문서를 만듭니다. 예: `/simple-doc:simple-doc-offline 이 저장소의 설치 방법을 팀 공유용 문서로 정리해줘`
- 작성 규칙, 레이아웃 프리셋, 스타일은 `simple-doc`과 같습니다. 같은 빌드 스크립트를 `--offline` 옵션으로 실행하므로 `simple-doc`의 변경 사항이 그대로 반영됩니다.
- 단일 파일 문서는 OpenUI 번들을 압축하여 HTML에 내장합니다. 파일 크기가 약 1.25MB 늘어나지만, 파일 하나만 전달하면 됩니다.
- 파일을 나눈 문서(`multi`)는 번들을 첫 번째 파일의 `-asset` 폴더에 한 번만 저장하고 모든 파일이 함께 사용합니다. 예: `index-asset/openui-0.2.4.js`. 이 폴더를 함께 전달하지 않으면 본문이 표시되지 않습니다.
- 원격 이미지처럼 웹에서 불러와야 하는 요소가 있으면 빌드하기 전에 처리 방법을 묻습니다. 내려받아 포함하기(추천), 링크로 바꾸기, 제외하기, 웹에서 불러오는 상태로 유지하기 중에서 고를 수 있습니다. 유지한 요소는 오프라인에서 보이지 않습니다.
- 자동 검사는 네트워크를 차단한 상태에서 실행하고, 오프라인에서 보이지 않는 요소를 `missing_offline`에 표시합니다.
- 출처 목록의 사이트 아이콘은 지구본 아이콘으로 표시됩니다.
- 2024년 이후 버전의 Chrome, Edge, Firefox, Safari에서 열 수 있습니다.
- 번들은 플러그인에 포함되어 있으므로 문서를 만들 때도 CDN에 접속하지 않습니다.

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

simple-doc의 CSS나 JS를 수정했다면 `plugins/simple-doc/skills/simple-doc/scripts/check_page.py 페이지.html --shot 결과.png --theme dark`처럼 라이트와 다크 테마의 페이지 스크린샷을 각각 찍어 확인합니다.
