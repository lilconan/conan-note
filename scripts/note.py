#!/usr/bin/env python3
"""코난 노트 데이터(index.html의 window.NOTES)를 index.html을 직접 편집하지 않고 다루는 도구.

  python3 scripts/note.py list                 # 노트 목록과 현재 카테고리
  python3 scripts/note.py add new.json         # 항목 추가(객체 하나 또는 배열)
  python3 scripts/note.py remove ID [ID ...]   # 항목 삭제
  python3 scripts/note.py retitle titles.json  # {id: 새 제목}으로 제목만 변경
  python3 scripts/note.py brief brief.json     # 홈 화면의 이번 주 브리핑 교체
  python3 scripts/note.py check                # 스크립트 문법 검사

add/remove는 끝나면 자동으로 check를 돌립니다. 실패하면 index.html은 바뀌지 않습니다.
"""

import json
import os
import re
import subprocess
import sys
import tempfile
from datetime import datetime, timedelta, timezone
from pathlib import Path

HTML = Path(__file__).resolve().parent.parent / "index.html"
START = "window.NOTES = ["
END_MARK = "// ===== 노트 데이터 끝 ====="
FIELDS = [
    "id",
    "title",
    "url",
    "type",
    "category",
    "subcategory",
    "tags",
    "summary",
    "points",
    "why",
    "addedAt",
]
REQUIRED = ["id", "title", "category", "subcategory", "summary"]
KST = timezone(timedelta(hours=9))
# 태그는 이 목록에서만 고르고 노트당 3개까지. 주제는 카테고리가 맡으니 태그는 형태·연동만 나타낸다.
TAGS = [
    "스킬",
    "플러그인",
    "MCP",
    "앱",
    "웹 서비스",
    "모델",
    "오픈소스",
    "아이디어",
    "Claude Code",
    "Codex",
]
MAX_TAGS = 3
# 제목: 메모는 "~하기" 한 문장, 나머지는 "{대상} · {한 줄 정체}" (정체는 18자 이내)
SEP = " · "
MAX_HOOK = 18
# 홈 브리핑: 노트 데이터 끝 표시 뒤에 window.BRIEF = {...}; 한 줄로 들어간다
BRIEF_START = "// ===== 브리핑 시작 (note.py brief가 바꿉니다) ====="
BRIEF_END = "// ===== 브리핑 끝 ====="
BRIEF_FIELDS = {"title", "headline", "body", "themes", "next"}


def title_error(n):
    t = n.get("title", "")
    if n.get("type") == "메모":
        # "로고·브랜딩"처럼 붙여 쓴 가운뎃점은 허용하고, 띄어 쓴 구분자 " · "만 막는다
        if t.startswith("메모") or SEP in t:
            return "메모 제목은 '메모:' 접두사와 '·' 없이 아이디어 한 문장으로 씁니다"
        return None
    parts = t.split(SEP)
    if len(parts) != 2 or not all(p.strip() for p in parts):
        return f"제목은 '대상{SEP}한 줄 정체' 형식이어야 합니다"
    if re.search(r"[()]", parts[0]):
        return "대상 이름에 괄호 별칭을 붙이지 않습니다. 설명은 한 줄 정체로 옮깁니다"
    if len(parts[1]) > MAX_HOOK:
        return f"한 줄 정체는 {MAX_HOOK}자 이내여야 합니다 ({len(parts[1])}자)"
    return None


def split(html):
    """index.html을 (배열 앞, 배열 리터럴, 배열 뒤)로 나눈다."""
    s = html.index(START) + len("window.NOTES = ")
    e = html.index(END_MARK)
    e = html.rindex("];", s, e) + 1
    return html[:s], html[s:e], html[e:]


def load(literal):
    # 데이터는 JS 객체 리터럴(키에 따옴표 없음)이라 node로 평가해서 JSON으로 받는다.
    # 인자 길이 한도(ARG_MAX)에 걸리지 않게 리터럴은 stdin으로 넘긴다.
    # setEncoding이 없으면 청크 경계에서 한글(멀티바이트) 글자가 쪼개져 깨진다.
    js = "let s='';process.stdin.setEncoding('utf8');process.stdin.on('data',d=>s+=d).on('end',()=>process.stdout.write(JSON.stringify(eval('('+s+')'))))"
    out = subprocess.run(
        ["node", "-e", js], input=literal, capture_output=True, text=True, check=True
    )
    return json.loads(out.stdout)


# 문자열 안의 "</script>"나 "<!--"가 인라인 스크립트를 끊지 않도록 "<"를 이스케이프한다.
def q(v, **kw):
    return json.dumps(v, ensure_ascii=False, **kw).replace("<", "\\u003c")


def dump(notes):
    items = []
    for n in notes:
        lines = []
        for k in FIELDS + [k for k in n if k not in FIELDS]:
            if k not in n:
                continue
            v = n[k]
            if k == "points" and v:
                inner = ",\n".join(f"      {q(p)}" for p in v)
                lines.append(f"    {k}: [\n{inner}\n    ]")
            else:
                lines.append(f"    {k}: {q(v)}")
        items.append("  {\n" + ",\n".join(lines) + "\n  }")
    return "[\n" + ",\n".join(items) + "\n]"


def to_kst(iso):
    # 3.9의 fromisoformat은 "Z"를 못 읽으므로 바꿔 준다(3.11부터는 필요 없음)
    t = datetime.fromisoformat(iso.replace("Z", "+00:00"))  # noqa: FURB162
    return t.astimezone(KST).strftime("%Y-%m-%d %H:%M")


def check(html):
    scripts = re.findall(r"<script(?![^>]*\bsrc=)[^>]*>(.*?)</script>", html, re.DOTALL)
    if not scripts:
        sys.exit("검사할 인라인 스크립트를 찾지 못했습니다")
    with tempfile.NamedTemporaryFile(
        "w", suffix=".js", delete=False, encoding="utf-8"
    ) as f:
        f.write("\n".join(scripts))
    try:
        # 실패는 아래에서 returncode로 직접 처리한다
        r = subprocess.run(
            ["node", "--check", f.name], check=False, capture_output=True, text=True
        )
    finally:
        Path(f.name).unlink()
    if r.returncode:
        sys.exit("문법 오류:\n" + r.stderr)


def save(head, notes, tail):
    html = head + dump(notes) + tail
    check(html)
    # 쓰는 도중 끊겨도 index.html이 반쯤 잘리지 않게 임시 파일에 쓴 뒤 바꿔 끼운다.
    tmp = HTML.with_suffix(".html.tmp")
    tmp.write_text(html, encoding="utf-8")
    os.replace(tmp, HTML)


def main():
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    cmd, args = sys.argv[1], sys.argv[2:]
    html = HTML.read_text(encoding="utf-8")
    head, literal, tail = split(html)
    notes = load(literal)

    if cmd == "list":
        for n in notes:
            print(
                f"{n['id']} | {n['category']} › {n['subcategory']} | {n.get('addedAt', '')} | {n['title']}"
            )
        cats = sorted({f"{n['category']} › {n['subcategory']}" for n in notes})
        print("\n카테고리:", ", ".join(cats))

    elif cmd == "add":
        new = json.loads(Path(args[0]).read_text(encoding="utf-8"))
        new = new if isinstance(new, list) else [new]
        ids = {n["id"] for n in notes}
        now = datetime.now(KST).strftime("%Y-%m-%d %H:%M")
        for n in new:
            missing = [k for k in REQUIRED if not n.get(k)]
            if missing:
                sys.exit(f"{n.get('id', '?')}: 필수 필드 없음 {missing}")
            bad = [t for t in n.get("tags", []) if t not in TAGS]
            if bad or len(n.get("tags", [])) > MAX_TAGS:
                sys.exit(
                    f"{n['id']}: 태그는 {TAGS} 중 {MAX_TAGS}개까지 (잘못된 태그 {bad})"
                )
            err = title_error(n)
            if err:
                sys.exit(f"{n['id']}: {err} ({n['title']})")
            if n["id"] in ids:
                sys.exit(f"{n['id']}: 이미 있는 id입니다")
            ids.add(n["id"])
            created = n.pop("createdAt", None)
            n.setdefault("addedAt", to_kst(created) if created else now)
            if not re.fullmatch(r"\d{4}-\d{2}-\d{2} \d{2}:\d{2}", n["addedAt"]):
                sys.exit(
                    f"{n['id']}: addedAt은 YYYY-MM-DD HH:mm 형식이어야 합니다 ({n['addedAt']})"
                )
            n.setdefault("url", "")
        # 각 항목을 자기보다 오래된 첫 노트 앞에 끼워 최신순을 지킨다.
        # 시각 없이 날짜만 있는 옛 노트는 비교할 수 없어 건너뛴다.
        merged = list(notes)
        for n in sorted(new, key=lambda n: n["addedAt"]):
            at = next(
                (
                    i
                    for i, m in enumerate(merged)
                    if len(m.get("addedAt", "")) == 16 and m["addedAt"] <= n["addedAt"]
                ),
                len(merged),
            )
            merged.insert(at, n)
        save(head, merged, tail)
        print("추가:", ", ".join(n["id"] for n in new))

    elif cmd == "remove":
        unknown = set(args) - {n["id"] for n in notes}
        if unknown:
            sys.exit(f"없는 id: {sorted(unknown)}")
        save(head, [n for n in notes if n["id"] not in args], tail)
        print("삭제:", ", ".join(args))

    elif cmd == "retitle":
        # {id: 새 제목} JSON을 받아 제목만 바꾼다. id는 removed가 가리키므로 그대로 둔다.
        titles = json.loads(Path(args[0]).read_text(encoding="utf-8"))
        by_id = {n["id"]: n for n in notes}
        unknown = set(titles) - set(by_id)
        if unknown:
            sys.exit(f"없는 id: {sorted(unknown)}")
        for i, t in titles.items():
            by_id[i]["title"] = t
            err = title_error(by_id[i])
            if err:
                sys.exit(f"{i}: {err} ({t})")
        save(head, notes, tail)
        print("제목 변경:", len(titles), "개")

    elif cmd == "brief":
        # {title, headline, body, themes: [{title, text, ids}], next: [{text, id}]}
        b = json.loads(Path(args[0]).read_text(encoding="utf-8"))
        unknown_keys = set(b) - BRIEF_FIELDS - {"updatedAt"}
        if unknown_keys or not b.get("headline"):
            sys.exit(f"브리핑 필드는 {sorted(BRIEF_FIELDS)}이고 headline은 필수입니다")
        ids = {n["id"] for n in notes}
        refs = [i for t in b.get("themes", []) for i in t.get("ids", [])]
        refs += [x["id"] for x in b.get("next", []) if x.get("id")]
        bad = sorted(set(refs) - ids)
        if bad:
            sys.exit(f"없는 노트 id: {bad}")
        b["updatedAt"] = datetime.now(KST).strftime("%Y-%m-%d %H:%M")
        s, e = html.index(BRIEF_START) + len(BRIEF_START), html.index(BRIEF_END)
        new_html = html[:s] + f"\nwindow.BRIEF = {q(b)};\n" + html[e:]
        check(new_html)
        tmp = HTML.with_suffix(".html.tmp")
        tmp.write_text(new_html, encoding="utf-8")
        os.replace(tmp, HTML)
        print("브리핑 교체:", b["updatedAt"])

    elif cmd == "check":
        check(html)
        print("OK")

    else:
        sys.exit(__doc__)


if __name__ == "__main__":
    main()
