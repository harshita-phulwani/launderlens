import tempfile
import unittest
from pathlib import Path

from launderlens import Transfer, find_patterns, load_csv
from launderlens.casefile import case_html
from launderlens.cli import main
from launderlens.data import Graph, save_csv
from launderlens.features import NAMES, build
from launderlens.model import Alert, default_ranker
from launderlens.synth import generate


def g(*rows):
    return Graph([Transfer(f"t{i}", *r) for i, r in enumerate(rows)])


def kinds(graph, account):
    return [p.kind for p in find_patterns(graph, account)]


class Patterns(unittest.TestCase):
    def test_structuring(self):
        self.assertIn("structuring", kinds(g(*[(i * 10, "a", "b", 9500) for i in range(3)]), "a"))
        self.assertEqual(kinds(g(*[(i * 200, "a", "b", 9500) for i in range(3)]), "a"), [], "spread over weeks")
        self.assertEqual(kinds(g(*[(i * 10, "a", "b", 10500) for i in range(3)]), "a"), [], "above the limit is reported anyway")

    def test_round_trip_cites_the_whole_loop(self):
        graph = g((0, "a", "b", 5000), (5, "b", "c", 4800), (9, "c", "a", 4600))
        pattern = find_patterns(graph, "a")[0]
        self.assertEqual((pattern.kind, [t.id for t in pattern.transfers]), ("round trip", ["t0", "t1", "t2"]))

    def test_round_trip_must_run_forward_in_time_and_keep_its_size(self):
        self.assertEqual(kinds(g((9, "a", "b", 5000), (5, "b", "c", 4800), (0, "c", "a", 4600)), "a"), [])
        self.assertEqual(kinds(g((0, "a", "b", 5000), (5, "b", "c", 500), (9, "c", "a", 480)), "a"), [])

    def test_refund_is_not_a_round_trip(self):
        self.assertEqual(kinds(g((0, "a", "b", 5000), (5, "b", "a", 5000)), "a"), [])

    def test_collection_needs_the_money_to_leave(self):
        senders = [(i, f"s{i}", "hub", 1000) for i in range(7)]
        self.assertEqual(kinds(g(*senders), "hub"), [])
        self.assertIn("collection", kinds(g(*senders, (20, "hub", "x", 6500)), "hub"))

    def test_pass_through(self):
        graph = g((0, "a", "m", 5000), (3, "m", "z", 4800), (50, "a", "m", 6000), (55, "m", "z", 5900))
        self.assertIn("pass-through", kinds(graph, "m"))


class Data(unittest.TestCase):
    def test_bad_rows_name_the_line(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "x.csv"
            head = "id,hour,source,target,amount\n1,0,a,b,5\n"
            for bad in ("2,0,a,b,-5", "2,0,a,b,nan", "2,x,a,b,5", "1,0,a,b,5"):
                path.write_text(head + bad + "\n", encoding="utf-8")
                with self.assertRaisesRegex(ValueError, ":3:"):
                    load_csv(path)
            path.write_text("id,hour\n", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "missing columns"):
                load_csv(path)

    def test_generator_is_repeatable_and_round_trips(self):
        a, dirty = generate(5, 300, rings=5)
        self.assertEqual(a, generate(5, 300, rings=5)[0])
        self.assertTrue(dirty)
        with tempfile.TemporaryDirectory() as d:
            save_csv(a, Path(d) / "x.csv")
            self.assertEqual(len(load_csv(Path(d) / "x.csv")), len(a))

    def test_feature_names_match_columns(self):
        self.assertEqual(build(g((0, "a", "b", 5)))[1].shape, (2, len(NAMES)))


class EndToEnd(unittest.TestCase):
    def test_ranking_beats_chance_on_an_unseen_bank(self):
        transfers, dirty = generate(77, 500, rings=5)
        top = default_ranker(banks=2, people=500).rank(transfers, 20)
        self.assertGreater(sum(a.account in dirty for a in top), 10)

    def test_case_file_escapes_account_names(self):
        t = [Transfer("1", 0, "<img src=x>", "b", 5)]
        self.assertNotIn("<img", case_html(Alert("<img src=x>", 1.0, [], []), t))

    def test_cli_reports_missing_files(self):
        self.assertEqual(main(["investigate", "missing.csv"]), 2)


if __name__ == "__main__":
    unittest.main()
