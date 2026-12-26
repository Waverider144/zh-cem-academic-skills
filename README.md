# zh-cem-academic-skills

Falsifiable **Chinese academic writing style, terminology, and defensive-phrasing audit skills** for **computational electromagnetics (CEM)** and **numerical PDEs** (DGTD, VCJH-FR/ESFR, FDTD, FEM, and GPU/HPC solver benchmarks).

> **Design Principle**: Word counts only narrow down what to re-read. This toolkit never estimates "AI probability"; every finding points back to exact source lines, checks whether edits would drop mathematical prerequisites, comparison baselines, or failed experiments, and enforces zero unverified strong claims.

---

## Included Skills (`skills/`)

| Skill | Purpose | File |
| :--- | :--- | :--- |
| **`zh-cem-academic-writing-style`** | Empirical Chinese CEM/PDE writing guide distilled from **12 published core journal & graduate thesis papers** plus a **17,898-Hanzi physics thesis baseline**, featuring masked-frequency baselines, 6-section real-literature templates, bilateral terminology table, and 5-step verification flow. | [SKILL.md](skills/zh-cem-academic-writing-style/SKILL.md) |
| **`zh-academic-ai-style-audit`** | 3-tier auditing workflow (*Evidence Risk → Structural Concentration → Natural Chinese Flow*) with compound-word masking, chapter smoothing lift, dictionary-free pattern discovery, Dice sentence similarity, and SHA-256 versioned baselines. | [SKILL.md](skills/zh-academic-ai-style-audit/SKILL.md) |
| **`macro-defensive-audit`** | Document- & chapter-level audit distinguishing *honest hiding* of internal workflow artifacts from *academic integrity disclosures*, checking section role fit (Methods / Results / Discussion) rather than rigid repetition quotas. | [SKILL.md](skills/macro-defensive-audit/SKILL.md) |
| **`micro-defensive-audit`** | Sentence-level audit targeting over-claimed assertions, unverified causal phrasing, multi-baseline subject switching in `分别` blocks, stacked qualifiers, and overloaded captions—always listing both sentences to revise and negative controls to preserve. | [SKILL.md](skills/micro-defensive-audit/SKILL.md) |

---

## Screening Tool (`scripts/style_check.py`) & Regression Suite (`tests/`)

Zero-dependency Python 3.10+ script supporting `.tex` and `.md` inputs:

```bash
# Quick terminal summary (read-only)
python3 scripts/style_check.py manuscript.tex literature_review.tex

# Full falsifiable CSV bundle into a NEW directory + cross-version SHA-256 comparison
python3 scripts/style_check.py manuscript.tex --out audit_run_02 --previous audit_run_01

# Run unit tests
python3 -B -m unittest discover -s tests -v
```

### Generated CSV Reading Order (`--out`)
1. `版本.json` & `句段.csv` — Verify SHA-256 fingerprints and confirm line-range extraction without dropped text.
2. `回读.csv` — Review `结论强度`, `因果待核`, `限定叠加`, `配对关系`, `密集报数`, `同形分句`, `重复带数值句式`, and dynamic `P90` long sentences.
3. `分布.csv` — Inspect rows marked `回读` (chapter smoothed lift $\ge 2.0$ with $\ge 4$ masked occurrences and $\ge 300$ Hanzi on both sides).
4. `相似句.csv` & `重复片段.csv` — Check cross-section/cross-doc sentence reuse (Dice similarity) and dictionary-free 2–10 Hanzi n-grams.
5. `术语告警.csv` — Catch mistranslated/inconsistent terms (`挂钟时间`, `空域 TF/SF`, `TF/SF 门控`, `过滤算子`, `交织恒等式`, `抑止伪模`, `伪模态`) and AI clichés.
6. `版本变化.csv` (with `--previous`) — Track masked density deltas using the exact same script SHA-256.

---

## License

MIT License — see [LICENSE](LICENSE).
