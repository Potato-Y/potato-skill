# potato-skill

AI 에이전트에 설치할 수 있는 플러그인을 모아 둔 마켓플레이스 저장소입니다.

## 스킬 목록

스킬 이름을 누르면 설치 방법과 사용 방법이 정리된 상세 README로 이동합니다. 스킬은 플러그인 단위로 설치되므로, 같은 플러그인에 포함된 스킬은 함께 설치됩니다.

### [herdr-review](plugins/herdr-review/README.md)

여러 모델이 herdr로 같은 변경 사항을 리뷰하고, 그 결과를 검증하여 합칩니다.

| 스킬 | 설명 |
| --- | --- |
| [`herdr-review`](plugins/herdr-review/README.md) | 설정된 리뷰어들을 각각 herdr 터미널에서 실행하고, 발견한 문제를 실제 코드와 대조하여 검증한 뒤 심각도별로 정리합니다. |
| [`setup-herdr-review`](plugins/herdr-review/README.md) | 리뷰에 사용할 툴, 모델, effort, 리뷰 스킬을 정하고, 셀프 테스트를 통과한 리뷰어만 저장합니다. |

### [multi-review](plugins/multi-review/README.md)

현재 세션의 환경에 맞는 방법으로 여러 모델을 호출하여 같은 변경 사항을 리뷰하고, 그 결과를 검증하여 합칩니다.

| 스킬 | 설명 |
| --- | --- |
| [`multi-review`](plugins/multi-review/README.md) | 리뷰어마다 터미널, headless, 서브에이전트 중 사용할 수 있는 방법을 골라 실행하고, 발견한 문제를 검증한 뒤 심각도별로 정리합니다. |
| [`setup-multi-review`](plugins/multi-review/README.md) | 리뷰어를 정하고 현재 환경에서 쓸 수 있는 호출 방법을 셀프 테스트하여, 통과한 방법만 저장합니다. |

### [simple-doc](plugins/simple-doc/README.md)

요청한 결과를 공유하기 쉬운 반응형 HTML 문서로 작성합니다. 본문은 OpenUI로 렌더링하고, 좌측에 목차 트리를 제공합니다.

| 스킬 | 설명 |
| --- | --- |
| [`simple-doc`](plugins/simple-doc/README.md) | 요청한 결과를 HTML 문서로 작성합니다. 문서를 열 때 인터넷 연결이 필요합니다. |
| [`simple-doc-offline`](plugins/simple-doc/README.md) | `simple-doc`과 같은 문서를 인터넷 연결 없이 열 수 있게 만듭니다. |

## 전체 설치

Antigravity CLI에서는 저장소의 플러그인을 한 번에 모두 설치할 수 있습니다. 다른 툴에서 설치하는 방법과 플러그인을 하나만 설치하는 방법은 위의 상세 README에서 확인합니다.

```
agy plugin install https://github.com/Potato-Y/potato-skill
```

## 저장소 구조

```
.claude-plugin/marketplace.json     # Claude Code, Grok Build용 마켓플레이스
.agents/plugins/marketplace.json    # Codex용 마켓플레이스
plugins/<플러그인>/
├── .claude-plugin/plugin.json      # Claude Code, Grok Build용 매니페스트
├── plugin.json                     # Codex용 매니페스트
├── README.md                       # 설치 방법과 사용 방법
└── skills/<스킬>/SKILL.md
```

## 플러그인 추가 방법

1. `plugins/<플러그인>/` 아래에 두 매니페스트와 `skills/` 디렉터리를 만듭니다.
2. `.claude-plugin/marketplace.json`과 `.agents/plugins/marketplace.json`의 `plugins` 배열에 항목을 추가합니다.
3. `plugins/<플러그인>/README.md`에 설치 방법과 사용 방법을 작성하고, 이 문서의 스킬 목록에 설명과 링크를 추가합니다.
4. `claude plugin validate .`과 `grok plugin validate plugins/<플러그인>`으로 검증합니다.
