"""Regression tests for scripts/style_check.py."""

import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

from style_check import discover, distribution, extract, filtered, main, signals, similar, term_alerts  # noqa: E402


class StyleCheckTests(unittest.TestCase):
    def test_scope_and_line_ranges(self):
        tex = r"""封面
\begin{csucnabstract}{关键词}
测试摘要。
\end{csucnabstract}
\chapter{标题}
\section{背景}
\textbf{两组}分
别为 $1\%$ 和 $2\%$。 % 不统计
\begin{figure}
\caption{图注}
\end{figure}
\begin{proof}
可得
\begin{equation}
\text{公式内汉字}
\end{equation}
成立。
\end{proof}
\item 结论甲。结论乙。
\bibliography{references}
致谢"""
        rr = list(extract("03", tex, ".tex"))
        self.assertEqual([r.text for r in rr], ["测试摘要。", "两组分别为 □ 和 □。", "可得 □ 成立。", "结论甲。", "结论乙。"])
        self.assertEqual([r.line for r in rr], ["3", "7-8", "13-17", "19", "19"])
        self.assertEqual(rr[1].section, "1.1")
        self.assertEqual(rr[-2].para, rr[-1].para)
        self.assertEqual(next(row[6] for row in distribution("03", rr) if row[1] == "正文" and row[4] == "分别"), 1)

    def test_mask_exclusions_and_no_irreducible_false_positive(self):
        self.assertEqual(filtered("均匀网格上的平均值均较低。", "均"), 1)
        self.assertEqual(filtered("当且仅当，仅限，不仅。", "仅"), 1)
        self.assertEqual(filtered("参与对比的与模型与结果。", "与"), 2)
        body = "\\chapter{甲}\n通过不可约表示直和分解可得唯一结果。\n"
        rr = list(extract("03", body, ".tex"))
        sig_kinds = [s[1] for s in signals("03", rr)]
        self.assertNotIn("限定待核", sig_kinds)

    def test_dictionary_free_discovery_and_numeric_slot(self):
        body = "\\chapter{甲}\n" + "\n\n".join("设定独立边界量为 $x$ 和 $y$。" + c + "。" for c in "甲乙丙")
        rr = list(extract("03", body, ".tex"))
        self.assertIn("设定独立边界量为", [r[1] for r in discover(rr)])
        self.assertIn("重复带数值句式", [r[1] for r in signals("03", rr)])
        self.assertFalse(list(similar(rr)))

    def test_similar_sentences_across_sections(self):
        body = (
            "\\chapter{甲}\n我们在标准三角形网格上测试了四种算子的长时间相位误差和幅值衰减规律。\n\n"
            "\\chapter{乙}\n在标准三角形网格上对比了三种算子的长时间相位误差和幅值衰减规律。\n"
        )
        rr = list(extract("03", body, ".tex"))
        sims = list(similar(rr))
        self.assertEqual(len(sims), 1)
        self.assertGreaterEqual(sims[0][0], 0.45)

    def test_unclosed_environment_raises(self):
        with self.assertRaises(ValueError):
            list(extract("03", "\\chapter{标题}\n\\begin{table}\n遗漏结束", ".tex"))

    def test_banned_terms_skip_comments(self):
        tex = "% 挂钟时间\n正文记录了挂钟耗时与空域 TF/SF 门控。\n"
        hits = list(term_alerts("03", tex, is_tex=True))
        self.assertEqual(len(hits), 3)

    def test_cli_out_and_previous_delta(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp)
            f1 = p / "03_thesis" / "main.tex"
            f1.parent.mkdir(parents=True)
            f1.write_text("\\begin{csucnabstract}{a}\n摘要。\n\\end{csucnabstract}\n\\chapter{一}\n均保持有效。\n", encoding="utf-8")
            out1 = p / "run1"
            out2 = p / "run2"
            old_argv = sys.argv
            try:
                sys.argv = ["style_check.py", str(f1), "--out", str(out1)]
                self.assertEqual(main(), 0)
                sys.argv = ["style_check.py", str(f1), "--out", str(out2), "--previous", str(out1)]
                self.assertEqual(main(), 0)
            finally:
                sys.argv = old_argv
            for name in ["版本.json", "句段.csv", "分布.csv", "重复片段.csv", "回读.csv", "相似句.csv", "术语告警.csv", "版本变化.csv"]:
                self.assertTrue((out2 / name).exists(), f"Missing output {name}")


if __name__ == "__main__":
    unittest.main()
