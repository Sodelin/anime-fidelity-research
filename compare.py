"""Compare verified local Tenchi Muyo GXP prefixes without altering the torrents."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess

import numpy as np
from PIL import Image


HERE = Path(__file__).resolve().parent
RATE = 4
LIMIT = 112
PREFIX_CAP = 64 * 1024 * 1024
EPISODES = {7: (74, 94), 25: (5, 101)}
RELEASES = {
    "exiled": ("40b90a3cc86979914ad1e5272204fd3ab1760e42", r"_Ep(\d{2})_"),
    "sxales": ("7e5bbfbb60e991d9957b204cb8851f58871e5367", r"^Tenchi Muyo GXP - (\d{2})(?: END)? \("),
}


def bencode(raw, index=0):
    """Return one decoded bencode value and the offset immediately after it."""
    lead = raw[index:index + 1]
    if lead == b"i":
        end = raw.index(b"e", index)
        return int(raw[index + 1:end]), end + 1
    if lead in (b"l", b"d"):
        items = []
        index += 1
        while raw[index:index + 1] != b"e":
            value, index = bencode(raw, index)
            items.append(value)
        return (dict(zip(items[::2], items[1::2], strict=True)) if lead == b"d" else items), index + 1
    colon = raw.index(b":", index)
    size = int(raw[index:colon])
    end = colon + 1 + size
    assert 0 <= size and end <= len(raw)
    return raw[colon + 1:end], end


def torrent_metadata(path, expected_hash):
    raw = path.read_bytes()
    assert raw.startswith(b"d") and len(raw) <= 2 * 1024 * 1024
    index = 1
    while raw[index:index + 1] != b"e":
        name, start = bencode(raw, index)
        value, index = bencode(raw, start)
        if name == b"info":
            assert hashlib.sha1(raw[start:index]).hexdigest() == expected_hash
            return value
    raise ValueError("Torrent metadata is missing its info dictionary.")


def verified_prefix(key, inputs, number):
    expected_hash, episode_pattern = RELEASES[key]
    torrent_path, resume_path, root = inputs
    info = torrent_metadata(torrent_path, expected_hash)
    raw_resume = resume_path.read_bytes()
    resume, decoded = bencode(raw_resume)
    assert decoded == len(raw_resume)
    assert resume[b"info-hash"].hex() == expected_hash
    pieces = resume[b"pieces"]
    expected = info[b"pieces"]
    assert 20 * len(pieces) == len(expected)
    piece_size = info[b"piece length"]
    spans = []
    offset = 0
    root = root.resolve(strict=True)
    assert root.is_dir()
    selected = []
    for item in info[b"files"]:
        relative = [part.decode() for part in item[b"path"]]
        assert all(p not in ("", ".", "..") and not any(x in p for x in "/\\:") for p in relative)
        path = root.joinpath(*relative)
        if not path.is_file():
            path = path.with_name(path.name + ".!qB")
        assert path.resolve().is_relative_to(root)
        length = item[b"length"]
        spans.append((offset, offset + length, path))
        match = re.search(episode_pattern, relative[-1])
        if match and int(match[1]) == number and relative[-1].endswith(".mkv"):
            selected.append((offset, offset + length, relative[-1]))
        offset += length
    start, end, name = selected.pop()
    assert not selected
    first = start // piece_size
    cap = min((end - 1) // piece_size + 1, (start + PREFIX_CAP) // piece_size)
    prefix = bytearray()
    for index in range(first, cap):
        if not pieces[index] & 1:
            break
        begin = index * piece_size
        stop = min(begin + piece_size, offset)
        block = bytearray()
        for left, right, path in spans:
            a, b = max(begin, left), min(stop, right)
            if a >= b:
                continue
            with path.open("rb") as source:
                assert os.fstat(source.fileno()).st_size == right - left
                source.seek(a - left)
                block.extend(source.read(b - a))
        assert len(block) == stop - begin
        assert hashlib.sha1(block).digest() == expected[20 * index:20 * (index + 1)]
        prefix.extend(block[max(start - begin, 0):min(end - begin, len(block))])
    if len(prefix) < 8 * 1024 * 1024:
        raise RuntimeError("Too little verified prefix for an honest comparison.")
    return prefix, {
        "episode": number, "torrent_hash": expected_hash, "name": name,
        "verified_prefix_bytes": len(prefix), "verified_prefix_sha256": hashlib.sha256(prefix).hexdigest(),
        "verified_torrent_pieces": sum(b & 1 for b in pieces), "torrent_pieces": len(pieces),
    }


def rows(prefix, filters, seconds, *, size, pixels="rgb24", loglevel="error"):
    command = ["ffmpeg", "-hide_banner", "-loglevel", loglevel, "-xerror", "-threads", "1",
               "-filter_threads", "1", "-t", str(seconds + 1), "-i", "pipe:0", "-map", "0:v:0", "-an", "-sn",
               "-t", str(seconds), "-vf", filters, "-fps_mode", "passthrough", "-threads", "1",
               "-pix_fmt", pixels, "-f", "rawvideo", "pipe:1"]
    result = subprocess.run(command, input=prefix, capture_output=True, timeout=35)
    if result.returncode != 0:
        raise RuntimeError(result.stderr.decode(errors="replace")[-450:])
    w, h = size
    channels = 3 if pixels == "rgb24" else 1
    return np.frombuffer(result.stdout, dtype=np.uint8).reshape(-1, h, w, channels), result.stderr


def fingerprints(frames):
    """Center-region luma similarity ignores the exact outer border being compared."""
    arr = frames[:, 2:-2, 2:-2, :].reshape(len(frames), -1).astype(np.float64)
    arr -= arr.mean(axis=1, keepdims=True)
    return arr / np.maximum(np.linalg.norm(arr, axis=1, keepdims=True), 1)


def coarse(prefix):
    frames, _ = rows(prefix, f"fps={RATE},scale=32:24:flags=area,setsar=1", LIMIT,
                     size=(32, 24), pixels="gray")
    assert len(frames) == LIMIT * RATE
    return frames


def exact(prefix, around):
    lo, hi = max(around - .55, 0), around + .55
    data, raw = rows(prefix, f"select='between(t,{lo:.3f},{hi:.3f})',showinfo,"
                     "scale=640:480:flags=bicubic,setsar=1",
                     hi + 1, size=(640, 480), loglevel="info")
    times = [float(x) for x in re.findall(rb"\bn:\s*\d+\s+pts:\s*-?\d+\s+pts_time:([0-9.]+)", raw)]
    assert len(times) == len(data) and len(times) >= 10
    return data, times


def fine_fingerprints(frames):
    small = np.stack([np.array(Image.fromarray(img).convert("L").resize((32, 24), Image.Resampling.BOX))
                      for img in frames])
    return fingerprints(small[..., None])


def matched_frame_pair(a, b, coarse_a, coarse_b, target):
    ref = target * RATE
    coarse_a_score, coarse_b_score = fingerprints(coarse_a), fingerprints(coarse_b)
    choices = np.arange(max(0, ref - 10 * RATE), min(len(coarse_b), ref + 10 * RATE + 1))
    best = int(choices[np.argmax(coarse_b_score[choices] @ coarse_a_score[ref])])
    fa, ta = exact(a, target)
    fb, tb = exact(b, best / RATE)
    ia = min(range(len(ta)), key=lambda i: abs(ta[i] - target))
    scores = fine_fingerprints(fb) @ fine_fingerprints(fa)[ia]
    ib = int(scores.argmax())
    score = float(scores[ib])
    if score < .97:
        raise RuntimeError(f"Candidate match was ambiguous at {target}s ({score:.4f}).")
    return fa[ia], fb[ib], ta[ia], tb[ib], score


def dark_edges(frame):
    gray = np.asarray(Image.fromarray(frame).convert("L"))
    bands = (gray[:, 24:-24], gray[:, 24:-24][::-1],
             gray[24:-24].T, gray[24:-24].T[::-1])
    def consecutive_dark_rows(band):
        return next((i for i, row in enumerate(band) if (row < 25).mean() < .94), len(band))
    return {name: consecutive_dark_rows(band)
            for name, band in zip(("top", "bottom", "left", "right"), bands, strict=True)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=HERE / "local-evidence")
    for key in RELEASES:
        parser.add_argument(f"--{key}-torrent", type=Path, required=True)
        parser.add_argument(f"--{key}-resume", type=Path, required=True)
        parser.add_argument(f"--{key}-dir", type=Path, required=True,
                            help="Directory containing the release's episode files.")
    args = parser.parse_args()
    out = args.out.resolve()
    out.mkdir(parents=True, exist_ok=True)
    inputs = {key: [getattr(args, f"{key}_{suffix}") for suffix in ("torrent", "resume", "dir")]
              for key in RELEASES}
    dataset = []
    for number, times in EPISODES.items():
        left, left_record = verified_prefix("exiled", inputs["exiled"], number)
        right, right_record = verified_prefix("sxales", inputs["sxales"], number)
        ca, cb = coarse(left), coarse(right)
        record = {"episode": number, "left": left_record, "right": right_record, "frames": []}
        for n, target in enumerate(times, 1):
            a, b, ta, tb, score = matched_frame_pair(left, right, ca, cb, target)
            ident = f"e{number:02d}-{n}"
            for label, rgb in (("exiled", a), ("sxales", b)):
                Image.fromarray(rgb).save(out / f"{ident}-{label}.webp", lossless=True)
            if ident in {"e07-2", "e25-1"}:
                panel = Image.new("RGB", (1284, 480), (32, 32, 34))
                panel.paste(Image.fromarray(a), (0, 0))
                panel.paste(Image.fromarray(b), (644, 0))
                panel.save(out / f"{ident}-pair.webp", lossless=True)
            sample = {"id": ident, "exiled_seconds": ta, "sxales_seconds": tb,
                      "center_luma_correlation": round(score, 6),
                      "dark_edges_at_640x480": {"exiled": dark_edges(a), "sxales": dark_edges(b)}}
            record["frames"].append(sample)
            print(json.dumps(sample), flush=True)
        dataset.append(record)
    (out / "evidence.json").write_text(json.dumps(dataset, indent=2) + "\n", encoding="utf8")


if __name__ == "__main__":
    main()
