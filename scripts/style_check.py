#!/usr/bin/env python3
"""
Chinese Computational Electromagnetics & Numerical PDE Academic Style Checker.
Checks `.tex` or `.md` files against quantitative benchmarks from zh-cem-academic-writing-style.
Zero external dependencies (Python 3 standard library only).
"""

import argparse
import pathlib
import re
import sys

MONITOR_WORDS = ["与", "和", "分别", "均", "其", "亦", "仍", "仅", "并", "对比", "开展", "实现"]
BANNED_TERMS = [
    ("挂钟时间/耗时", r"挂钟(?:时间|耗时)"),
    ("墙上时间", r"墙上时间"),
    ("空域 TF/SF", r"空域\s*TF/SF"),
    ("TF/SF 门控", r"TF/SF\s*门控"),
    ("过滤算子", r"过滤算子"),
    ("核融合（应为内核融合）", r"(?<!内)核融合"),
    ("交织恒等式", r"交织恒等式"),
    ("抑止伪模/伪解", r"(?:抑止伪模|抑止伪解|伪模抑止)"),
    ("伪模态（建议统一为伪模）", r"伪模态"),
    ("弱矩（建议统一为弱梯度矩）", r"弱矩(?:漂移|约束|守恒)"),
    ("进一步地", r"进一步地"),
    ("明晰了", r"明晰了"),
    ("AI模板：提供理论和文献支撑", r"提供理论(?:和|与)文献支撑"),
    ("AI模板：可沿三个方向深入推进", r"可沿三个方向深入推进"),
]


def clean_tex_preserve_text(s: str) -> str:
    s = re.sub(r"%.*", "", s)
    if "\\begin{csuenabstract}" in s:
        s = re.sub(r"\\begin\{csuenabstract\}.*?\\end\{csuenabstract\}", "", s, flags=re.S)
    if "\\begin{csuacknowledgement}" in s:
        s = re.sub(r"\\begin\{csuacknowledgement\}.*?\\end\{csuacknowledgement\}", "", s, flags=re.S)
    s = re.sub(r"\\(documentclass|usepackage|input|bibliography|bibliographystyle|renewcommand|newcommand|usetikzlibrary|makecsucover|makecsuaideclaration)\b(\[[^\]]*\])?(\{[^}]*\})*", "", s)
    s = re.sub(r"\\begin\{(tabular|tikzpicture|thebibliography)\}.*?\\end\{\1\}", "", s, flags=re.S)
    s = re.sub(r"\$\$.*?\$\$", "X", s, flags=re.S)
    s = re.sub(r"\$[^$\n]*\$", "X", s)
    s = re.sub(
        r"\\(cite|ref|eqref|label|url|includegraphics|setlength|hspace|vspace|zihao|songti|linespread|selectfont|makecell)\b(\[[^\]]*\])?(\{[^}]*\})?",
        " ",
        s,
    )
    s = re.sub(r"\\(begin|end)\{[^}]*\}(\[[^\]]*\])?", "\n", s)
    for _ in range(3):
        s = re.sub(
            r"\\(textbf|texttt|emph|texorpdfstring|caption|section|subsection|chapter|item|multirow)\b(\[[^\]]*\])?\{([^}]*)\}",
            r"\n\3\n",
            s,
        )
    s = re.sub(r"\\[a-zA-Z]+\*?(\[[^\]]*\])?", " ", s)
    return s


def extract_zh_body(text: str, is_tex: bool) -> str:
    if not is_tex:
        return text
    part = text.split("\\bibliography{")[0]
    chunks = []
    if "\\begin{csucnabstract}" in part:
        chunks.append(part.split("\\begin{csucnabstract}")[1].split("\\end{csucnabstract}")[0])
    if "\\csumainmatter" in part:
        chunks.append(part.split("\\csumainmatter")[1])
    elif not chunks:
        chunks.append(part)
    return "\n".join(chunks)


def compute_stats(label: str, raw_text: str, is_tex: bool) -> dict:
    c = clean_tex_preserve_text(raw_text) if is_tex else raw_text
    n_h = len(re.findall(r"[\u4e00-\u9fff]", c))
    sents = [x.strip() for x in re.split(r"[。！？]", c) if len(re.findall(r"[\u4e00-\u9fff]", x)) >= 3]
    n_s = max(len(sents), 1)
    sent_lens = [len(re.findall(r"[\u4e00-\u9fff]", x)) for x in sents]
    avg_len = sum(sent_lens) / n_s
    semi = c.count("；")
    lpar = c.count("（")
    counts = {w: len(re.findall(re.escape(w), c)) for w in MONITOR_WORDS}
    yu_rate = counts["与"] * 1000 / max(n_h, 1)
    yu_he = counts["与"] / max(counts["和"], 0.1)
    print(
        f"[{label}] 汉字={n_h}, 句数={len(sents)}, 句均={avg_len:.1f}字, "
        f"分号={semi}({semi*1000/max(n_h,1):.1f}‰), 左括号={lpar}({lpar*1000/max(n_h,1):.1f}‰), "
        f"与={counts['与']}({yu_rate:.1f}‰), 和={counts['和']}({counts['和']*1000/max(n_h,1):.1f}‰), "
        f"与:和={yu_he:.2f}, 分别={counts['分别']}({counts['分别']*1000/max(n_h,1):.1f}‰)"
    )
    long_sents = [(len(re.findall(r"[\u4e00-\u9fff]", x)), x[:60].replace("\n", " ")) for x in sents if len(re.findall(r"[\u4e00-\u9fff]", x)) > 75]
    return {"yu_rate": yu_rate, "yu_he": yu_he, "long_sents": long_sents}


def check_file(path: pathlib.Path, by_chapter: bool = False) -> None:
    text = path.read_text(encoding="utf-8")
    is_tex = path.suffix.lower() == ".tex"
    print(f"=== {path} ===")

    if is_tex and "\\chapter{" in text and by_chapter:
        body_part = text.split("\\bibliography{")[0]
        if "\\begin{csucnabstract}" in body_part:
            cn_abs = body_part.split("\\begin{csucnabstract}")[1].split("\\end{csucnabstract}")[0]
            compute_stats("中文摘要", cn_abs, True)
        if "\\csumainmatter" in body_part:
            main_part = body_part.split("\\csumainmatter")[1]
        else:
            main_part = body_part
        parts = re.split(r"\\chapter\{([^}]*)\}", main_part)
        for i in range(1, len(parts), 2):
            compute_stats(parts[i], parts[i + 1], True)

    overall = compute_stats("全篇", extract_zh_body(text, is_tex), is_tex)

    if overall["long_sents"]:
        print(f"  [!] 发现 {len(overall['long_sents'])} 个超 75 汉字长句（建议切分）：")
        for length, preview in overall["long_sents"][:8]:
            print(f"      - ({length}字) {preview}...")

    lines = text.splitlines()
    term_hits = []
    for i, line in enumerate(lines, 1):
        if is_tex and line.lstrip().startswith("%"):
            continue
        for name, pat in BANNED_TERMS:
            if re.search(pat, line):
                term_hits.append((i, name, line.strip()[:80]))
    if term_hits:
        print(f"  [!] 检测到 {len(term_hits)} 处待修术语/AI模板：")
        for ln, name, preview in term_hits:
            print(f"      L{ln} [{name}]: {preview}")
    else:
        print("  [OK] 未检测到违禁硬译词或常见 AI 模板。")


def main() -> int:
    parser = argparse.ArgumentParser(description="Check Chinese CEM/PDE academic prose metrics and terminology.")
    parser.add_argument("files", nargs="+", type=pathlib.Path, help="Input .tex or .md file(s)")
    parser.add_argument("--chapters", action="store_true", help="Break down LaTeX statistics by chapter")
    args = parser.parse_args()

    for f in args.files:
        if not f.exists():
            print(f"Error: file not found: {f}", file=sys.stderr)
            return 1
        check_file(f, by_chapter=args.chapters)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
