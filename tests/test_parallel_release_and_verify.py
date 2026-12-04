import csv
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "pipeline"))

import build_release  # noqa: E402
import dropped_credit  # noqa: E402
import promote_release  # noqa: E402
import verify  # noqa: E402
import verify_authors  # noqa: E402
import verify_global  # noqa: E402


class ParallelReleaseAndVerifyTests(unittest.TestCase):
    def test_cached_institutions_matches_sequential_order(self):
        with tempfile.TemporaryDirectory() as tmp:
            cache = Path(tmp) / "cache"
            # Same institution appears in multiple venues/years with different metadata;
            # parallel execution must still pick the first one in venue/year order.
            specs = [
                ("v_a", "2020", [("https://openalex.org/I1", "US", "education")]),
                ("v_b", "2020", [("https://openalex.org/I1", "CA", "company"),
                                 ("https://openalex.org/I2", "DE", "education")]),
                ("v_c", "2021", [("https://openalex.org/I2", "FR", "nonprofit"),
                                 ("https://openalex.org/I3", "JP", "education")]),
                ("v_d", "2021", [("https://openalex.org/I4", "GB", "education")]),
                ("v_e", "2022", [("https://openalex.org/I5", "CN", "education")]),
            ]
            venues = []
            for v, y, insts in specs:
                venues.append({"key": v})
                p = cache / v / y / "works.jsonl"
                p.parent.mkdir(parents=True, exist_ok=True)
                work = {
                    "id": f"W_{v}_{y}",
                    "authorships": [
                        {"institutions": [{"id": iid, "country_code": cc, "type": typ}
                                          for iid, cc, typ in insts]}
                    ],
                }
                p.write_text(json.dumps(work) + "\n")
            registry = {"areas": {"area1": {"venues": venues}}}
            wanted = {f"https://openalex.org/I{i}" for i in range(1, 6)}

            seq = build_release.cached_institutions(cache, registry, wanted, workers=1)
            for _ in range(3):
                par = build_release.cached_institutions(cache, registry, wanted, workers=8)
                self.assertEqual(par, seq)
            self.assertEqual(seq["https://openalex.org/I1"], {"country": "US", "type": "education"})
            self.assertEqual(seq["https://openalex.org/I2"], {"country": "DE", "type": "education"})

    def test_validate_parallel_author_csv_chunks_with_utf8(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "release"
            out.mkdir()
            registry = {
                "areas": {
                    "circuits": {
                        "name": "Circuits",
                        "default_on": True,
                        "venues": [{"key": "isscc"}],
                    }
                }
            }
            inst_id = "https://openalex.org/I100"
            inst_name = "Universität München — 東京大学"
            (out / "institutions.json").write_text(
                json.dumps({inst_id: {"name": inst_name, "country": "DE", "type": "education"}})
            )
            n_authors = 20000
            total_credit = round(n_authors * 0.05, 5)
            with (out / "inst-area-year.csv").open("w", newline="") as f:
                w = csv.writer(f)
                w.writerow(["institution_id", "institution_name", "area", "year", "pub_count", "adjusted_count"])
                w.writerow([inst_id, inst_name, "circuits", "2024", str(n_authors), str(total_credit)])
            with (out / "inst-venue-year.csv").open("w", newline="") as f:
                w = csv.writer(f)
                w.writerow(["institution_id", "institution_name", "area", "venue", "year", "pub_count", "adjusted_count"])
                w.writerow([inst_id, inst_name, "circuits", "isscc", "2024", str(n_authors), str(total_credit)])
            (out / "circuits.json").write_text(
                json.dumps([{"i": inst_id, "n": inst_name, "y": 2024, "p": n_authors, "a": total_credit}])
            )
            (out / "circuits").mkdir()
            (out / "circuits" / "isscc.json").write_text(
                json.dumps([{"i": inst_id, "n": inst_name, "y": 2024, "p": n_authors, "a": total_credit}])
            )
            author_csv = out / "author-info.csv"
            with author_csv.open("w", newline="") as f:
                w = csv.writer(f)
                w.writerow(["author_id", "author_name", "institution_id", "area", "year", "adjusted_count"])
                for i in range(n_authors):
                    w.writerow([f"https://openalex.org/A{i}", f"Author Étienne {i}", inst_id, "circuits", "2024", "0.05"])
            self.assertGreater(author_csv.stat().st_size, 1024 * 1024)

            seq = build_release.validate(out, registry, workers=1)
            par = build_release.validate(out, registry, workers=8)
            self.assertEqual(par, seq)

            # Corrupt a row near the end (different chunk) and verify parallel validate catches it.
            with author_csv.open("a", newline="") as f:
                csv.writer(f).writerow(["https://openalex.org/A999999", "Bad", inst_id, "circuits", "2024", "-0.1"])
            with self.assertRaises(ValueError):
                build_release.validate(out, registry, workers=8)

    def test_verify_and_verify_global_parallel_match_sequential(self):
        with tempfile.TemporaryDirectory() as tmp:
            cache = Path(tmp) / "cache"
            affil_map = {"Uni A": {"status": "auto", "institution_id": "https://openalex.org/I1",
                                   "institution_name": "Uni A", "institution_type": "education", "country_code": "US"}}
            venues = []
            for idx, v in enumerate(["v1", "v2", "v3", "v4"]):
                venues.append({"key": v, "expected_per_year": [1, 10], "years": {"2024": {"source": "openalex", "count": 2}}})
                p = cache / v / "2024" / "works.jsonl"
                p.parent.mkdir(parents=True, exist_ok=True)
                works = [
                    {
                        "id": f"W_{v}_1",
                        "title": f"Paper One {v}",
                        "type": "article",
                        "authorships": [
                            {"author_name": "Alice Smith", "institutions": [
                                {"id": "https://openalex.org/I1", "display_name": "Uni A",
                                 "country_code": "US", "type": "education", "lineage": ["I1", "I0"]}
                            ]}
                        ],
                    },
                    {
                        "id": f"W_{v}_2",
                        "title": f"Paper Two {v}",
                        "type": "article",
                        "authorships": [
                            {"author_name": "Bob Jones", "raw_affiliations": ["Uni A"]}
                        ],
                    },
                ]
                p.write_text("\n".join(json.dumps(w) for w in works) + "\n")
            areas = {"areas": {"area1": {"name": "Area 1", "default_on": True, "venues": venues}}}

            orig_cache = verify.CACHE_DIR
            try:
                verify.CACHE_DIR = str(cache)
                seq_args = SimpleNamespace(area=None, workers=1, sequential=True)
                par_args = SimpleNamespace(area=None, workers=4, sequential=False)
                vy_seq, gl_seq, ni_seq = verify.compute_quality_scan(areas, seq_args, affil_map)
                vy_par, gl_par, ni_par = verify.compute_quality_scan(areas, par_args, affil_map)
                self.assertEqual(vy_par, vy_seq)
                self.assertEqual(gl_par, gl_seq)
                self.assertEqual(ni_par, ni_seq)
            finally:
                verify.CACHE_DIR = orig_cache

            vnames = [v["key"] for v in venues]
            st_seq, us_seq = verify_global.scan_cache(str(cache), vnames, affil_map, set(), workers=1)
            st_par, us_par = verify_global.scan_cache(str(cache), vnames, affil_map, set(), workers=4)
            self.assertEqual(st_par, st_seq)
            self.assertEqual(us_par, us_seq)

            dc_seq = dropped_credit.scan(str(cache), areas, affil_map, {}, workers=1)
            dc_par = dropped_credit.scan(str(cache), areas, affil_map, {}, workers=4)
            self.assertEqual(dc_par["total"], dc_seq["total"])
            self.assertEqual(dc_par["reasons"], dc_seq["reasons"])
            self.assertEqual(dc_par["by_venue"], dc_seq["by_venue"])

            va_seq = verify_authors.scan(str(cache), areas, workers=1)
            va_par = verify_authors.scan(str(cache), areas, workers=4)
            self.assertEqual(va_par["venues"], va_seq["venues"])
            self.assertEqual(va_par["zero"], va_seq["zero"])

    def test_promote_release_parallel_store_and_validate(self):
        import hashlib
        from unittest.mock import patch
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            cache = root / "cand_cache"
            release = root / "release"
            release.mkdir()
            (root / "data").mkdir()
            (root / "site/data").mkdir(parents=True)
            for rel in ("data/areas.json", "data/affiliation-map.csv", "data/institution-aliases.csv", "data/excluded-works.csv"):
                (root / rel).write_text("x\n")
            files = []
            for v in ("v1", "v2", "v3", "v4"):
                p = cache / v / "2024" / "works.jsonl"
                p.parent.mkdir(parents=True, exist_ok=True)
                p.write_text(json.dumps({"id": f"W_{v}"}) + "\n")
                files.append({"venue": v, "year": 2024, "sha256": hashlib.sha256(p.read_bytes()).hexdigest()})
            art = release / "institutions.json"
            art.write_text("{}\n")
            manifest = {
                "validation": {"status": "passed"},
                "field": "ece",
                "input_hashes": {},
                "code_hashes": {},
                "artifacts": {"institutions.json": {"sha256": hashlib.sha256(art.read_bytes()).hexdigest(), "bytes": 3}},
                "refresh": {"files": files},
            }
            (release / "manifest.json").write_text(json.dumps(manifest))
            with patch.object(promote_release, "ROOT", root):
                m, found = promote_release.validate_candidate(cache, release, workers=4)
                self.assertEqual(len(found), 4)
                self.assertEqual(m["field"], "ece")


if __name__ == "__main__":
    unittest.main()
