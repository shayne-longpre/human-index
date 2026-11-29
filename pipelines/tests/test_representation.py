import gzip
import json
import unittest
from pathlib import Path

from pipelines.atlas_etl.core import artifact_record

BASE = Path("apps/web/public/atlas/releases/atlas-mvp-2026-11-28-r22")
PARENT = BASE.with_name("atlas-mvp-2026-11-28-r21")


def read(path):
    raw = (BASE / path).read_bytes()
    return json.loads(gzip.decompress(raw) if path.endswith(".gzip") else raw)


class PopulationRepresentation(unittest.TestCase):
    def test_release_pins_and_population_records(self):
        manifest = read("manifest.json")
        historical = read(manifest["progress_pilot"]["representation_file"])
        refs = {c["metric_id"]: c for c in manifest["condition_evidence"]}
        files = {
            mid: read(refs[mid]["data_file"]) for mid in {r["metric"] for r in historical["rows"]}
        }
        records = {mid: {row["id"]: row for row in d["observations"]} for mid, d in files.items()}
        for r in historical["rows"]:
            original = records[r["metric"]][r["id"]]
            self.assertEqual(r["value"], original["value"])
            self.assertEqual(r["start"], original["start_year"])
            self.assertLess(r["start"], r["end"])
            self.assertTrue(r["source_id"] and r["locator"] and r["method"] and r["frame"])
        old = json.loads((PARENT / "manifest.json").read_bytes())
        for name, digest in old["artifacts"].items():
            self.assertEqual(manifest["artifacts"][name], digest)
        for name, digest in manifest["artifacts"].items():
            self.assertEqual(artifact_record(BASE / name), digest)
        history = read("progress/history.json")
        links = {key for row in historical["rows"] for key in row["links"]}
        matches = sum(r["metric"] + "|" + r["id"] in links for r in history)
        self.assertEqual(
            manifest["progress_pilot"]["representation_summary"],
            {
                "historical_total": len(history),
                "historical_with_frame": matches,
                "records": len(historical["rows"]),
            },
        )
        self.assertEqual(
            historical["history_audit"],
            {
                "with scoped population evidence": matches,
                "without a compatible denominator": len(history) - matches,
            },
        )

    def test_every_population_link_resolves_to_contemporaneous_source_evidence(self):
        manifest = read("manifest.json")
        rows = read(manifest["progress_pilot"]["representation_file"])["rows"]
        metrics = {link.split("|", 1)[0] for row in rows for link in row["links"]}
        source_rows = {
            ref["metric_id"]: {r["id"]: r for r in read(ref["data_file"])["observations"]}
            for ref in manifest["condition_evidence"]
            if ref["metric_id"] in metrics
        }
        for row in rows:
            for link in row["links"]:
                metric, record = link.split("|", 1)
                source = source_rows[metric][record]
                self.assertLess(
                    max(source["start_year"], row["start"]),
                    min(source["end_year_exclusive"], row["end"]),
                    (row["id"], link),
                )

    def test_partial_identification_and_reference_populations(self):
        rows = read("conditions/r22/excavated_caries_people.json.gzip")["observations"]
        self.assertEqual(sum(r["attributes"]["frame_size"] for r in rows), 116)
        self.assertEqual(sum(r["attributes"]["assessed"] for r in rows), 101)
        self.assertEqual((sum(r["lower"] for r in rows), sum(r["upper"] for r in rows)), (50, 65))
        for r in rows:
            expected = sum(
                s["excavated"] * s["affected"] / s["assessed"] for s in r["attributes"]["strata"]
            )
            self.assertAlmostEqual(r["value"], expected, places=3)
        village = read("conditions/r22/catal_health_context.json.gzip")["observations"][0]
        self.assertEqual((village["value"], village["lower"], village["upper"]), (None, 600, 800))
        self.assertIn("peak", village["attributes"]["alternative"].lower())

    def test_census_vital_statistics_and_held_out_checks(self):
        d = read("conditions/r22/enumerated_enslavement.json.gzip")
        national = {
            r["start_year"]: r for r in d["observations"] if r["attributes"]["level"] == "national"
        }
        self.assertEqual(len(national), 8)
        self.assertEqual(
            (national[1860]["value"], national[1860]["attributes"]["frame_size"]), (3953760, 31443321)
        )
        self.assertIn("3,757", national[1800]["attributes"]["method"])
        for year, r in national.items():
            regions = [
                s
                for s in d["observations"]
                if s["start_year"] == year and s["attributes"]["level"] == "region"
            ]
            self.assertEqual(
                sum(s["attributes"]["frame_size"] for s in regions), r["attributes"]["frame_size"]
            )
            self.assertEqual(sum(s["value"] for s in regions), r["value"])
            self.assertEqual(
                sum(
                    s["value"]
                    for s in d["observations"]
                    if s["start_year"] == year and s["attributes"]["level"] == "state"
                ),
                r["value"],
            )
        scb = read("conditions/r22/registered_deaths_sweden.json.gzip")["observations"]
        self.assertIsNone(scb[0]["attributes"]["crude_deaths_per_1000"])
        for a, b in zip(scb, scb[1:]):
            midpoint = (a["attributes"]["frame_size"] + b["attributes"]["frame_size"]) / 2
            self.assertAlmostEqual(
                b["attributes"]["crude_deaths_per_1000"], 1000 * b["value"] / midpoint
            )
        for row in read("conditions/r22/clio_life_population.json.gzip")["observations"]:
            if row["attributes"]["temporal_population_estimate"]:
                p = row["derivation"]["parameters"]
                a, b = p["endpoints"]
                self.assertTrue(a < row["start_year"] < b and b - a <= 10)
                self.assertGreaterEqual(
                    p["holdout"]["within_five_percent"] / p["holdout"]["tested"], 0.8
                )
                self.assertTrue(row["attributes"]["alternative"])

    def test_contexts_keep_scope_and_alternate_counts(self):
        polaris = read("conditions/r22/polaris_population_context.json.gzip")
        for r in polaris["observations"]:
            self.assertTrue(
                all(
                    a <= r["start_year"] and r["end_year_exclusive"] <= b
                    for a, b, _ in r["attributes"]["date_scopes"].values()
                )
            )
            self.assertTrue(r["attributes"]["linked"])
            self.assertTrue(r["derivation"]["parameters"]["codebook_sha256"])
        jomon = next(r for r in polaris["observations"] if r["support_id"] == "jp_jomon_3")
        self.assertEqual(
            (jomon["attributes"]["frame"], jomon["lower"], jomon["upper"]),
            ("typical polity in the source region", 400, 1000),
        )
        society = read("conditions/r22/social_practice_population.json.gzip")
        babylon = next(
            r
            for r in society["observations"]
            if r["start_year"] == -1999 and r["support_id"] == "Cj4"
        )
        self.assertEqual((babylon["lower"], babylon["upper"], babylon["value"]), (50001, None, None))
        d = read("conditions/r22/polity_justice_population.json.gzip")
        for row in d["observations"]:
            scopes = row["attributes"]["date_scopes"]
            self.assertTrue(
                all(
                    a <= row["start_year"] and b >= row["end_year_exclusive"]
                    for a, b, _ in scopes.values()
                )
            )
            self.assertGreaterEqual(len(scopes), 2)
        row = read("conditions/r22/domesday_status.json.gzip")["observations"][0]
        self.assertEqual(row["value"], 28100)
        self.assertEqual(row["attributes"]["household_residents"], 98350)
        self.assertIsNone(row.get("upper"))
