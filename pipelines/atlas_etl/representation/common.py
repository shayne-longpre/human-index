import gzip
import json
from pathlib import Path

from ..core import artifact_record
from ..conditions.common import observation

BASE = Path("apps/web/public/atlas/releases/atlas-mvp-2026-11-28-r21")
RELEASE = "atlas-mvp-2026-11-28-r22"
RAW = Path("data/raw/representation/2026-11-28")
LOCK = Path("data/registry/representation-source-lock.json")
DECISIONS = Path("data/decisions/representation-cases-v1.json")
VERSION = "population-representation-v1"


class Evidence:
    def __init__(self):
        self.manifest = json.loads((BASE / "manifest.json").read_bytes())
        self.inputs = {}
        self.decisions = json.loads(DECISIONS.read_bytes())
        self.lock = json.loads(LOCK.read_bytes())

    def read(self, filename):
        file = BASE / filename
        if artifact_record(file) != self.manifest["artifacts"][filename]:
            raise ValueError(f"Changed release input {filename}")
        self.inputs[filename] = self.manifest["artifacts"][filename]
        raw = file.read_bytes()
        return json.loads(gzip.decompress(raw) if filename.endswith(".gzip") else raw)

    def marker(self, code):
        if not hasattr(self, "_markers"):
            self._markers = {s["id"]: s["point"] for s in self.condition("basic_water")["supports"]}
        return self._markers[code]

    def condition(self, slug):
        ref = next(
            c for c in self.manifest["condition_evidence"] if c["metric_id"] == "condition:" + slug
        )
        return self.read(ref["data_file"])


def derived(
    key,
    support,
    start,
    end,
    value,
    source,
    inputs,
    parameters,
    assumption,
    *,
    basis="source_year",
    **kwargs,
):
    return observation(
        key,
        support,
        start,
        value,
        source,
        " + ".join(inputs),
        end_year_exclusive=end,
        temporal_basis=basis,
        status="known",
        evidence_kind="atlas_inference",
        derivation=dict(
            id=VERSION, version="1.0", input_ids=inputs, parameters=parameters, rationale=assumption
        ),
        **kwargs,
    )


def support(code, name, point, note):
    return dict(
        id=code,
        label=name,
        point=point,
        kind="reference_location" if point else "source_area",
        placement_note=note,
    )
