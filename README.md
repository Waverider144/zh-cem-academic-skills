# zh-cem-academic-skills

Empirical **Chinese academic writing style, terminology, and defensive-phrasing audit skills** for **computational electromagnetics (CEM)** and **numerical PDEs** (DGTD, VCJH-FR/ESFR, FDTD, FEM, and GPU/HPC solver benchmarks).

> Distilled from empirical line-by-line analysis of **12 published Chinese core journal & graduate thesis papers** (*电子学报*, *物理学报*, *计算物理*, *电波科学学报*, *计算数学*, *强激光与粒子束*, plus PhD/MSc theses) and a **17,898-Hanzi undergraduate thesis style baseline**, paired with English-to-Chinese bilateral terminology verification.

---

## Included Skills (`skills/`)

| Skill | Purpose | File |
| :--- | :--- | :--- |
| **`zh-cem-academic-writing-style`** | Ready-to-use Chinese CEM/PDE writing & polishing guide: quantitative baselines (`与 ≤ 9‰`, `与:和 < 1.0`, zero abstract semicolons), 6-section real-literature sentence templates, bilateral terminology pitfall table, and AI-cliché replacement patterns. | [SKILL.md](skills/zh-cem-academic-writing-style/SKILL.md) |
| **`zh-academic-ai-style-audit`** | Auditing workflow comparing draft prose against authentic Chinese CEM/PDE publications using token frequencies, sentence length, parenthetical density, and active verb flow. | [SKILL.md](skills/zh-academic-ai-style-audit/SKILL.md) |
| **`macro-defensive-audit`** | Document- & chapter-level audit separating *honest hiding* of internal workflow artifacts from *academic integrity disclosures*, preventing defensive narrative inversion. | [SKILL.md](skills/macro-defensive-audit/SKILL.md) |
| **`micro-defensive-audit`** | Sentence-level audit targeting reviewer-rebuttal tone, nested parentheticals, redundant step logs, and overloaded figure/table captions while preserving mathematical prerequisites. | [SKILL.md](skills/micro-defensive-audit/SKILL.md) |

---

## Automated Style & Terminology Checker (`scripts/style_check.py`)

Zero-dependency Python 3 script to audit any `.tex` or `.md` manuscript against the quantitative baselines and banned literal translations:

```bash
python3 scripts/style_check.py path/to/manuscript.tex --chapters
```

It reports:
- Per-chapter and overall Hanzi count, average sentence length, semicolon density (`‰`), left-parenthesis density (`‰`), `与` / `和` density & ratio, and `分别` frequency;
- Super-long sentences (`> 75` Hanzi) recommended for splitting;
- Literal/mistranslated terms (`挂钟时间`, `空域 TF/SF`, `TF/SF 门控`, `过滤算子`, `交织恒等式`, `抑止伪模`, `伪模态`) and common AI clichés (`进一步地`, `明晰了`).

---

## How to Use with AI Agents

### Antigravity / Claude Code / Cursor / Codex
Clone this repository or symlink individual directories under `skills/` into your agent's skills folder:

```bash
git clone https://github.com/Waverider144/zh-cem-academic-skills.git
```

Then instruct your agent:
- **When drafting or translating to Chinese**: *"Follow `skills/zh-cem-academic-writing-style/SKILL.md` and verify with `scripts/style_check.py`."*
- **When auditing an existing thesis or paper**: *"Run macro, micro, and Chinese literature style audits using `skills/macro-defensive-audit/SKILL.md`, `skills/micro-defensive-audit/SKILL.md`, and `skills/zh-academic-ai-style-audit/SKILL.md`."*

---

## License

MIT License — see [LICENSE](LICENSE).
