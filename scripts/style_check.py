#!/usr/bin/env python3
"""
Chinese Academic Prose Screening & AI-Pattern Discovery Tool (v2).
Zero external dependencies (Python 3.10+ standard library only).
Reads `.tex` or `.md` files without altering inputs, never estimates "AI probability",
and produces falsifiable reading leads ordered by evidence risk, structural lift,
and banned/inconsistent terminology.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import re
import sys
from collections import Counter, defaultdict
from dataclasses import astuple, dataclass
from difflib import SequenceMatcher
from itertools import combinations
from pathlib import Path
from statistics import median

HAN = r"[\u3400-\u4dbf\u4e00-\u9fff]"

WATCH = (
    "与 和 分别 均 其 亦 而 但 仍 仅 未 尚 可能 此外 从而 进而 "
    "表明 揭示 刻画 面向 依托 针对 结合 通过 采用 实现 进行 本文 方面 "
    "有效 显著 彻底 均未 仍需 还需 ； （ ？"
).split()

MASK = {
    "均": r"均匀|平均|均值|均方|均衡|均分",
    "仅": r"当且仅当|不仅",
    "其": r"其中|其他|其它|尤其|其余",
    "和": r"饱和|调和|总和|求和|平方和",
    "与": r"参与|赋与|与否",
    "未": r"未来",
}

SKIP = (
    r"figure\*?|table\*?|tabular\*?|tikzpicture|align\*?|equation\*?|gather\*?|"
    r"displaymath|verbatim|lstlisting|multline\*?|csuenabstract|csuacknowledgement|thebibliography"
)

STRONG = r"彻底|完全消除|均消除|一概|无一例外|必然|均恢复|最优|显著|始终|均保持"
LIMIT = (
    r"并不|不能|不得|不可(?!约)|并非|不代表|仅限|尚未|仍需|还需|尚待|"
    r"未能|未通过|未达到|未体现|无法|有待|只适用|可能|仅在|未验证"
)
CAUSAL = r"受限于|归因于|源于|导致|造成|所致"

BANNED_TERMS = [
    ("硬译:挂钟时间/耗时", r"挂钟(?:时间|耗时)"),
    ("硬译:墙上时间", r"墙上时间"),
    ("误译:空域 TF/SF", r"空域\s*TF/SF"),
    ("误译:TF/SF 门控", r"TF/SF\s*门控"),
    ("术语混用:过滤算子", r"过滤算子"),
    ("歧义词:核融合(建议内核融合)", r"(?<!内)核融合"),
    ("硬译:交织恒等式(建议缠绕恒等式)", r"交织恒等式"),
    ("术语不统一:抑止伪模/伪解(建议抑制)", r"(?:抑止伪模|抑止伪解|伪模抑止)"),
    ("术语不统一:伪模态(建议伪模)", r"伪模态"),
    ("术语缩略:弱矩(建议弱梯度矩)", r"弱矩(?:漂移|约束|守恒)"),
    ("AI套话:进一步地", r"进一步地"),
    ("AI套话:明晰了", r"明晰了"),
    ("AI模板:提供理论和文献支撑", r"提供理论(?:和|与)文献支撑"),
    ("AI模板:可沿三个方向深入推进", r"可沿三个方向深入推进"),
]

MATH = re.compile(r"(?<!\\)\$(?:\\.|[^$\\])*(?<!\\)\$|\\\(.*?\\\)", re.S)


def han(s: str) -> int:
    return len(re.findall(HAN, s))


def clean(s: str) -> str:
    s = re.sub(r"(?<=[\u3400-\u4dbf\u4e00-\u9fff])\n(?=[\u3400-\u4dbf\u4e00-\u9fff])", "", s)
    s = MATH.sub("□", s)
    s = re.sub(r"\\(?:cite\w*|(?:auto|eq|page)?ref|url)(?:\[[^\]]*\])*\{[^{}]*\}", "◇", s)
    s = re.sub(r"\\(?:label|hspace|vspace|zihao)\*?\{[^{}]*\}", "", s)
    s = re.sub(r"\\[A-Za-z@]+\*?|[{}~]|\\(?=[_%])", "", s)
    return re.sub(r"\s+", " ", s).strip()


@dataclass(frozen=True)
class Sent:
    doc: str
    chapter: str
    section: str
    para: int
    line: str
    text: str


def _split_sentences(joined: str, ns: tuple[int, ...], doc: str, chapter: str, section: str, para: int) -> list[Sent]:
    out: list[Sent] = []
    for m in re.finditer(r"[^。！？]+[。！？]*", joined):
        piece = m[0]
        text = clean(piece)
        if not han(text):
            continue
        begin = joined.count("\n", 0, m.start() + len(piece) - len(piece.lstrip()))
        end = joined.count("\n", 0, m.start() + len(piece.rstrip()))
        where = str(ns[begin]) if begin == end else f"{ns[begin]}-{ns[end]}"
        out.append(Sent(doc, chapter, section, para, where, text))
    return out


def extract_tex(doc: str, raw: str):
    """Extract clean Chinese sentences with exact line ranges from a LaTeX file."""
    chapter = sec = para = 0
    abstract = False
    skip: str | None = None
    buf: list[tuple[int, str]] = []
    has_chapter_cmd = "\\chapter{" in raw

    def flush():
        nonlocal para
        if not buf:
            return []
        para += 1
        ns, parts = zip(*buf)
        buf.clear()
        ch_label = "摘要" if abstract else str(chapter)
        sec_label = "摘要" if abstract else f"{chapter}.{sec}"
        return _split_sentences("\n".join(parts), ns, doc, ch_label, sec_label, para)

    for i, line in enumerate(raw.splitlines(), 1):
        s = re.split(r"(?<!\\)%", line, maxsplit=1)[0].strip()
        if skip:
            if skip in s:
                skip = None
            continue
        if s.startswith((r"\begin{csucnabstract}", r"\begin{abstract}")):
            abstract = True
            continue
        if s.startswith((r"\end{csucnabstract}", r"\end{abstract}")):
            yield from flush()
            abstract = False
            continue
        if s.startswith((r"\bibliography{", r"\begin{csuacknowledgement}")):
            break
        if s.startswith(r"\chapter{") or (not has_chapter_cmd and s.startswith(r"\section{")):
            yield from flush()
            chapter += 1
            sec = 0
            continue
        if not chapter and not abstract:
            if s.startswith(r"\begin{document}") and not has_chapter_cmd and r"\section{" not in raw:
                chapter = 1
            else:
                continue
        if re.match(r"\\(?:input|include)\{", s):
            # Ignore common preamble style inputs already above \chapter; stop on body splits
            if chapter or abstract:
                raise ValueError(f"{doc} L{i} 正文包含分文件 ({s})，请展开或合并后检查")
            continue
        env = re.match(r"\\begin\{(" + SKIP + r")\}", s)
        if env or s.startswith((r"\[", "$$")):
            name = env[1] if env else ""
            close = (r"\end{" + name + "}") if env else (r"\]" if s.startswith(r"\[") else "$$")
            if re.match(r"figure|table|tabular|tikz|verbatim|lstlisting|csu|thebibliography", name):
                yield from flush()
            elif buf:
                buf.append((i, "□"))
            tail = s[env.end() if env else 2 :]
            if close not in tail:
                skip = close
            continue
        if not s and line.strip().startswith("%"):
            continue
        if not s or re.match(r"\\(?:begin|end|(?:sub)*section\*?|chapter\*|clearpage|newpage|par)\b", s):
            yield from flush()
            if s.startswith(r"\section{"):
                sec += 1
            continue
        if s.startswith(r"\item"):
            yield from flush()
            s = s[5:].strip()
        if s:
            buf.append((i, s))

    if skip or abstract:
        raise ValueError(f'{doc} 环境未闭合: {skip or "摘要"}')
    yield from flush()


def extract_md(doc: str, raw: str):
    """Extract clean Chinese sentences from a Markdown file by headings and paragraphs."""
    chapter = sec = para = 0
    in_fence = False
    buf: list[tuple[int, str]] = []

    def flush():
        nonlocal para
        if not buf:
            return []
        para += 1
        ns, parts = zip(*buf)
        buf.clear()
        ch_label = str(chapter or 1)
        sec_label = f"{chapter or 1}.{sec}"
        return _split_sentences("\n".join(parts), ns, doc, ch_label, sec_label, para)

    for i, line in enumerate(raw.splitlines(), 1):
        s = line.strip()
        if s.startswith("```"):
            yield from flush()
            in_fence = not in_fence
            continue
        if in_fence:
            continue
        if s.startswith("# "):
            yield from flush()
            chapter += 1
            sec = 0
            continue
        if s.startswith("## "):
            yield from flush()
            sec += 1
            continue
        if not s or s.startswith("---"):
            yield from flush()
            continue
        s = re.sub(r"^[-*+]\s+|^\d+\.\s+|^>\s*", "", s)
        s = re.sub(r"\*\*([^*]+)\*\*", r"\1", s)
        s = re.sub(r"`([^`]+)`", "□", s)
        if s:
            buf.append((i, s))
    if in_fence:
        raise ValueError(f"{doc} 代码块 ``` 未闭合")
    yield from flush()


def extract(doc: str, raw: str, suffix: str = ".tex"):
    if suffix.lower() == ".md":
        yield from extract_md(doc, raw)
    else:
        yield from extract_tex(doc, raw)


def spans(rows) -> str:
    return " ".join(dict.fromkeys(f"{r.doc}/L{r.line}" for r in rows))


def grams(text: str, n: int) -> set[str]:
    return {text[i : i + n] for i in range(len(text) - n + 1)}


def discover(rows: list[Sent]):
    """Dictionary-free discovery of repeated 2-10 Hanzi spans across >=3 sentences & >=2 paragraphs."""
    hits: dict[str, set[int]] = defaultdict(set)
    for i, r in enumerate(rows):
        for part in re.findall(HAN + r"{2,}", r.text):
            for n in range(2, min(len(part), 10) + 1):
                for g in grams(part, n):
                    hits[g].add(i)
    keep: dict[tuple[int, ...], list[str]] = defaultdict(list)
    for g in sorted(hits, key=lambda s: (-len(s), s)):
        ids = tuple(sorted(hits[g]))
        if len(ids) < 3 or any(g in k for k in keep[ids]):
            continue
        keep[ids].append(g)
        rr = [rows[i] for i in ids]
        if len({r.para for r in rr}) < 2:
            continue
        cnt = Counter(r.chapter for r in rr)
        peak, n = cnt.most_common(1)[0]
        yield [rr[0].doc, g, len(rr), len(cnt), peak, n, spans(rr)]


def filtered(text: str, k: str) -> int:
    return re.sub(MASK[k], " ", text).count(k) if k in MASK else text.count(k)


def distribution(doc: str, rows: list[Sent]):
    body = [r for r in rows if r.chapter != "摘要"]
    for area in ["正文"] + list(dict.fromkeys(r.chapter for r in rows)):
        region = body if area == "正文" else [r for r in rows if r.chapter == area]
        if not region:
            continue
        text = "\n".join(r.text for r in region)
        n = han(text)
        if n == 0:
            continue
        other = "\n".join(r.text for r in body if r.chapter != area)
        den = han(other)
        for k in WATCH:
            c = filtered(text, k)
            b = filtered(other, k)
            eligible = area not in ("正文", "摘要") and n >= 300 and den >= 300
            lift = ((c + 0.5) / (n + 1)) / ((b + 0.5) / (den + 1)) if eligible else None
            yield [
                doc,
                area,
                n,
                len(region),
                k,
                text.count(k),
                c,
                round(1000 * c / n, 2),
                b if eligible else "",
                den if eligible else "",
                round(lift, 2) if eligible else "",
                "回读" if eligible and c >= 4 and lift >= 2 else "",
                spans([r for r in region if filtered(r.text, k)]),
            ]


def signals(doc: str, rows: list[Sent]):
    def flag(kind: str, why: str, rr: list[Sent]):
        return [doc, kind, why, spans(rr), " ｜ ".join(r.text for r in rr)]

    body = [r for r in rows if r.chapter != "摘要"] or rows

    # 1. 同形短分句（自动发现带数值/符号槽的模板）
    slots: dict[str, list[Sent]] = defaultdict(list)
    for r in body:
        for part in re.split(r"[，。；！？：]", r.text):
            frame = re.sub(r"[A-Za-z0-9_./+-]+", "□", part)
            frame = re.sub(r"\s+", "", frame)
            if "□" in frame and han(frame) >= 2:
                slots[frame].append(r)
    for frame, rr in slots.items():
        if len({r.para for r in rr}) >= 3:
            yield flag("同形分句", f"{frame}×{len(rr)}", rr)

    # 2. 重复带数值句式（5-13字符窗口，至少2个□与3个汉字）
    bins: dict[str, set[int]] = defaultdict(set)
    for i, r in enumerate(body):
        frame = re.sub(r"[A-Za-z0-9_./+-]+", "□", r.text)
        frame = re.sub(r"\s+", "", frame)
        for part in re.findall(r"[\u3400-\u9fff□、]+", frame):
            for n in range(5, min(13, len(part)) + 1):
                for g in grams(part, n):
                    if g.count("□") >= 2 and han(g) >= 3:
                        bins[g].add(i)
    longer: dict[tuple[int, ...], list[str]] = defaultdict(list)
    for g in sorted(bins, key=lambda k: (-len(k), k)):
        ids = tuple(sorted(bins[g]))
        if len(ids) < 3 or any(g in t for t in longer[ids]):
            continue
        rr = [body[i] for i in ids]
        if len({r.para for r in rr}) >= 2:
            yield flag("重复带数值句式", f"{g}×{len(rr)}", rr)
            longer[ids].append(g)

    # 3. 证据风险、限定叠加、句长P90、密集括注
    sizes = sorted(han(r.text) for r in body)
    q90 = sizes[(len(sizes) * 9 - 1) // 10] if sizes else 75
    q90 = max(q90, 50)
    groups: dict[int, list[Sent]] = defaultdict(list)
    for r in rows:
        t = r.text
        groups[r.para].append(r)
        emph = re.findall(STRONG, t)
        cues = re.findall(LIMIT, t)
        if emph:
            yield flag("结论强度", "、".join(emph), [r])
        if cues:
            yield flag("限定叠加" if len(cues) > 1 else "限定待核", "、".join(cues), [r])
        if re.search(CAUSAL, t):
            yield flag("因果待核", "核对对照试验或文献归因", [r])
        if t.count("分别") > 1 or (t.count("分别") and t.count("□") >= 5):
            yield flag("配对关系", f"分别×{t.count('分别')}，公式×{t.count('□')}", [r])
        if han(t) >= q90 and (t.count("，") >= 3 or "；" in t or t.count("的") >= 3):
            yield flag("长并列句", f"{han(t)} 字，正文 P90={q90}", [r])
        if t.count("；") >= 2 or t.count("（") >= 3:
            yield flag("分号或括注密集", f"分号×{t.count('；')}，左括号×{t.count('（')}", [r])

    for rr in groups.values():
        if sum(r.text.count("分别") for r in rr) >= 3:
            yield flag("密集报数", "同段至少三次分别", rr)
        for k in ["分别", "本文", "同时", "进一步", "表明", "采用", "通过", "实现", "从而", "因此", "可见"]:
            count = sum(r.text.count(k) for r in rr)
            if count >= 2 and sum(k in r.text for r in rr) > 1:
                yield flag("同段复用", f"{k}×{count}", rr)

    # 4. 同节句首、句尾与标题尾自动发现
    frames: dict[tuple[str, str, str], list[Sent]] = defaultdict(list)
    for r in rows:
        t = re.sub(r"[A-Za-z0-9_./+-]+|[◇□]+", "□", r.text)
        t = re.sub(r"\s+", "", t).strip("。！？")
        title, sep, rest = t.partition("：")
        if sep and len(title) <= 24:
            if han(title[-2:]) >= 2:
                frames[r.section, "标题尾", title[-2:]].append(r)
            t = rest
        for n in range(2, min(8, len(t)) + 1):
            for role, k in [("句首", t[:n]), ("句尾", t[-n:])]:
                if han(k) >= 2 and not re.search("[，；、]", k):
                    frames[r.section, role, k].append(r)
    seen: set[tuple[str, tuple[Sent, ...]]] = set()
    for (sec, role, k), rr in sorted(frames.items(), key=lambda it: -len(it[0][-1])):
        sig = (role, tuple(rr))
        if len(rr) >= 3 and sig not in seen:
            seen.add(sig)
            yield flag(f"同节{role}", f"{sec} {k}×{len(rr)}", rr)


def similar(rows: list[Sent]):
    texts = ["".join(re.findall(HAN, r.text)) for r in rows]
    pairs = [grams(t, 2) for t in texts]
    for i, j in combinations(range(len(rows)), 2):
        if min(len(texts[i]), len(texts[j])) < 12:
            continue
        dice = 2 * len(pairs[i] & pairs[j]) / (len(pairs[i]) + len(pairs[j]))
        if dice < 0.27:
            continue
        m = SequenceMatcher(None, texts[i], texts[j], autojunk=False).find_longest_match()
        if dice >= 0.45 or m.size >= 7:
            yield [round(dice, 3), spans([rows[i]]), spans([rows[j]]), texts[i][m.a : m.a + m.size], rows[i].text, rows[j].text]


def term_alerts(doc: str, raw: str, is_tex: bool):
    for i, line in enumerate(raw.splitlines(), 1):
        if is_tex and line.lstrip().startswith("%"):
            continue
        for label, pat in BANNED_TERMS:
            if re.search(pat, line):
                yield [doc, f"L{i}", label, line.strip()[:120]]


def save_csv(folder: Path, file: str, header: str, rows):
    with (folder / f"{file}.csv").open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(header.split())
        writer.writerows(rows)


def digest(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def doc_id_for(path: Path, idx: int) -> str:
    stem = path.parent.name if path.name in ("main.tex", "README.md") else path.stem
    return stem or f"doc{idx + 1}"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("files", nargs="+", type=Path, help="Input .tex or .md file(s)")
    parser.add_argument("--out", type=Path, help="Write full audit CSV bundle into a new output directory")
    parser.add_argument("--previous", type=Path, help="Previous --out directory (requires identical script SHA-256)")
    args = parser.parse_args()

    if args.previous and not args.out:
        parser.error("--previous requires --out")

    info: dict = {"script": digest(Path(__file__).read_bytes()), "sources": {}}
    corpus: dict[str, list[Sent]] = {}
    alerts = []

    for idx, path in enumerate(args.files):
        if not path.exists():
            print(f"Error: file not found: {path}", file=sys.stderr)
            return 1
        raw_bytes = path.read_bytes()
        doc = doc_id_for(path, idx)
        raw_text = raw_bytes.decode("utf-8-sig")
        rows = list(extract(doc, raw_text, path.suffix))
        info["sources"][str(path)] = digest(raw_bytes)
        corpus[doc] = rows
        alerts.extend(term_alerts(doc, raw_text, path.suffix.lower() != ".md"))

    dist = [row for d, rr in corpus.items() for row in distribution(d, rr)]
    sig_rows = [row for d, rr in corpus.items() for row in signals(d, rr)]
    disc_rows = sorted(
        (x for rr in corpus.values() for x in discover([r for r in rr if r.chapter != "摘要"] or rr)),
        key=lambda x: (x[0], -x[2], -len(x[1]), x[1]),
    )
    all_rows = sum(corpus.values(), [])
    sim_rows = sorted(similar(all_rows), reverse=True)

    delta = []
    if args.previous:
        prev_ver = json.loads((args.previous / "版本.json").read_text(encoding="utf-8"))
        if prev_ver["script"] != info["script"]:
            parser.error("脚本 SHA-256 不一致，请用同一版本重跑新旧源码后再对比")
        info["previous_sources"] = prev_ver["sources"]
        with (args.previous / "分布.csv").open(encoding="utf-8-sig", newline="") as f:
            past = {(r[0], r[1], r[4]): r for r in list(csv.reader(f))[1:]}
        for d, area, n, _, k, _, c, rate, *_ in dist:
            prior = past.get((d, area, k))
            if prior:
                delta.append([d, area, k, prior[2], n, prior[6], c, prior[7], rate, round(rate - float(prior[7]), 2)])

    if args.out:
        args.out.mkdir(parents=True, exist_ok=False)
        (args.out / "版本.json").write_text(json.dumps(info, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        save_csv(args.out, "句段", "文档 章 节 段号 行号 清理后句子", map(astuple, all_rows))
        save_csv(
            args.out,
            "分布",
            "文档 分区 汉字数 句段数 子串 原始次数 校正次数 每千汉字 其余章次数 其余章汉字 平滑倍率 提示 命中位置",
            dist,
        )
        save_csv(args.out, "重复片段", "文档 片段 命中句数 章数 最多章 该章句数 位置", disc_rows)
        save_csv(args.out, "回读", "文档 项目 依据 位置 清理后句段", sig_rows)
        save_csv(args.out, "相似句", "Dice 位置一 位置二 去除非汉字后的最长共同串 句一 句二", sim_rows)
        save_csv(args.out, "术语告警", "文档 行号 类型 原文摘录", alerts)
        if args.previous:
            save_csv(args.out, "版本变化", "文档 分区 子串 旧汉字 新汉字 旧次数 新次数 旧每千汉字 新每千汉字 千字差", delta)
        print(f"Written CSV bundle to {args.out}")

    # Terminal concise summary
    for d, rr in corpus.items():
        print(f"=== {d} ===")
        for area in ("正文", "摘要"):
            sub = [r for r in rr if (r.chapter == "摘要") == (area == "摘要")]
            if not sub:
                continue
            lens = [han(r.text) for r in sub]
            joined = "\n".join(r.text for r in sub)
            n_h = sum(lens)
            yu_c, he_c = filtered(joined, "与"), filtered(joined, "和")
            fb_c, jun_c = filtered(joined, "分别"), filtered(joined, "均")
            semi_c, par_c = joined.count("；"), joined.count("（")
            print(
                f"  [{area}] 句段={len(sub)}, 汉字={n_h}, 中位句长={median(lens):.1f}字 | "
                f"校正与={yu_c}({1000*yu_c/max(n_h,1):.2f}‰), 和={he_c}({1000*he_c/max(n_h,1):.2f}‰), "
                f"与:和={yu_c/max(he_c,0.1):.2f} | 校正均={jun_c}, 分别={fb_c}, 分号={semi_c}, 左括号={par_c}"
            )
        lifts = [row for row in dist if row[0] == d and row[11] == "回读"]
        if lifts:
            print("  [章节集中度>=2x]: " + "; ".join(f"第{r[1]}章 '{r[4]}'×{r[6]} ({r[10]}x)" for r in lifts[:10]))

    print(f"\n[线索统计] 风险与句式线索={len(sig_rows)} 条, 重复片段={len(disc_rows)} 项, 相似句={len(sim_rows)} 对, 术语/AI告警={len(alerts)} 条")
    for doc, kind, why, where, preview in sig_rows[:12]:
        print(f"  - [{kind}] ({why}) {where}: {preview[:70]}")
    for doc, ln, label, preview in alerts[:10]:
        print(f"  ! [{label}] {doc}/{ln}: {preview}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
