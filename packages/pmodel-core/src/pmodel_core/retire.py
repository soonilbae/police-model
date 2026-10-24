# SPDX-License-Identifier: Apache-2.0
"""은퇴 점검(설계 §6.3 「판 번호와 은퇴」, D2-0059⑤) — 지우기 전에 계보가 끊기는지 본다. **지우지 않는다.**

은퇴할 산출물(content_id)을 parents 로 가리키는 산출물이 같은 output 루트에 남아 있으면 은퇴하지 않는다.
점검은 `<output>/<도구>/<이름>/<id>/manifest.json` 을 전부 훑는다(밑줄로 시작하는 `_tmp-*`·`_partial`·`_index`
같은 디렉터리는 산출물이 아니므로 건너뜀). 읽지 못한 manifest·장부는 「가리키지 않음」으로 치지 않고 따로 보고한다.
디렉터리는 없고 이름 디렉터리의 판 번호 장부(`_versions.jsonl`)에만 남은 content_id 는 「이미 은퇴됨(vN)」이다.
은퇴 = `<id>/` 를 `<output>/_retired/<도구>/<이름>/` 로 옮기는 것(설계 §7, D2-0071 ⑤) — 옮기기와 최종 삭제는 사람이 한다.
`_retired/` 는 밑줄 디렉터리라 이 훑기에서 빠진다. 대상이 `_runs/<단계>/<원천>/status.json` 이 가리키는 산출물(마지막
실행이 쓰거나 재사용한 것 = 「지금 쓰는 산출물」)이면 옮기지 않는다(끝 코드 4, 옮기기 명령 줄 없음) — `--allow-current` 를
주면 경고와 함께 통과시킨다. 자식이 지금 쓰는 산출물이면 자식 줄에 표시만 한다(자식이 있으면 어차피 막힘).
`<output>/_retired/<도구>/<이름>/<id>` 경로를 주면 이미 은퇴한 자리다(끝 코드 3, 되살리는 명령만 보여 줌).

    uv run --offline python -m pmodel_core.retire <content_id | 산출물 디렉터리> [--output <output_dir>] [--allow-current]

output 루트: `--output` → 인자가 산출물 디렉터리(`<output>/<도구>/<이름>/<id>`)면 그 세 단계 위 → pmodel.toml·PMODEL_OUTPUT.

끝 코드는 EXIT_CODES(argparse epilog 에도 그대로).
"""
from __future__ import annotations

import argparse
import json
import sys
from dataclasses import dataclass, field
from pathlib import Path

from pmodel_core import manifest as mf
from pmodel_core.config import load_settings
from pmodel_core.errors import ConfigError


@dataclass(frozen=True)
class Child:
    path: Path
    role: str


@dataclass
class RetireCheck:
    content_id: str
    targets: list[Path] = field(default_factory=list)      # 이 content_id 의 산출물 디렉터리
    children: list[Child] = field(default_factory=list)    # 이것을 parents 로 가리키는 산출물
    unreadable: list[Path] = field(default_factory=list)   # manifest·장부를 읽지 못한 자리
    retired: list[tuple[Path, int]] = field(default_factory=list)  # 디렉터리 없이 장부에만 남은 (이름 디렉터리, vN)
    current: dict[Path, list[str]] = field(default_factory=dict)  # 대상·자식 → 그것을 가리키는 status.json(output 기준)
    status_unreadable: list[Path] = field(default_factory=list)   # 읽지 못한 status.json(표시만 — 막지 않음)

    @property
    def ok(self) -> bool:
        return bool(self.targets) and not self.children and not self.unreadable

    @property
    def already_retired(self) -> bool:
        """대상 디렉터리는 없고 장부에만 있다 — 옮길 것이 없다(자식이 남았는지는 children 이 말한다)."""
        return not self.targets and bool(self.retired)

    @property
    def target_in_use(self) -> bool:
        """대상이 지금 쓰는 산출물이다(status.json 이 가리킴) — 끝 코드 4."""
        return any(d in self.current for d in self.targets)


RUNS_DIR = "_runs"
RETIRED_DIR = "_retired"

#: 끝 코드 표 — `--help` epilog·docs/tools/spine.md 「은퇴 점검」과 같은 문구.
EXIT_CODES = (
    (0, "옮겨도 계보가 안 끊김(옮기기 명령 줄을 보여 줌 — 옮기기는 사람)"),
    (1, "막힘(자식 있음 — 자식부터; 대상이 없거나 읽지 못한 manifest·장부가 있어도 막힘)"),
    (2, "입력 오류(인자·output 루트를 정할 수 없음)"),
    (3, "이미 은퇴됨(옮길 것이 없다 — 장부에만 남은 판, 또는 _retired/ 아래 경로)"),
    (4, "지금 쓰는 산출물(_runs/…/status.json 이 가리킴 — 옮기지 않는다; --allow-current 로만 통과)"),
)


def retired_home(output_dir: Path, artifact_dir: Path) -> Path:
    """은퇴한 `<id>/` 가 옮겨 갈 이름 디렉터리 `<output>/_retired/<도구>/<이름>/`."""
    tool, name = Path(artifact_dir).parts[-3:-1]
    return Path(output_dir) / RETIRED_DIR / tool / name


def current_runs(output_dir: Path) -> tuple[dict[tuple[str, ...], list[str]], list[Path]]:
    """`_runs/<단계>/<키>/status.json` 의 값 중 산출물 경로(끝이 `<도구>/<이름>/<id 12자>`) → 그 status.json 들.

    경로는 끝 세 조각으로 맞춘다 — status.json 의 절대경로가 다른 기계·옮긴 루트의 것이어도 같은 산출물을 가리킨다.
    """
    found: dict[tuple[str, ...], list[str]] = {}
    bad: list[Path] = []
    runs = Path(output_dir) / RUNS_DIR
    if not runs.is_dir():
        return found, bad
    for st in sorted(runs.glob("*/*/status.json")):
        try:
            doc = json.loads(st.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            bad.append(st)
            continue
        if not isinstance(doc, dict):
            bad.append(st)
            continue
        for v in doc.values():
            parts = Path(v).parts if isinstance(v, str) else ()
            if len(parts) >= 3 and len(parts[-1]) == mf.ID_DIR_LEN and all(c in "0123456789abcdef" for c in parts[-1]):
                rel = st.relative_to(output_dir).as_posix()
                if rel not in found.setdefault(parts[-3:], []):
                    found[parts[-3:]].append(rel)
    return found, bad


def _subdirs(d: Path) -> list[Path]:
    return sorted(p for p in d.iterdir() if p.is_dir() and not p.name.startswith("_"))


def _name_dirs(output_dir: Path):
    for tool in _subdirs(output_dir):
        yield from _subdirs(tool)


def _artifact_dirs(output_dir: Path):
    for name in _name_dirs(output_dir):
        for d in _subdirs(name):
            if (d / mf.MANIFEST_NAME).exists():
                yield d


def retire_check(output_dir: Path, content_id: str) -> RetireCheck:
    if not mf.is_content_id(content_id):
        raise ValueError(f"content_id 형식이 아니다: {content_id!r}")
    r = RetireCheck(content_id)
    for d in _artifact_dirs(Path(output_dir)):
        try:
            m = json.loads((d / mf.MANIFEST_NAME).read_text(encoding="utf-8"))
            parents = m["parents"]
            refs = [(p["role"], p["content_id"]) for p in parents]
        except (OSError, ValueError, KeyError, TypeError):
            r.unreadable.append(d)
            continue
        if m.get("content_id") == content_id:
            r.targets.append(d)
        r.children += [Child(d, role) for role, cid in refs if cid == content_id]
    if not r.targets:  # 디렉터리가 없으면 장부에서 찾는다 — 이미 은퇴한 판과 처음 보는 값을 가른다
        for name in _name_dirs(Path(output_dir)):
            try:
                rows = mf.read_versions(name)
            except mf.ManifestError:
                r.unreadable.append(name / mf.VERSIONS_LEDGER)
                continue
            r.retired += [(name, row["version"]) for row in rows if row["content_id"] == content_id]
    cur, r.status_unreadable = current_runs(Path(output_dir))
    for d in [*r.targets, *(c.path for c in r.children)]:
        if d.parts[-3:] in cur:
            r.current[d] = cur[d.parts[-3:]]
    return r


class _InputError(Exception):
    """끝 코드 2 — 인자나 output 루트를 정할 수 없다."""


def _retired_place(target: str) -> Path | None:
    """`<output>/_retired/<도구>/<이름>/<id>` 꼴(끝에서 넷째 조각이 `_retired`)이면 그 경로, 아니면 None."""
    if mf.is_content_id(target):
        return None
    d = Path(target).resolve()
    return d if len(d.parts) >= 5 and d.parts[-4] == RETIRED_DIR else None


def _resolve_target(target: str, output: str | None) -> tuple[str, Path]:
    """(content_id, output 루트). 산출물 디렉터리를 주면 루트는 그 세 단계 위(`<output>/<도구>/<이름>/<id>`)."""
    if mf.is_content_id(target):
        if output:
            return target, Path(output)
        try:
            return target, load_settings().output_dir
        except ConfigError as e:
            first = str(e).splitlines()[0]
            raise _InputError(f"output 루트를 pmodel.toml·PMODEL_OUTPUT 에서 정하지 못했다 — {first}\n"
                              f"  --output <output_dir> 를 주거나, content_id 대신 산출물 디렉터리 경로를 준다.") from e
    d = Path(target).resolve()
    m = mf.read_manifest(d) if d.is_dir() else None
    if m is not None and mf.is_content_id(m.get("content_id")):
        cid = m["content_id"]
    else:  # 지운 디렉터리 경로를 주었으면 이름 디렉터리 장부에서 <id>(content_id 앞 12자)를 찾는다
        hits = []
        if d.parent.is_dir() and len(d.name) == mf.ID_DIR_LEN:
            try:
                hits = sorted({row["content_id"] for row in mf.read_versions(d.parent)
                               if row["content_id"][len(mf.CONTENT_ID_PREFIX):].startswith(d.name)})
            except mf.ManifestError as e:
                raise _InputError(f"판 번호 장부를 읽지 못했다: {e}") from e
        if len(hits) != 1:
            raise _InputError(f"산출물 디렉터리가 아니다(manifest.json 없음, 장부에도 없음): {target}\n"
                              f"  content_id(merkle:sha256:…) 또는 <output>/<도구>/<이름>/<id> 경로를 준다.")
        cid = hits[0]
    if output:
        return cid, Path(output)
    if len(d.parents) < 3 or (m is not None and m.get("name") != d.parent.name):
        raise _InputError(f"경로가 <output>/<도구>/<이름>/<id> 꼴이 아니라 output 루트를 알 수 없다: {d}\n"
                          f"  --output <output_dir> 를 준다.")
    return cid, d.parents[2]


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m pmodel_core.retire", description="은퇴 점검(옮기거나 지우지 않음)",
                                 formatter_class=argparse.RawDescriptionHelpFormatter,
                                 epilog="끝 코드:\n" + "\n".join(f"  {c}  {t}" for c, t in EXIT_CODES))
    ap.add_argument("target", help="content_id(merkle:sha256:…) 또는 산출물 디렉터리 <output>/<도구>/<이름>/<id>")
    ap.add_argument("--output", help="output 루트(없으면 산출물 디렉터리의 세 단계 위, content_id 면 pmodel.toml·PMODEL_OUTPUT)")
    ap.add_argument("--allow-current", action="store_true",
                    help="지금 쓰는 산출물(status.json 이 가리킴)이어도 통과시킨다(경고를 낸다)")
    a = ap.parse_args(argv)
    gone = _retired_place(a.target)
    if gone is not None:
        tool, name = gone.parts[-3:-1]
        back = (Path(a.output) if a.output else gone.parents[3]) / tool / name
        sys.stdout.write(f"이미 은퇴한 자리다({gone}) — 옮길 것이 없다. 되살리려면 `mv {gone} {back}/`\n")
        return 3
    try:
        cid, out = _resolve_target(a.target, a.output)
        if not out.is_dir():
            raise _InputError(f"output 루트가 디렉터리가 아니다: {out}")
    except _InputError as e:
        sys.stderr.write(f"은퇴 점검을 시작하지 못했다: {e}\n")
        return 2
    r = retire_check(out, cid)
    say = sys.stdout.write
    stop = r.target_in_use and not a.allow_current  # 끝 코드 4 — 아래 맺음 줄이 status.json 을 말하므로 주의 줄은 생략
    say(f"은퇴 점검 {cid}  (output {out})\n")
    for d in r.targets:
        say(f"  대상: {d}\n")
        for st in ([] if stop else r.current.get(d, [])):
            say(f"    주의: 지금 쓰는 산출물이다 — {st} 이 가리킴(마지막 실행이 쓰거나 재사용)\n")
    for name, v in r.retired:
        moved = out / RETIRED_DIR / name.parent.name / name.name / cid[len(mf.CONTENT_ID_PREFIX):][:mf.ID_DIR_LEN]
        where = f", 옮겨 둔 자리 {moved}" if moved.is_dir() else ", 디렉터리 없음"
        say(f"  이미 은퇴됨: {name}  (장부 v{v}{where})\n")
    for c in r.children:
        say(f"  자식: {c.path}  (role {c.role}){' (지금 쓰는 산출물 — status.json 이 가리킴)' if c.path in r.current else ''}\n")
    for d in r.unreadable:
        say(f"  읽지 못함: {d}\n")
    for st in r.status_unreadable:
        say(f"  참고: status.json 을 읽지 못해 지금 쓰는 산출물인지 모른다: {st}\n")
    if stop:
        sts = ", ".join(st for d in r.targets for st in r.current.get(d, []))
        say(f"  지금 쓰는 산출물이다 — {sts} 이 가리킴(마지막 실행이 쓰거나 재사용). 옮기지 않는다.\n"
            f"  그래도 옮기려면 --allow-current 를 붙여 다시 점검한다(옮긴 뒤 다음 실행은 새로 만들거나 다시 찾는다).\n")
        return 4
    if r.ok:
        if r.target_in_use:
            say("  경고: 지금 쓰는 산출물을 --allow-current 로 통과시킨다 — 옮기면 status.json 이 없는 경로를 가리킨다"
                "(다음 실행은 새로 만들거나 다시 찾는다).\n")
        say("  통과 — 이 산출물을 parent 로 가리키는 산출물이 없다.\n"
            "  은퇴는 사람이 한다: 그 <id>/ 를 _retired 로 옮긴다(_versions.jsonl 장부 줄은 남긴다, 최종 삭제도 사람).\n")
        for d in r.targets:
            home = retired_home(out, d)
            say(f"    mkdir -p {home} && mv {d} {home}/\n")
        return 0
    if r.already_retired and not r.children and not r.unreadable:
        say("  이미 은퇴됨 — 옮길 것이 없다(장부 줄은 번호 보존용으로 그대로 둔다).\n")
        return 3
    if r.children:
        why = ("자식이 있다(함께 은퇴하거나 그대로 둔다)" if r.targets
               else "이미 은퇴한 판을 아직 가리키는 자식이 있다(계보가 끊겨 있다 — 자식도 은퇴하거나 대상을 다시 만든다)")
    elif r.unreadable:
        why = "읽지 못한 manifest·장부가 있어 끊김 여부를 확정할 수 없다"
    else:
        why = "대상이 이 output 에 없다(장부에도 없음 — content_id 와 --output 을 확인한다)"
    say(f"  막힘 — {why}.\n")
    return 1


if __name__ == "__main__":
    sys.exit(main())
