"""Exercise the reviewed match locally, with optional replay exports."""
import argparse
import csv
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
HOME = Path(os.environ.get("OUTSIDE_HOME") or Path.home() / ".config/outside")


def outside(*args):
    subprocess.run(["node", ROOT / "bin/outside.mjs", *args], check=True)


def check_replay(path):
    metadata = subprocess.check_output([
        "ffprobe", "-v", "error", "-show_entries",
        "stream=codec_type,width,height,nb_frames,r_frame_rate,duration",
        "-of", "json", path,
    ])
    streams = json.loads(metadata)["streams"]
    assert any(s["codec_type"] == "audio" for s in streams), path
    video, = [s for s in streams if s["codec_type"] == "video"]
    assert (video["width"], video["height"]) == (1920, 1080), path
    assert video["nb_frames"] == "1200" and video["r_frame_rate"] == "30/1", path
    assert float(video["duration"]) == 40, path
    print(f"{path.name} · 1,200 frames · 1080p · 40 seconds · audio")


def run(folder, clip):
    job = folder / "final"
    command = ["analyze", clip, "--example"] if clip else ["sample"]
    outside(*command, "--local", "--out", job)
    outside("verify", job)
    receipt = json.loads((job / "receipt.json").read_text())
    assert receipt["runtime"] == "local"
    assert len(receipt["files"]) == 23
    assert set(receipt["output"]) == ({"report.pdf", "marked.mp4"} if clip else {"report.pdf"})
    with (job / "report.pdf").open("rb") as report:
        assert report.read(5) == b"%PDF-"
    with (job / "data/tracks.csv").open(encoding="utf-8", newline="") as tracks:
        labels = {row["track"]: row["label"] for row in csv.DictReader(tracks)}
    assert labels["A32"] == "20 Mac Allister"
    subprocess.run([sys.executable, ROOT / "tools/check_example.py", job,
                    HOME / "matches/3869685"], check=True)
    if clip:
        check_replay(job / "marked.mp4")
        focus = folder / "run.mp4"
        outside("focus", clip, "--from", job, "--player", "A32", "--out", focus)
        check_replay(focus)


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Run without -O to enable the demo checks.")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("clip", nargs="?", type=Path, help="Original reviewed 40-second MP4")
    args = parser.parse_args()
    with tempfile.TemporaryDirectory(prefix="outside-demo-") as tmp:
        run(Path(tmp), args.clip)
