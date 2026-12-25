import random
import unittest

from core.styles import (ALL, BOLD, CODE, DIGITS, ITALIC, STRIKE, UNDERLINE, clean, find_mark, follow_text, from_inline,
                         runs, to_inline, change_style, change_color, has_style, letter_color)


class StylesTest(unittest.TestCase):
    def test_change(self):
        styles = change_style("merhaba", "", 0, 3, BOLD, True)
        self.assertEqual(styles, "1110000")
        styles = change_style("merhaba", styles, 1, 5, ITALIC, True)
        self.assertEqual(styles, "1332200")
        self.assertTrue(has_style("merhaba", styles, 0, 3, BOLD))
        self.assertFalse(has_style("merhaba", styles, 0, 4, BOLD))
        styles = change_style("merhaba", styles, 0, 7, BOLD, False)
        self.assertEqual(styles, "0222200")
        self.assertEqual(change_style("merhaba", styles, 1, 5, ITALIC, False), "")
        self.assertEqual(list(runs("0222200")), [(0, 1, 0), (1, 5, ITALIC), (5, 7, 0)])

    def test_color(self):
        styles = change_color("merhaba", "1110000", 1, 5, "red_back")
        self.assertEqual([letter_color(styles, i) for i in range(7)], [""] + ["red_back"] * 4 + ["", ""])
        self.assertEqual([DIGITS.index(digit) % ALL for digit in styles], [1, 1, 1, 0, 0, 0, 0])    # kalın yerinde
        styles = change_style("merhaba", styles, 0, 7, BOLD, False)
        self.assertEqual(letter_color(styles, 1), "red_back")
        self.assertEqual(to_inline("merhaba", styles), "merhaba")    # Markdown'da renk yok
        self.assertEqual(change_color("merhaba", styles, 0, 7, ""), "")
        self.assertEqual(len(set(DIGITS)), len(DIGITS))

    def test_follow_text(self):
        for old, styles, new, expected in (
            ("abc", "011", "ab|Xc", "0111"), ("abc", "110", "abX|c", "1110"), ("abc", "100", "X|abc", "0100"),
            ("abc", "011", "a|c", "01"), ("abc", "010", "a|c", ""), ("abc", "111", "|", ""), ("abc", "", "abcd|", ""),
            ("abc", "001", "abcd|", "0011"), ("abc", "010", "aXY|c", "0110"),
            ("abc def", "1110000", "abc x| def", "111110000"),    # yazılan, sağındaki harfle aynı
            ("aa", "10", "|a", ""), ("aa", "10", "a|", "1"),       # iki aynı harften hangisi silindi?
            ("ab cd", "00011", "ab x|", "0001"),
        ):
            cursor = new.index("|") if "|" in new else len(new)
            new = new.replace("|", "")
            self.assertEqual(follow_text(old, styles, new, cursor), expected, (old, new))

    def test_find_mark(self):
        for text, expected in (
            ("**a**", (0, "**", BOLD)), ("x *ab*", (2, "*", ITALIC)), ("`k`", (0, "`", CODE)), ("~s~", (0, "~", STRIKE)),
            ("~~s~~", (0, "~~", STRIKE)), ("**a*", None), ("2 * 3 *", None), ("**", None), ("****", None), ("*", None),
            ("* a*", None), ("", None), ("a*", None),
        ):
            self.assertEqual(find_mark(text, len(text)), expected, text)

    def test_inline(self):
        for line, text, styles in (
            ("a **b** c", "a b c", "00100"), ("*i* ~~s~~ `k`", "i s k", "2080g"), ("***x***", "x", "3"),
            ("**a *b* c**", "a b c", "11311"), ("2 * 3 * 4", "2 * 3 * 4", ""), (r"\*a\*", "*a*", ""),
            ("`**a**`", "**a**", "ggggg"), ("a**", "a**", ""), (r"C:\klasör", r"C:\klasör", ""), ("", "", ""),
        ):
            self.assertEqual(from_inline(line), (text, styles), line)

    def test_plain_text_stays_readable(self):
        for text in ("2 * 3", r"C:\klasör", "a_b", "~5 kişi"):
            self.assertEqual(to_inline(text, ""), text)
        self.assertEqual(to_inline("*a*", ""), r"\*a\*")
        self.assertEqual(to_inline("ab", change_style("ab", "", 0, 1, UNDERLINE, True)), "ab")

    def test_to_inline(self):
        for text, styles, expected in (
            ("bu kalın yazı", "0001111110000", "bu **kalın** yazı"), ("ab", "13", "**a*b***"), ("abc", "131", "**a*b*c**"),
            ("ab", "31", "***a*b**"), ("ab", "gh", "`a`**`b`**"), ("a b", "101", "**a** **b**"), ("  ", "11", "  "),
            ("ab", "12", "**a**b"),    # yan yana kalın ve italik yazılamaz, italik bırakılır
        ):
            self.assertEqual(to_inline(text, styles), expected)

    def test_random_round_trip(self):
        kept = 0
        for seed in range(3000):
            r = random.Random(seed)
            text = "".join(r.choice("ab *`~\\ğ😀") for _ in range(r.randint(0, 9)))
            styles = clean("".join(r.choice((DIGITS[0], DIGITS[0], DIGITS[r.choice((1, 2, 8, 16, 3, 9))])) for _ in text))
            with self.subTest(seed=seed):
                result, result_styles = from_inline(to_inline(text, styles))
                self.assertEqual(result, text)
                for was, now in zip(styles or "0" * len(text), result_styles or "0" * len(text)):
                    self.assertEqual(DIGITS.index(now) & ~DIGITS.index(was), 0)    # olmayan biçim eklenmez
                kept += result_styles == styles
        self.assertGreater(kept, 1000)


if __name__ == "__main__":
    unittest.main()
