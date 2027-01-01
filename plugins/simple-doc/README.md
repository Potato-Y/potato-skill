# simple-doc

요청한 결과를 공유하기 쉬운 반응형 HTML 문서로 작성하는 플러그인입니다. 본문은 OpenUI로 렌더링하고, 좌측에 목차 트리를 제공합니다.

[전체 스킬 목록으로 돌아가기](../../README.md)

## 포함된 스킬

| 스킬 | 설명 |
| --- | --- |
| [`simple-doc`](#simple-doc-사용-방법) | 요청한 결과를 HTML 문서로 작성합니다. 문서를 열 때 인터넷 연결이 필요합니다. |
| [`simple-doc-offline`](#simple-doc-offline-사용-방법) | `simple-doc`과 같은 문서를 인터넷 연결 없이 열 수 있게 만듭니다. |
| [`simple-doc-fix`](#simple-doc-fix-사용-방법) | 위의 두 스킬로 만든 문서를 본문만 추출하여 수정하고 다시 빌드합니다. |

## 설치

### Claude Code

```
/plugin marketplace add Potato-Y/potato-skill
/plugin install simple-doc@potato-skill
```

플러그인 스킬은 네임스페이스가 붙기 때문에 `/simple-doc:simple-doc`, `/simple-doc:simple-doc-offline`, `/simple-doc:simple-doc-fix`로 실행합니다.

### Grok Build

```
grok plugin marketplace add Potato-Y/potato-skill
grok plugin install simple-doc@potato-skill --trust
```

Grok Build는 Claude Code와 같은 `.claude-plugin/` 파일을 읽습니다.

### Codex

```
codex plugin marketplace add Potato-Y/potato-skill
```

마켓플레이스를 추가한 뒤 ChatGPT 데스크톱 앱에서 플러그인을 설치하거나, `.codex/config.toml`에 다음 내용을 추가하여 활성화합니다.

```toml
[plugins."simple-doc@potato-skill"]
enabled = true
```

### Antigravity CLI

```
agy plugin install https://github.com/Potato-Y/potato-skill/tree/main/plugins/simple-doc
```

`simple-doc@potato-skill`처럼 마켓플레이스 이름을 붙이는 형식은 지원하지 않습니다. 설치 결과는 `agy plugin list`로 확인합니다.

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
- 문서를 열면 본문 자리에 불러오는 중이라는 안내가 먼저 보이고, 본문을 표시할 수 있게 되면 자동으로 본문으로 바뀝니다. 일부 앱의 내장 브라우저처럼 스크립트를 실행할 수 없거나 네트워크에 연결되지 않은 환경에서는 안내가 계속 남아, 확인할 사항과 다른 브라우저로 여는 방법을 알려줍니다.
- 빌드가 끝나면 Chrome, Chromium 또는 Edge로 페이지를 열어 콘솔 오류, 내용이 비어 있는 블록, 휴대폰(390px)과 데스크톱 너비에서 가로로 넘치는 요소를 자동으로 검사합니다. 브라우저가 없으면 검사를 건너뛰고 문서는 그대로 만듭니다.
- Python 3가 필요합니다.

## simple-doc-offline 사용 방법

- 인터넷 연결 없이 열리는 문서를 만듭니다. 예: `/simple-doc:simple-doc-offline 이 저장소의 설치 방법을 팀 공유용 문서로 정리해줘`
- 작성 규칙, 레이아웃 프리셋, 스타일은 `simple-doc`과 같습니다. 같은 빌드 스크립트를 `--offline` 옵션으로 실행하므로 `simple-doc`의 변경 사항이 그대로 반영됩니다.
- 단일 파일 문서는 OpenUI 번들을 압축하여 HTML에 내장합니다. 파일 크기가 약 1.25MB 늘어나지만, 파일 하나만 전달하면 됩니다.
- 파일을 나눈 문서(`multi`)는 번들을 첫 번째 파일의 `-asset` 폴더에 한 번만 저장하고 모든 파일이 함께 사용합니다. 예: `index-asset/openui-0.2.4.js`. 이 폴더를 함께 전달하지 않으면 본문이 표시되지 않습니다.
- 원격 이미지처럼 웹에서 불러와야 하는 요소가 있으면 빌드하기 전에 처리 방법을 묻습니다. 내려받아 포함하기(추천), 링크로 바꾸기, 제외하기, 웹에서 불러오는 상태로 유지하기 중에서 고를 수 있습니다. 유지한 요소는 오프라인에서 보이지 않습니다.
- 자동 검사는 네트워크를 차단한 상태에서 실행하고, 오프라인에서 보이지 않는 요소를 `missing_offline`에 표시합니다.
- 출처 목록의 사이트 아이콘은 지구본 아이콘으로 표시됩니다.
- 2024년 이후 버전의 Chrome, Edge, Firefox, Safari에서 열 수 있습니다.
- 번들은 플러그인에 포함되어 있지 않습니다. 오프라인 문서를 처음 만들 때 CDN에서 약 3.6MB를 내려받아 무결성을 검증한 뒤 Linux와 macOS에서는 `~/.cache/simple-doc`, Windows에서는 `%LOCALAPPDATA%\simple-doc`에 저장합니다. `XDG_CACHE_HOME`을 설정했다면 그 아래의 `simple-doc`을 사용합니다. 이후에는 OpenUI 버전이 바뀔 때까지 인터넷 연결 없이 문서를 만들 수 있습니다.
- CDN에 접속할 수 없는 PC에서는 다른 PC에서 `openui-styles.css`와 `openui-bundle.min.js`를 내려받아 저장하면 됩니다. 내려받을 주소와 저장할 경로는 오류 메시지에 파일별로 표시됩니다.

## simple-doc-fix 사용 방법

- 이미 만든 문서를 고쳐 달라고 요청하면 에이전트가 이 스킬을 스스로 실행합니다. 예: `guide.html에 제거 방법 섹션을 추가해줘`. 직접 호출할 수도 있습니다. 단어나 숫자 하나만 바꾸는 요청은 HTML을 바로 고치는 편이 빠르므로 이 스킬을 거치지 않을 수 있습니다.
- HTML의 `<meta name="generator" content="simple-doc">` 태그로 대상 문서를 구분합니다. 이 태그는 첫 버전부터 들어 있으므로 이전에 만든 문서에도 적용됩니다.
- HTML 전체를 읽지 않고 본문 조각만 추출하여 수정한 뒤, 같은 제목, 날짜, 레이아웃으로 다시 빌드합니다. 목차와 자동 검사도 함께 갱신됩니다.
- 본문을 제외한 부분은 설치된 버전의 simple-doc으로 다시 만듭니다. 스타일을 직접 고친 문서라면 그 변경 사항이 사라지므로 먼저 확인을 요청합니다.
- 이 스킬이 없는 에이전트도 HTML을 직접 고칠 수 있습니다. 본문과 목차가 일반 텍스트로 들어 있기 때문입니다.

## 개발

simple-doc의 CSS나 JS를 수정했다면 `plugins/simple-doc/skills/simple-doc/scripts/check_page.py 페이지.html --shot 결과.png --theme dark`처럼 라이트와 다크 테마의 페이지 스크린샷을 각각 찍어 확인합니다.
