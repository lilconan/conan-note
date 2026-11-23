# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

# 코난 노트

사용자가 "이거 좋아"라며 링크·글·아이디어를 던지면 Claude가 내용을 확인하고 분류해서 `index.html` 안의 노트 데이터에 추가하는 개인 노트입니다. 데이터와 화면이 한 파일에 있어서, `index.html`을 어디서 열든 정리된 노트를 볼 수 있습니다(서버 불필요).

## 구조

빌드·테스트·린트 도구가 없는 단일 파일 프로젝트입니다. git 저장소는 GitHub 비공개 저장소 `lilconan/conan-note`(main)에 올라가 있습니다.

- `index.html` 하나에 스타일, 노트 데이터(`window.NOTES`), 화면 스크립트가 모두 들어 있습니다. 외부 `notes.js`로 분리하면 앱 미리보기와 로컬 파일에서 데이터를 읽지 못하므로 인라인을 유지합니다.
- 화면에 보이는 카드는 세 출처를 합친 결과입니다.
  - `window.NOTES`: Claude가 정리해서 넣은 노트입니다.
  - DB `inbox`: + 버튼으로 담은 항목입니다. `toPendingNote()`가 "정리 전" 카드로 바꿉니다. 같은 `url`이 이미 노트에 있으면 숨깁니다.
  - DB `removed`: 사용자가 삭제한 노트 id입니다. `render()`가 이 id를 걸러 냅니다.
- DB는 `await (window.claude?.use?.("db") ?? null)`로 얻고, `null`이면 담기 입력 바·담기 버튼과 DB 기능을 숨긴 채 정적 노트만 보여 줍니다.
- 상세 모달 버튼은 `data-act`(close/ask/cancel/del/sort) 이벤트 위임으로 처리합니다.
- 화면 디자인: 흰 바탕에 회색 단계(흰색~검정)만 포인트로 씁니다. 유채색은 소분류 아이콘·색 구분에만 씁니다. 폰은 목록 줄 + 아래 담기 입력 바 + 떠 있는 탭 바, 761px 이상은 사이드바 + 카드 그리드입니다.
- 화면은 `state.view`로 나뉩니다. `"home"`(첫 화면)은 `renderHome()`이 맨 위 브리핑(`window.BRIEF`)과 정리 전·최근 저장·카테고리 타일을 그리고, `"list"`는 기존 목록입니다. 탭 바는 홈·노트·카테고리·정리 전(숫자 배지) 순서이고, `pick()`을 부르면 목록으로 넘어갑니다. 시안은 Design 캔버스 "코난 노트 리디자인"(https://claude.ai/artifact/D3BCQqzZVvkMaCxqwCou7z)에 있습니다.
- 소분류 아이콘: 스크립트의 `CAT` 맵이 소분류 이름 → 색 클래스(`c-video` 등) + Phosphor fill 아이콘(MIT) path를 정합니다. 새 소분류를 만들면 `CAT`에 항목을 넣고, `:root`와 다크 블록 두 곳에 `--c-<이름>-bg/fg` 토큰과 `.c-<이름>` 클래스를 추가합니다. 없으면 회색 기본 아이콘으로 보입니다.

## claude.ai Artifact 제약

- 인라인 이벤트 핸들러(`onclick`, `onerror` 등)와 외부 이미지(파비콘 포함)는 CSP에 막히므로 쓰지 않습니다. 아이콘은 인라인 SVG로 넣습니다.
- 외부 스타일시트는 Google Fonts만 됩니다.
- `alert`/`confirm`/`prompt`는 동작하지 않으므로 확인 단계는 모달 안 버튼으로 만듭니다.
- 아이폰 홈 화면 웹앱(standalone)은 claude.ai가 지원하지 않습니다. Safari나 단축어 "URL 열기"로 엽니다.

## 노트 데이터 도구

`index.html`을 직접 읽거나 편집하지 말고 `scripts/note.py`를 씁니다. 추가·삭제가 끝나면 문법 검사를 자동으로 돌리고, 실패하면 파일을 바꾸지 않습니다.

```bash
python3 scripts/note.py list                 # 노트 목록과 현재 카테고리
python3 scripts/note.py add new.json         # 항목 추가(객체 하나 또는 배열)
python3 scripts/note.py remove ID [ID ...]   # 항목 삭제
python3 scripts/note.py retitle titles.json  # {id: 새 제목}으로 제목만 변경(id는 그대로)
python3 scripts/note.py brief brief.json     # 홈 맨 위 브리핑 교체(updatedAt은 자동)
python3 scripts/note.py check                # 스크립트 문법만 검사
```

- `add`에 넘기는 JSON은 아래 스키마를 따릅니다. 인박스 항목은 `createdAt`(UTC)을 그대로 넣으면 한국 시간 `addedAt`으로 바뀝니다. 둘 다 없으면 지금 시각이 들어갑니다.
- 새 항목은 `addedAt` 기준으로 자기보다 오래된 첫 노트 앞에 끼워 넣어 전체 최신순을 지킵니다(날짜만 있는 옛 노트는 비교에서 건너뜀). 이미 있는 id는 거부합니다.
- JSON 파일은 scratchpad 같은 임시 폴더에 씁니다. 로컬 브라우저 미리보기는 막혀 있어서 화면은 확인할 수 없습니다.

## 항목 추가 절차

1. 링크면 직접 열어서 실제 내용을 확인합니다. 추측으로 요약하지 않습니다.
2. `note.py list`로 기존 카테고리를 먼저 보고, 맞는 곳이 있으면 거기에 넣습니다. 없을 때만 새 카테고리를 만듭니다.
3. 항목을 JSON으로 써서 `note.py add`로 넣습니다.
4. 사용자가 한 말(왜 좋은지)이 있으면 `why`에 반영합니다.
5. 아이폰에서도 볼 수 있도록 Artifact를 다시 게시합니다. `index.html`을 `url: https://claude.ai/artifact/BprAYH8853fA8JKNazrzPW`로 publish합니다(별도 files 없음).

## 인박스 정리 ("정리해")

사용자가 노트 페이지의 + 버튼으로 담은 항목은 Artifact DB의 `inbox` 컬렉션에 쌓이고(소유자만 읽기/쓰기), 페이지에 바로 "정리 전" 카드로 보입니다. 토큰을 아끼기 위해 **자동 정리는 하지 않습니다**(예약 작업 `conan-note-inbox`는 꺼 둠). 사용자가 "정리해"라고 할 때만 정리합니다.

1. `ArtifactData` `list`로 `url: https://claude.ai/artifact/BprAYH8853fA8JKNazrzPW`, `collection: inbox`를 읽습니다. 각 문서는 `{text, note, createdAt, wantSort}`입니다.
   - 기본은 `wantSort: true`(사용자가 카드에서 "정리 요청"을 누른 것)인 항목만 정리합니다. 사용자가 "전부 정리해"라고 하면 모두 정리합니다.
   - 요청되지 않은 항목은 건드리지 않습니다.
2. 항목마다 위 "항목 추가 절차"대로 확인·분류해서, 처리할 항목을 JSON 배열 하나에 모아 `note.py add`로 한 번에 넣습니다. `note`는 `why`에 반영하고, `createdAt`은 그대로 넘깁니다.
3. 홈 브리핑을 새로 씁니다. `note.py list`로 이번 주(월요일부터) 노트를 보고, 아래 형식의 JSON을 `note.py brief`로 넣습니다. 새로 추가한 노트가 없으면 건너뜁니다.
   - `{title: "이번 주 브리핑", headline, body, themes: [{title, text, ids}], next: [{text, id}]}`
   - headline은 이번 주에 무엇을 모았는지 한 문장으로, body는 두세 문장으로 씁니다. 말투는 해요체입니다.
   - themes는 노트를 묶는 흐름 2~4개이고, `ids`에 해당 노트 id를 넣습니다. next는 노트를 바탕으로 실제로 해 볼 만한 일 2~3개입니다.
   - 단순한 개수 나열은 피하고, 노트들 사이의 공통점과 사용자가 `why`에 남긴 말을 엮어서 씁니다.
4. Artifact를 다시 게시한 뒤, 처리한 inbox 문서를 `delete`합니다(`if_version` 필요). 재게시할 때 `capabilities`는 생략해서 기존 db 규칙을 유지합니다.

5. 삭제 요청 처리: 사용자가 페이지에서 노트를 삭제하면 Artifact DB의 `removed` 컬렉션에 해당 노트 id로 문서가 생기고, 페이지는 그 노트를 바로 숨깁니다. 정리할 때 `removed`를 `list`로 읽어 `note.py remove`로 그 id 항목을 실제로 지우고, 재게시한 뒤 `removed` 문서를 `delete`합니다.

## 제목 규칙

미리보기 카드에는 요약이 나오지 않고 제목만 보이므로, 제목만 읽어도 무엇인지 알 수 있게 씁니다. 형식은 두 가지뿐입니다.

- **메모가 아닌 모든 노트** (도구·레포·웹사이트·앱·영상·글): `{대상} · {한 줄 정체}`
  - 대상: 공식 이름을 대소문자까지 그대로 씁니다. 이름이 없는 영상·글은 핵심 주제를 씁니다. 괄호 별칭은 붙이지 않습니다.
  - 한 줄 정체: 무엇을 하는지 명사구로 18자 이내. 과장 표현과 버전 번호는 넣지 않습니다.
  - 예: `Hypit · 잘나가는 쇼츠 구조 복제`, `Idol · 사진 1장으로 3D 만들기`
  - 화면에서는 대상이 굵게, 한 줄 정체가 그 아래 회색 줄로 나뉘어 보입니다.
- **메모** (type이 `메모`): 아이디어를 `~하기` 꼴의 한 문장으로 씁니다. "메모:" 접두사와 띄어 쓴 ` · `는 쓰지 않습니다.
  - 예: `에이전트에게 스킬 배워 오게 하기`

## 스키마

| 필드 | 설명 |
|---|---|
| id | kebab-case 고유 ID |
| title | 아래 "제목 규칙"을 따릅니다. `note.py`가 형식을 검사합니다. |
| url | 원본 링크(없으면 빈 문자열) |
| type | 웹사이트 / 글 / 영상 / 도구 / 레포 / 메모 등 |
| category | 대분류 (예: AI 도구, 디자인 레퍼런스, 개발, 비즈니스) |
| subcategory | 소분류 |
| tags | 형태·연동을 나타내는 공통 태그, 노트당 3개까지. `스킬` `플러그인` `MCP` `앱` `웹 서비스` `모델` `오픈소스` `아이디어` `Claude Code` `Codex` 중에서만 고릅니다(`note.py`의 `TAGS`가 검사). 주제는 카테고리가, 세부 키워드는 요약·핵심 내용이 맡습니다(검색은 본문까지 찾음). |
| summary | 한두 문장 요약 |
| points | 핵심 내용 목록 |
| why | 왜 저장할 만한지 |
| addedAt | 사용자가 저장한 시각, `YYYY-MM-DD HH:mm`(한국 시간). 인박스 항목은 `createdAt`을 한국 시간으로 바꿔 넣고, 채팅으로 받은 항목은 받은 시각을 넣습니다. 카드에 표시됩니다. |
