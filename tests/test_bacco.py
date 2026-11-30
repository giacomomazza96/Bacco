import copy
from datetime import datetime, timezone
import json
from pathlib import Path
import tempfile
import sys
import unittest
sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'skills/bacco/scripts'))
from bacco.__main__ import audit, discovery_plan, eligibility, main, render, score

ROOT = Path(__file__).resolve().parents[1]
NOW = datetime(2026,12,2,tzinfo=timezone.utc)

class ResearchSafetyTests(unittest.TestCase):
    def setUp(self):
        self.data = json.loads((ROOT/'examples/research-demo.json').read_text())
    def checked(self, data=None):
        return audit(self.data if data is None else data, now=NOW)
    def test_demo_is_honest_and_unknowns_are_not_scored(self):
        errors,warnings=self.checked()
        self.assertEqual(errors,[])
        report=render(self.data,warnings)
        self.assertIn('DEMO FITTIZIA',report)
        self.assertIn('Apertura non verificata',report)
        self.assertIn('Disponibilità tavoli non verificata',report)
        self.assertIsNone(score(self.data['restaurants'][1]))
    def test_unattributed_rating_blocks_report(self):
        self.data['restaurants'][0]['evidence'].pop('google_rating')
        self.assertTrue(any('google_rating needs evidence' in e for e in self.checked()[0]))
    def test_unknown_source_blocks_evidence_and_scores(self):
        self.data['restaurants'][0]['evidence']['price_eur']=['invented']
        self.data['restaurants'][0]['scores']['value']['sources']=['invented']
        errors,_=self.checked()
        self.assertTrue(any('invalid evidence' in e for e in errors))
        self.assertTrue(any('needs valid sources' in e for e in errors))
    def test_hard_constraints_precede_high_scores(self):
        r=copy.deepcopy(self.data['restaurants'][0]);req=self.data['request']
        r.update(price_eur=99,distance_km=10,cuisine_match=False,area_match=False,opening_status='closed')
        reasons=eligibility(r,req)
        self.assertEqual(len(reasons),5)
        req['required_feature']='grill'
        self.assertIn('required feature unverified',eligibility(r,req))
    def test_opening_must_refer_to_requested_time(self):
        self.data['restaurants'][0]['opening_for']='2026-12-02T20:00:00+01:00'
        self.assertTrue(any('opening_for' in e for e in self.checked()[0]))
    def test_future_naive_and_stale_timestamps(self):
        self.data['sources'][0]['checked_at']='2027-01-01T10:00:00+01:00'
        self.assertTrue(any('future' in e for e in self.checked()[0]))
        self.data['sources'][0]['checked_at']='2026-11-01T10:00:00'
        self.assertTrue(any('checked_at' in e for e in self.checked()[0]))
        self.data['sources'][0]['checked_at']='2026-01-01T10:00:00+01:00'
        self.assertTrue(any('30 days' in w for w in self.checked()[1]))
    def test_duplicate_place_ids_and_unsafe_urls(self):
        self.data['restaurants'].append(copy.deepcopy(self.data['restaurants'][0]))
        self.data['sources'][0]['url']='javascript:alert(1)'
        errors,_=self.checked()
        self.assertTrue(any('duplicate' in e for e in errors))
        self.assertTrue(any('public http(s)' in e for e in errors))
    def test_partial_scores_do_not_produce_full_score(self):
        del self.data['restaurants'][0]['scores']['quality']
        self.assertIsNone(score(self.data['restaurants'][0]))
        self.assertTrue(any('incomplete scores' in w for w in self.checked()[1]))
    def test_plan_does_not_claim_to_have_run_queries(self):
        original=copy.deepcopy(self.data)
        text=discovery_plan(self.data)
        self.assertIn('NON sono ancora state eseguite',text)
        self.assertEqual(self.data,original)
        self.assertIn('Example North',text)
    def test_nonfinite_and_boolean_numbers_are_invalid(self):
        self.data['restaurants'][0]['google_rating']=float('nan')
        self.data['restaurants'][0]['price_eur']=True
        self.assertGreaterEqual(len(self.checked()[0]),2)
    def test_cli_refuses_overwrite_and_preserves_input(self):
        with tempfile.TemporaryDirectory() as temp:
            path=Path(temp)/'research.json'
            self.assertEqual(main(['init',str(path)]),0)
            before=path.read_bytes()
            self.assertEqual(main(['init',str(path)]),2)
            self.assertEqual(path.read_bytes(),before)
    def test_invalid_root_is_rejected(self):
        self.assertTrue(audit([],now=NOW)[0])

class ReviewCoverageTests(unittest.TestCase):
    """Google Maps first, TheFork/Tripadvisor cross-checks, honest access claims."""
    def setUp(self):
        self.data = json.loads((ROOT/'examples/research-demo.json').read_text())
        self.a = self.data['restaurants'][0]
        self.source = {s['id']: s for s in self.data['sources']}
    def checked(self):
        return audit(self.data, now=NOW)
    def test_demo_coverage_is_valid_and_rendered(self):
        errors, warnings = self.checked()
        self.assertEqual(errors, [])
        self.assertFalse(any('demo-a' in w for w in warnings))
        report = render(self.data, warnings)
        self.assertIn('| Google Maps | TheFork | Tripadvisor |', report)
        self.assertIn('9/10 — 85', report)
        self.assertIn('accesso bloccato', report)
        self.assertIn('parafrasi, non fatti verificati', report)
        self.assertIn('via browser', report)
    def test_search_snippets_cannot_be_direct_access(self):
        self.source['demo-maps']['access'] = 'direct'
        self.assertTrue(any('indirect access, not direct' in e for e in self.checked()[0]))
    def test_direct_maps_access_needs_direct_maps_source(self):
        self.a['evidence']['maps_access'] = ['demo-maps']
        self.assertTrue(any('maps_access direct' in e for e in self.checked()[0]))
        del self.a['evidence']['maps_access']
        self.assertTrue(any('maps_access direct' in e for e in self.checked()[0]))
    def test_read_status_requires_direct_platform_source_and_count(self):
        cov = self.a['review_coverage']
        cov['thefork']['sources'] = ['demo-maps-browser']
        cov['google_maps']['read_count'] = 0
        errors = self.checked()[0]
        self.assertTrue(any('thefork: read requires a direct source of kind review_platform' in e for e in errors))
        self.assertTrue(any('read_count must be a positive integer' in e for e in errors))
    def test_blocked_and_not_listed_need_documented_attempt(self):
        self.a['review_coverage']['tripadvisor'] = {'status': 'not_listed', 'sources': []}
        self.assertTrue(any('not_listed needs valid sources' in e for e in self.checked()[0]))
    def test_platform_rating_scales(self):
        cov = self.a['review_coverage']
        cov['thefork']['rating'] = 9.5
        self.assertEqual(self.checked()[0], [])
        cov['thefork']['rating'] = 11
        self.assertTrue(any('between 0 and 10' in e for e in self.checked()[0]))
        cov['thefork']['rating'] = 9
        cov['tripadvisor']['rating'] = 4.5
        self.assertTrue(any('require status read' in e for e in self.checked()[0]))
        cov['google_maps']['rating'] = 4.4
        self.assertTrue(any('google_rating and review_count' in e for e in self.checked()[0]))
    def test_samples_must_be_paraphrased_and_backed_by_reading(self):
        self.a['review_samples'][0]['summary'] = 'x' * 301
        self.a['review_samples'].append({'platform': 'tripadvisor', 'summary': 'ok', 'source': 'demo-tripadvisor-search'})
        errors = self.checked()[0]
        self.assertTrue(any('paraphrase instead of copying' in e for e in errors))
        self.assertTrue(any('samples for tripadvisor without review_coverage status read' in e for e in errors))
    def test_more_samples_than_reviews_read(self):
        self.a['review_coverage']['thefork']['read_count'] = 1
        self.a['review_samples'].append(dict(self.a['review_samples'][2]))
        self.assertTrue(any('more thefork samples than read_count' in e for e in self.checked()[0]))
    def test_weak_review_evidence_warnings(self):
        cov = self.a['review_coverage']
        cov['google_maps'].update(sort='most_relevant', negative_read=0)
        del cov['thefork']
        warnings = self.checked()[1]
        self.assertTrue(any('recent Google reviews not checked' in w for w in warnings))
        self.assertTrue(any('no negative Google reviews' in w for w in warnings))
        self.assertTrue(any('demo-a: TheFork cross-check not recorded' in w for w in warnings))
        cov['google_maps'] = {'status': 'not_checked'}
        self.assertTrue(any('reviews score assigned without direct Google Maps' in w for w in self.checked()[1]))
    def test_excluded_candidates_get_no_review_nagging(self):
        self.assertFalse(any('demo-c' in w and 'review' in w.lower() and 'score' not in w for w in self.checked()[1]))
    def test_place_id_deduplicates(self):
        twin = copy.deepcopy(self.a)
        twin.update(id='demo-a2', name='Fictional Bistro A (alt listing)', maps_url=None)
        self.data['restaurants'].append(twin)
        self.assertTrue(any('probable duplicate' in e for e in self.checked()[0]))
    def test_plan_is_maps_first_with_platform_cross_checks(self):
        text = discovery_plan(self.data)
        self.assertIn('Google Maps (fonte principale)', text)
        self.assertIn('TheFork', text)
        self.assertIn('Tripadvisor', text)
        self.assertIn('nessuna API a pagamento', text)

class SkillBudgetTests(unittest.TestCase):
    """The lean skill must stay small, valid and self-consistent."""
    SKILL = ROOT/'skills/bacco/SKILL.md'
    def test_frontmatter(self):
        text = self.SKILL.read_text()
        self.assertTrue(text.startswith('---\nname: bacco\ndescription: '))
        self.assertIn('\n---\n', text[4:])
    def test_token_budget(self):
        # ~4 chars per token: keep the always-loaded part under ~1.5k tokens.
        self.assertLess(len(self.SKILL.read_text()), 6000)
        for ref in (ROOT/'skills/bacco/references').glob('*.md'):
            self.assertLess(len(ref.read_text()), 6000, ref.name)
        # injected once per research: keep the helper under ~2k tokens
        self.assertLess(len((ROOT/'skills/bacco/scripts/bacco.js').read_text()), 8000)
    def test_referenced_files_exist(self):
        import re
        text = self.SKILL.read_text()
        for rel in re.findall(r'`((?:references|scripts)/[\w.-]+)`', text):
            self.assertTrue((self.SKILL.parent/rel).exists(), rel)
    def test_plugin_manifest(self):
        manifest = json.loads((ROOT/'.claude-plugin/plugin.json').read_text())
        self.assertEqual(manifest['name'], 'bacco')
        self.assertTrue((self.SKILL.parent/'scripts/bacco/__main__.py').exists())
    def test_skill_cli_runs_as_script(self):
        import subprocess
        cli = self.SKILL.parent/'scripts/bacco'
        out = subprocess.run([sys.executable, str(cli), 'check', str(ROOT/'examples/research-demo.json')],
                             capture_output=True, text=True, cwd=tempfile.gettempdir())
        self.assertEqual(out.returncode, 0, out.stderr)
    def test_zero_cost_and_read_only_rules_present(self):
        text = self.SKILL.read_text()
        for phrase in ('100% free', 'Read-only', 'never book', 'Unknown stays unknown'):
            self.assertIn(phrase, text)

class TriageTests(unittest.TestCase):
    """Offline shortlist: walk-time range, shrinkage, press and mass flags."""
    ORIGIN = (41.0, 12.0)
    def rows(self):
        from bacco.__main__ import parse_rows
        return parse_rows("\n".join([
            "Near Classic|4.4|2000|20-30|41.0050|12.0000|Cucina rom|1|aaa001",
            "Tiny Perfect|5.0|8|10-20|41.0040|12.0000|Ristorante|1|aaa002",
            "Tourist Giant|4.7|90000|20-30|41.0060|12.0000|Cucina rom|1|aaa003",
            "Far Away|4.9|3000|20-30|41.0600|12.0000|Cucina rom|1|aaa004",
            "Pizza Place|4.8|1500|10-20|41.0030|12.0000|Pizza|1|aaa005",
            "Near Classic|4.4|2000|20-30|41.0050|12.0000|Cucina rom|1|aaa001",
            "broken|row"]))
    def test_parse_dedupes_and_skips_bad_rows(self):
        self.assertEqual(len(self.rows()), 5)
    def test_far_and_excluded_are_dropped(self):
        from bacco.__main__ import triage
        out = triage(self.rows(), self.ORIGIN, 45, exclude=["pizza"])
        self.assertIn("seen=5 in_range=3 far=1 excluded=1", out)
        self.assertNotIn("Far Away", out); self.assertNotIn("Pizza Place", out)
    def test_shrinkage_beats_tiny_samples_and_press_leads(self):
        from bacco.__main__ import triage
        out = triage(self.rows(), self.ORIGIN, 45, boost=["classic"]).splitlines()
        self.assertTrue(out[2].startswith("1|Near Classic"))
        self.assertIn("press", out[2])
        tiny = next(l for l in out if "Tiny Perfect" in l)
        self.assertLess(float(tiny.split("|")[3]), 4.5)
    def test_mass_flag_and_press_always_shown(self):
        from bacco.__main__ import triage
        out = triage(self.rows(), self.ORIGIN, 45, boost=["classic"], top=1)
        self.assertIn("Near Classic", out)
        self.assertIn("mass", triage(self.rows(), self.ORIGIN, 45))
    def test_cli_triage(self):
        with tempfile.TemporaryDirectory() as d:
            f = Path(d)/"rows.txt"
            f.write_text("A|4.5|100|20-30|41.001|12.0|Cucina rom|1|bbb001\n")
            self.assertEqual(main(["triage", str(f), "--origin", "41,12", "--max-min", "30"]), 0)
            f.write_text("nothing here")
            self.assertEqual(main(["triage", str(f), "--origin", "41,12", "--max-min", "30"]), 2)

class ProfileTests(unittest.TestCase):
    """One skill for any food type: dishes map to profiles, unknown dishes stay generic."""
    def test_dishes_map_to_profiles(self):
        from bacco.__main__ import resolve_profile
        cases = {"kebab": "kebab", "carbonara": "pasta", "cacio e pepe": "pasta", "fiorentina": "carne",
                 "tiramisù": "dolci", "maritozzo": "dolci", "sushi": "sushi", "pizza": "pizza", "ceviche": "generic"}
        for dish, expected in cases.items():
            self.assertEqual(resolve_profile(dish)[0], expected, dish)
    def test_every_profile_is_well_formed(self):
        import re
        from bacco.__main__ import load_profiles
        for name, prof in load_profiles().items():
            for key in ("dishes", "synonyms", "exclude", "kw"):
                self.assertIn(key, prof, f"{name}.{key}")
            for label, pattern in prof["kw"].items():
                re.compile(pattern)  # JS uses the same syntax for these simple patterns
    def test_profile_js_line(self):
        from bacco.__main__ import profile_js, resolve_profile
        line = profile_js("kebab", resolve_profile("kebab")[1])
        self.assertTrue(line.startswith('B.use({"dish": "kebab"'))
        self.assertIn("shawarma", line)
        self.assertNotIn('"synonyms": ["kebab"', line)
        sweet = profile_js("tiramisù", resolve_profile("tiramisù")[1])
        self.assertIn('"synonyms": ["tiramisu"]', sweet)  # no generic 'dolci' for a specific dessert
        self.assertIn('"pasticceria"', profile_js("dolci", resolve_profile("dolci")[1]))
    def test_cli_profile(self):
        self.assertEqual(main(["profile", "tiramisù"]), 0)
        self.assertEqual(main(["profile", "x", "--profile", "nope"]), 2)

class ModeAndClosureTests(unittest.TestCase):
    ORIGIN = (41.0, 12.0)
    def rows(self):
        from bacco.__main__ import parse_rows
        return parse_rows("\n".join([
            "Close Shop|4.5|500||41.0100|12.0000|Kebab|1|c00001",
            "Mid Town|4.6|800||41.0500|12.0000|Kebab|1|c00002",
            "Closed Legend|4.9|3000||41.0050|12.0000|Kebab|1|c00003|closed",
            "Sushi Bar|4.9|900||41.0060|12.0000|Sushi|1|c00004"]))
    def test_car_reaches_further_than_walking(self):
        from bacco.__main__ import triage
        walk = triage(self.rows(), self.ORIGIN, 30, mode="walk")
        car = triage(self.rows(), self.ORIGIN, 30, mode="car")
        self.assertNotIn("Mid Town", walk)
        self.assertIn("Mid Town", car)
        self.assertIn("car_min_est", car)
    def test_closed_rows_are_dropped_and_counted(self):
        from bacco.__main__ import triage
        out = triage(self.rows(), self.ORIGIN, 30, mode="car")
        self.assertNotIn("Closed Legend", out)
        self.assertIn("closed=1", out)
    def test_dish_profile_exclusions(self):
        with tempfile.TemporaryDirectory() as d:
            f = Path(d)/"rows.txt"
            f.write_text("\n".join(r for r in ["A|4.5|100||41.001|12.0|Kebab|1|d00001", "B|4.9|900||41.002|12.0|Sushi|1|d00002"]))
            import io, contextlib
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                self.assertEqual(main(["triage", str(f), "--origin", "41,12", "--max-min", "20", "--mode", "car", "--dish", "kebab"]), 0)
            self.assertIn("excluded=1", buf.getvalue())
            self.assertNotIn("|B|", buf.getvalue())

class LedgerSpecTests(unittest.TestCase):
    SPEC = """area: Piazza Demo (max 30 min in auto)
dish: kebab
mode: car
max_min: 30
origin_query: Piazza+Demo
query: Google Maps: kebab vicino Piazza Demo
zone: Centro
limit: demo only
press: https://example.com/guide (2021)
place: a | Demo Kebab | Demo Kebab City | Via Uno 1 | 4.7 | 1000 | 2.2 | 7 | read newest 5 1 | blocked 4,6 (20) | prezzo da recensione
place: b | Far Kebab | Far Kebab City | Via Due 2 | 4.4 | 300 | 10 | 34 | read newest 5 0 | not_checked |
place: c | Shut Kebab | Shut Kebab City | Via Tre 3 | 4.5 | 700 | ? | closed | not_checked | not_checked | guida 2021
sample: a | 5 | Il recensore loda la carne succosa.
"""
    def build(self):
        from bacco.__main__ import build_ledger, parse_spec
        return build_ledger(parse_spec(self.SPEC), now=datetime(2026, 11, 30, 12, 0, tzinfo=timezone.utc))
    def test_spec_builds_a_valid_ledger(self):
        data = self.build()
        errors, warnings = audit(data, now=datetime(2026, 11, 30, 12, 5, tzinfo=timezone.utc))
        self.assertEqual(errors, [])
        ids = {s["id"] for s in data["sources"]}
        self.assertTrue({"maps-a", "dir-a", "ta-a", "press-1"} <= ids)
        self.assertNotIn("dir-c", ids)
    def test_limits_and_closures_become_exclusions(self):
        data = self.build()
        report = render(data, [])
        excluded = report.split("## Esclusi dai vincoli")[1].split("##")[0]
        self.assertIn("Far Kebab: outside area", excluded)
        self.assertIn("Shut Kebab: closed for requested time", excluded)
        self.assertNotIn("Demo Kebab", excluded)
    def test_cli_ledger_runs_check(self):
        with tempfile.TemporaryDirectory() as d:
            spec, out = Path(d)/"spec.txt", Path(d)/"research.json"
            spec.write_text(self.SPEC)
            self.assertEqual(main(["ledger", str(spec), "--out", str(out)]), 0)
            self.assertEqual(main(["check", str(out)]), 0)

class BacktestTests(unittest.TestCase):
    def test_backtest_reports_finalist_ranks(self):
        from bacco.__main__ import backtest
        with tempfile.TemporaryDirectory() as d:
            (Path(d)/"c.txt").write_text("\n".join([
                "Press Pick|4.2|900||41.001|12.0|Kebab|1|e00001",
                "High Rated|4.9|2000||41.002|12.0|Kebab|1|e00002",
                "Gone Star|5.0|5000||41.003|12.0|Kebab|1|e00003|closed"]))
            cases = [{"name": "demo", "candidates": "c.txt", "dish": "kebab", "origin": [41.0, 12.0],
                      "mode": "car", "max_min": 30, "boost": ["Press"], "expected": ["Press Pick", "High Rated"]}]
            out = backtest(cases, Path(d))
        self.assertIn("demo:1,2", out)
        self.assertIn("BEST:", out)

if __name__=='__main__':unittest.main()
