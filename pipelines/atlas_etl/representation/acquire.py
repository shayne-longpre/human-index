"""Explicitly fetch missing r22 inputs and verify them against the published lock."""

import json
import shutil
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.request import Request, urlopen

from ..core import artifact_record
from .common import LOCK


def acquire():
    records = json.loads(LOCK.read_bytes())["artifacts"]
    for entry in records:
        target = Path(entry["path"])
        pin = {key: entry[key] for key in ("bytes", "sha256")}
        if target.is_file():
            if artifact_record(target) != pin:
                raise ValueError(f"Existing file differs from source lock: {target}")
            continue
        target.parent.mkdir(parents=True, exist_ok=True)
        with TemporaryDirectory(dir=target.parent) as tmp:
            staging = Path(tmp) / target.name
            request = Request(
                entry["url"], headers={"User-Agent": "Atlas-of-Humanity population research"}
            )
            with urlopen(request, timeout=90) as response, staging.open("wb") as stream:
                shutil.copyfileobj(response, stream)
            if artifact_record(staging) != pin:
                raise ValueError(f"Publisher response differs from source lock: {entry['id']}")
            staging.replace(target)
    print(f"Verified {len(records)} historical population inputs")


if __name__ == "__main__":
    acquire()
