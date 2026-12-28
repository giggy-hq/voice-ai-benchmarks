#!/usr/bin/env python3
"""
Reproducible Giggy Batch TTS Quality Parity and Completion-Time Benchmark.

Zero external dependencies (Python 3.10+ stdlib only).
Usage:
  GIGGY_API_KEY=giggy_sk_... python scripts/benchmark_batch.py --mode parity
  GIGGY_API_KEY=giggy_sk_... python scripts/benchmark_batch.py --mode probe

Optional:
  --save-audio-dir samples/batch_parity   Save downloaded MP3 pairs for public listening
  --base-url https://api.giggy.ai         Override API base URL
"""

from __future__ import annotations

import argparse
import csv
import datetime as dt
import hashlib
import json
import math
import os
import re
import statistics
import sys
import time
import urllib.error
import urllib.request
import uuid
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
RUNS_JSONL = REPO_ROOT / "batch_tts_runs.jsonl"
PARITY_JSON = REPO_ROOT / "batch_quality_parity.json"
COMPLETION_CSV = REPO_ROOT / "batch_completion_times.csv"
README_MD = REPO_ROOT / "README.md"

PARITY_PROMPTS = [
    {
        "id": "en_literary_narration",
        "language": "en",
        "language_label": "English",
        "seed": 510001,
        "text": (
            "Before sunrise, the coastal train slowed along the stone viaduct while low mist drifted "
            "across the tidal flats and settled around the harbour pilings."
        ),
    },
    {
        "id": "en_technical_docs",
        "language": "en",
        "language_label": "English",
        "seed": 510002,
        "text": (
            "Configure the worker pool with a maximum concurrency of 16 jobs and a 300-second timeout. "
            "Responses return HTTP 202 with a Location header for asynchronous polling."
        ),
    },
    {
        "id": "en_expressive_tags",
        "language": "en",
        "language_label": "English",
        "seed": 510003,
        "text": (
            "[matter_of_fact] The archive finished indexing overnight. [pause] "
            "Every chapter is now ready for review in the shared library."
        ),
    },
    {
        "id": "es_narration",
        "language": "es",
        "language_label": "Spanish",
        "seed": 510004,
        "text": (
            "Al amanecer, el tren costero redujo la velocidad sobre el viaducto de piedra mientras "
            "la niebla cubría lentamente el puerto y las barcas amarradas."
        ),
    },
]

BASE_PARAGRAPH = (
    "When the morning fog lifted over the harbor, the ferry bell rang three times across the quiet water. "
    "Commuters stepped onto the wooden deck, pulling their coats tighter against the salt breeze as the engines "
    "settled into a steady rhythm. Along the pier, fishermen sorted crates of silver herring while gulls circled "
    "above the lighthouse, watching the first bright ribbon of sunlight spread across the bay. "
)


def make_text_of_length(target_chars: int) -> str:
    chunks = []
    total = 0
    while total < target_chars:
        chunks.append(BASE_PARAGRAPH)
        total += len(BASE_PARAGRAPH)
    text = "".join(chunks)[:target_chars].rstrip()
    if not text.endswith("."):
        text = text.rsplit(" ", 1)[0].rstrip(",;:") + "."
    return text


def parse_mp3_duration_s(mp3_bytes: bytes) -> float | None:
    """Pure-Python MPEG-1/2/2.5 Layer III duration parser (no ffprobe required)."""
    if not mp3_bytes or len(mp3_bytes) < 16:
        return None
    pos = 0
    # Skip leading ID3v2 tag if present.
    if mp3_bytes[:3] == b"ID3" and len(mp3_bytes) >= 10:
        size = (
            ((mp3_bytes[6] & 0x7F) << 21)
            | ((mp3_bytes[7] & 0x7F) << 14)
            | ((mp3_bytes[8] & 0x7F) << 7)
            | (mp3_bytes[9] & 0x7F)
        )
        pos = 10 + size

    # Bitrate tables (kbps) for Layer III: [MPEG1, MPEG2/2.5]
    bitrate_v1_l3 = [0, 32, 40, 48, 56, 64, 80, 96, 112, 128, 160, 192, 224, 256, 320, 0]
    bitrate_v2_l3 = [0, 8, 16, 24, 32, 40, 48, 56, 64, 80, 96, 112, 128, 144, 160, 0]
    sr_table = {
        3: [44100, 48000, 32000],  # MPEG 1
        2: [22050, 24000, 16000],  # MPEG 2
        0: [11025, 12000, 8000],   # MPEG 2.5
    }

    total_seconds = 0.0
    frames = 0
    n = len(mp3_bytes)
    while pos + 4 <= n:
        b0 = mp3_bytes[pos]
        b1 = mp3_bytes[pos + 1]
        if b0 != 0xFF or (b1 & 0xE0) != 0xE0:
            pos += 1
            continue
        version_id = (b1 >> 3) & 0x03
        layer = (b1 >> 1) & 0x03
        if version_id == 1 or layer != 1:  # Layer III only
            pos += 1
            continue
        b2 = mp3_bytes[pos + 2]
        br_idx = (b2 >> 4) & 0x0F
        sr_idx = (b2 >> 2) & 0x03
        padding = (b2 >> 1) & 0x01
        if br_idx in (0, 15) or sr_idx == 3:
            pos += 1
            continue
        bitrate = (bitrate_v1_l3[br_idx] if version_id == 3 else bitrate_v2_l3[br_idx]) * 1000
        sample_rate = sr_table[version_id][sr_idx]
        samples_per_frame = 1152 if version_id == 3 else 576
        frame_len = int((samples_per_frame / 8) * bitrate / sample_rate) + padding
        if frame_len < 4 or pos + frame_len > n:
            break
        total_seconds += samples_per_frame / sample_rate
        frames += 1
        pos += frame_len

    return round(total_seconds, 2) if frames > 0 else None


def api_request(
    url: str,
    method: str = "GET",
    headers: dict[str, str] | None = None,
    body: bytes | None = None,
    timeout: int = 120,
) -> tuple[int, dict[str, str], bytes]:
    req = urllib.request.Request(url, data=body, headers=headers or {}, method=method)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return resp.status, {k.lower(): v for k, v in resp.headers.items()}, resp.read()
    except urllib.error.HTTPError as exc:
        err_body = exc.read()
        raise RuntimeError(f"HTTP {exc.code} {method} {url}: {err_body.decode('utf-8', errors='replace')[:500]}") from exc


def fetch_public_voices(base_url: str, api_key: str) -> list[dict[str, Any]]:
    url = f"{base_url.rstrip('/')}/v1/integrations/voices?limit=100&offset=0"
    _, _, raw = api_request(url, headers={"Accept": "application/json", "xi-api-key": api_key})
    return json.loads(raw.decode("utf-8")).get("voices") or []


def pick_voice_for_language(voices: list[dict[str, Any]], language_label: str) -> dict[str, Any]:
    target = language_label.lower()
    for v in voices:
        lang = (v.get("language") or "").lower()
        if lang == target or target in lang:
            return v
    if not voices:
        raise RuntimeError("No public voices returned by /v1/integrations/voices")
    return voices[0]


def submit_tts_async(
    base_url: str,
    api_key: str,
    voice_id: str,
    text: str,
    mode: str,
    seed: int | None = None,
) -> dict[str, Any]:
    url = f"{base_url.rstrip('/')}/v1/text-to-speech"
    payload: dict[str, Any] = {
        "text": text,
        "voice_id": voice_id,
        "mode": mode,
        "output_format": "mp3_24000_160",
    }
    if seed is not None:
        payload["seed"] = seed

    headers = {
        "xi-api-key": api_key,
        "Content-Type": "application/json",
        "Accept": "application/json",
        "Prefer": "respond-async",
        "Idempotency-Key": f"bench-{mode}-{uuid.uuid4().hex[:16]}",
    }
    t0 = time.monotonic()
    admitted_iso = dt.datetime.now(dt.timezone.utc).isoformat()
    _, resp_headers, raw = api_request(
        url,
        method="POST",
        headers=headers,
        body=json.dumps(payload).encode("utf-8"),
    )
    meta = json.loads(raw.decode("utf-8"))
    gen_obj = meta.get("generation") if isinstance(meta.get("generation"), dict) else meta
    gen_uuid = gen_obj.get("generation_uuid") or gen_obj.get("id")
    if not gen_uuid:
        raise RuntimeError(f"Unexpected 202 payload (missing generation_uuid): {meta}")

    poll_url = resp_headers.get("location")
    if poll_url and poll_url.startswith("/"):
        poll_url = f"{base_url.rstrip('/')}{poll_url}"
    if not poll_url:
        poll_url = f"{base_url.rstrip('/')}/v1/generations/{gen_uuid}"

    poll_count = 0
    while True:
        poll_count += 1
        _, _, poll_raw = api_request(
            poll_url,
            method="GET",
            headers={"xi-api-key": api_key, "Accept": "application/json"},
        )
        poll_payload = json.loads(poll_raw.decode("utf-8"))
        state = poll_payload.get("generation") if isinstance(poll_payload.get("generation"), dict) else poll_payload
        st = (state.get("status") or "").lower()
        if st in ("completed", "failed", "cancelled"):
            t_done = time.monotonic()
            completed_iso = dt.datetime.now(dt.timezone.utc).isoformat()
            res_obj = state.get("result") if isinstance(state.get("result"), dict) else {}
            audio_url = (
                state.get("audio_url")
                or res_obj.get("audio_url")
                or res_obj.get("signed_url")
                or res_obj.get("url")
                or state.get("output_url")
                or res_obj.get("output_url")
            )
            audio_bytes = b""
            audio_sha256 = None
            duration_s = None
            if st == "completed" and audio_url:
                # Never forward xi-api-key to the signed R2 storage URL.
                _, _, audio_bytes = api_request(audio_url, method="GET", headers={})
                audio_sha256 = hashlib.sha256(audio_bytes).hexdigest()
                duration_s = parse_mp3_duration_s(audio_bytes)
            return {
                "generation_uuid": gen_uuid,
                "mode": mode,
                "status": st,
                "voice_id": voice_id,
                "seed": seed,
                "text_chars": len(text),
                "character_cost": int(resp_headers.get("character-cost") or len(text)),
                "credits_deducted": state.get("credits_deducted"),
                "queue_elapsed_ms": state.get("queue_elapsed_ms"),
                "inference_elapsed_ms": state.get("inference_elapsed_ms"),
                "admitted_at": admitted_iso,
                "completed_at": completed_iso,
                "wall_clock_s": round(t_done - t0, 3),
                "polls": poll_count,
                "audio_bytes_len": len(audio_bytes),
                "duration_s": duration_s,
                "audio_sha256": audio_sha256,
                "audio_bytes": audio_bytes,
                "request_id": resp_headers.get("request-id"),
            }
        # Poll quickly early to avoid adding artificial 2s rounding delay to short jobs.
        elapsed = time.monotonic() - t0
        time.sleep(0.5 if elapsed < 10.0 else 1.5)


def transcribe_stt(
    base_url: str,
    api_key: str,
    mp3_bytes: bytes,
    language: str,
    filename: str = "sample.mp3",
) -> dict[str, Any]:
    """Transcribe MP3 via /v1/audio/transcriptions to check round-trip intelligibility."""
    boundary = f"----GiggyBench{uuid.uuid4().hex}"
    parts: list[bytes] = []

    def add_field(name: str, value: str) -> None:
        parts.append(f"--{boundary}\r\n".encode("utf-8"))
        parts.append(f'Content-Disposition: form-data; name="{name}"\r\n\r\n'.encode("utf-8"))
        parts.append(f"{value}\r\n".encode("utf-8"))

    add_field("model", "giggy-stt")
    add_field("language", language)
    parts.append(f"--{boundary}\r\n".encode("utf-8"))
    parts.append(
        f'Content-Disposition: form-data; name="file"; filename="{filename}"\r\n'
        f"Content-Type: audio/mpeg\r\n\r\n".encode("utf-8")
    )
    parts.append(mp3_bytes)
    parts.append(f"\r\n--{boundary}--\r\n".encode("utf-8"))
    body = b"".join(parts)

    url = f"{base_url.rstrip('/')}/v1/audio/transcriptions"
    t0 = time.monotonic()
    _, _, raw = api_request(
        url,
        method="POST",
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": f"multipart/form-data; boundary={boundary}",
            "Accept": "application/json",
        },
        body=body,
        timeout=180,
    )
    elapsed = round(time.monotonic() - t0, 3)
    parsed = json.loads(raw.decode("utf-8"))
    return {"text": parsed.get("text", ""), "wall_clock_s": elapsed}


def normalize_for_wer(text: str) -> list[str]:
    cleaned = re.sub(r"\[[^\]]+\]", " ", text).lower()
    cleaned = re.sub(r"[^\w\s']", " ", cleaned, flags=re.UNICODE)
    return [w for w in cleaned.split() if w]


def compute_wer(reference: str, hypothesis: str) -> float:
    ref = normalize_for_wer(reference)
    hyp = normalize_for_wer(hypothesis)
    if not ref:
        return 0.0
    dp = list(range(len(hyp) + 1))
    for i, rw in enumerate(ref, start=1):
        prev = dp[0]
        dp[0] = i
        for j, hw in enumerate(hyp, start=1):
            cur = dp[j]
            cost = 0 if rw == hw else 1
            dp[j] = min(dp[j] + 1, dp[j - 1] + 1, prev + cost)
            prev = cur
    return round(100.0 * dp[-1] / len(ref), 2)


def percentile(values: list[float], p: float) -> float:
    if not values:
        return 0.0
    xs = sorted(values)
    k = (len(xs) - 1) * (p / 100.0)
    f = math.floor(k)
    c = math.ceil(k)
    if f == c:
        return round(xs[int(k)], 2)
    return round(xs[f] + (xs[c] - xs[f]) * (k - f), 2)


def append_run(record: dict[str, Any]) -> None:
    clean = {k: v for k, v in record.items() if k != "audio_bytes"}
    with RUNS_JSONL.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(clean, ensure_ascii=False) + "\n")


def rebuild_completion_csv_and_readme() -> None:
    if not RUNS_JSONL.exists():
        return
    rows = [json.loads(line) for line in RUNS_JSONL.read_text(encoding="utf-8").splitlines() if line.strip()]

    buckets: dict[str, list[dict[str, Any]]] = {}
    for r in rows:
        if r.get("mode") != "batch":
            continue
        chars = int(r.get("text_chars") or 0)
        if chars < 500:
            b = "<500 chars"
        elif chars < 2000:
            b = "500-1,999 chars"
        elif chars < 5000:
            b = "2,000-4,999 chars"
        else:
            b = "5,000-20,000 chars"
        buckets.setdefault(b, []).append(r)

    order = ["<500 chars", "500-1,999 chars", "2,000-4,999 chars", "5,000-20,000 chars"]
    summary_rows: list[list[Any]] = []
    for b in order:
        items = buckets.get(b, [])
        if not items:
            continue
        ok = [x for x in items if x.get("status") == "completed"]
        failed = len(items) - len(ok)
        times = [float(x["wall_clock_s"]) for x in ok]
        avg_chars = round(statistics.mean(int(x["text_chars"]) for x in ok)) if ok else 0
        last_utc = max((x.get("completed_at") or "" for x in items), default="")
        summary_rows.append(
            [
                b,
                len(ok),
                failed,
                avg_chars,
                percentile(times, 50),
                percentile(times, 90),
                percentile(times, 95),
                round(max(times), 2) if times else 0.0,
                last_utc,
            ]
        )

    with COMPLETION_CSV.open("w", encoding="utf-8", newline="") as fh:
        writer = csv.writer(fh)
        writer.writerow(
            [
                "size_bucket",
                "runs_completed",
                "runs_failed",
                "avg_chars",
                "p50_wall_clock_s",
                "p90_wall_clock_s",
                "p95_wall_clock_s",
                "max_wall_clock_s",
                "last_run_utc",
            ]
        )
        writer.writerows(summary_rows)

    # Refresh auto-generated table in README.md if markers exist.
    if README_MD.exists():
        content = README_MD.read_text(encoding="utf-8")
        start_tag = "<!-- BATCH_PROBE_START -->"
        end_tag = "<!-- BATCH_PROBE_END -->"
        if start_tag in content and end_tag in content:
            md_lines = [
                start_tag,
                "| Size Bucket | Runs | Failed | Avg Chars | p50 Wall-Clock | p95 Wall-Clock | Max | Last Run (UTC) |",
                "| --- | ---: | ---: | ---: | ---: | ---: | ---: | --- |",
            ]
            for r in summary_rows:
                last_short = str(r[8])[:19].replace("T", " ") + "Z" if r[8] else "—"
                md_lines.append(
                    f"| `{r[0]}` | {r[1]} | {r[2]} | {r[3]:,} | **{r[4]:.2f} s** | **{r[6]:.2f} s** | {r[7]:.2f} s | {last_short} |"
                )
            md_lines.append(end_tag)
            updated = re.sub(
                re.escape(start_tag) + r".*?" + re.escape(end_tag),
                "\n".join(md_lines),
                content,
                flags=re.DOTALL,
            )
            README_MD.write_text(updated, encoding="utf-8")


def run_parity_suite(base_url: str, api_key: str, save_audio_dir: Path | None) -> None:
    voices = fetch_public_voices(base_url, api_key)
    en_voice = pick_voice_for_language(voices, "English")
    if save_audio_dir:
        save_audio_dir.mkdir(parents=True, exist_ok=True)
        for old_mp3 in save_audio_dir.glob("*.mp3"):
            old_mp3.unlink()

    parity_results = []
    for item in PARITY_PROMPTS:
        voice = pick_voice_for_language(voices, item["language_label"])
        voice_id = voice["id"] if "id" in voice else voice["voice_id"]
        voice_name = voice.get("name", voice_id)
        print(f"[parity] {item['id']} ({item['language_label']}, {voice_name}, {len(item['text'])} chars)...", flush=True)

        fast = submit_tts_async(base_url, api_key, voice_id, item["text"], mode="fast", seed=item["seed"])
        batch = submit_tts_async(base_url, api_key, voice_id, item["text"], mode="batch", seed=item["seed"])
        append_run({**batch, "run_kind": "parity"})

        fast_stt = transcribe_stt(base_url, api_key, fast["audio_bytes"], item["language"], f"{item['id']}_fast.mp3")
        batch_stt = transcribe_stt(base_url, api_key, batch["audio_bytes"], item["language"], f"{item['id']}_batch.mp3")

        fast_wer = compute_wer(item["text"], fast_stt["text"])
        batch_wer = compute_wer(item["text"], batch_stt["text"])

        if save_audio_dir:
            (save_audio_dir / f"{item['id']}_fast.mp3").write_bytes(fast["audio_bytes"])
            (save_audio_dir / f"{item['id']}_batch.mp3").write_bytes(batch["audio_bytes"])

        parity_results.append(
            {
                "prompt_id": item["id"],
                "language": item["language"],
                "language_label": item["language_label"],
                "voice": {"id": voice_id, "name": voice_name},
                "seed": item["seed"],
                "text": item["text"],
                "text_chars": len(item["text"]),
                "fast": {
                    "generation_uuid": fast["generation_uuid"],
                    "wall_clock_s": fast["wall_clock_s"],
                    "queue_elapsed_ms": fast["queue_elapsed_ms"],
                    "inference_elapsed_ms": fast["inference_elapsed_ms"],
                    "audio_bytes": fast["audio_bytes_len"],
                    "duration_s": fast["duration_s"],
                    "sha256": fast["audio_sha256"],
                    "stt_transcript": fast_stt["text"],
                    "roundtrip_wer_pct": fast_wer,
                },
                "batch": {
                    "generation_uuid": batch["generation_uuid"],
                    "wall_clock_s": batch["wall_clock_s"],
                    "queue_elapsed_ms": batch["queue_elapsed_ms"],
                    "inference_elapsed_ms": batch["inference_elapsed_ms"],
                    "audio_bytes": batch["audio_bytes_len"],
                    "duration_s": batch["duration_s"],
                    "sha256": batch["audio_sha256"],
                    "stt_transcript": batch_stt["text"],
                    "roundtrip_wer_pct": batch_wer,
                },
                "byte_identical": fast["audio_sha256"] == batch["audio_sha256"],
                "duration_diff_s": (
                    round(abs(fast["duration_s"] - batch["duration_s"]), 3)
                    if (fast["duration_s"] is not None and batch["duration_s"] is not None)
                    else None
                ),
                "wer_diff_pct": round(abs(fast_wer - batch_wer), 2),
            }
        )
        print(
            f"  fast={fast['wall_clock_s']}s (dur={fast['duration_s']}s, WER {fast_wer}%) | "
            f"batch={batch['wall_clock_s']}s (dur={batch['duration_s']}s, WER {batch_wer}%) | "
            f"byte_identical={fast['audio_sha256'] == batch['audio_sha256']}",
            flush=True,
        )

    # Size ladder: 250 chars, 2,000 chars, 10,000 chars
    en_voice_id = en_voice["id"] if "id" in en_voice else en_voice["voice_id"]
    en_voice_name = en_voice.get("name", en_voice_id)
    ladder_results = []
    for target in (250, 2000, 10000):
        txt = make_text_of_length(target)
        print(f"[ladder] batch {len(txt)} chars ({en_voice_name})...", flush=True)
        res = submit_tts_async(base_url, api_key, en_voice_id, txt, mode="batch", seed=900000 + target)
        append_run({**res, "run_kind": "ladder"})
        ladder_results.append(
            {
                "generation_uuid": res["generation_uuid"],
                "text_chars": res["text_chars"],
                "wall_clock_s": res["wall_clock_s"],
                "queue_elapsed_ms": res["queue_elapsed_ms"],
                "inference_elapsed_ms": res["inference_elapsed_ms"],
                "audio_bytes": res["audio_bytes_len"],
                "duration_s": res["duration_s"],
                "status": res["status"],
                "cost_usd_at_0_60_per_m": round(res["character_cost"] * 0.60 / 1_000_000, 6),
            }
        )
        print(
            f"  done in {res['wall_clock_s']}s (inference={res['inference_elapsed_ms']}ms, "
            f"audio={res['duration_s']}s, bytes={res['audio_bytes_len']})",
            flush=True,
        )

    summary = {
        "generated_at_utc": dt.datetime.now(dt.timezone.utc).isoformat(),
        "api_base_url": base_url,
        "pricing_usd_per_1m_chars": {"batch": 0.60, "fast": 0.80},
        "parity_tests": parity_results,
        "size_ladder_batch_runs": ladder_results,
    }
    PARITY_JSON.write_text(json.dumps(summary, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    rebuild_completion_csv_and_readme()
    print(f"Wrote {PARITY_JSON} and {COMPLETION_CSV}", flush=True)


def run_probe(base_url: str, api_key: str) -> None:
    voices = fetch_public_voices(base_url, api_key)
    voice = pick_voice_for_language(voices, "English")
    voice_id = voice["id"] if "id" in voice else voice["voice_id"]
    for target in (250, 2000):
        txt = make_text_of_length(target)
        res = submit_tts_async(base_url, api_key, voice_id, txt, mode="batch")
        append_run({**res, "run_kind": "scheduled_probe"})
        print(
            f"[probe] {res['text_chars']} chars -> {res['status']} in {res['wall_clock_s']}s "
            f"(audio={res['duration_s']}s)",
            flush=True,
        )
    rebuild_completion_csv_and_readme()


def main() -> int:
    parser = argparse.ArgumentParser(description="Giggy Batch TTS quality parity & completion-time benchmark")
    parser.add_argument("--mode", choices=["parity", "probe"], default="parity")
    parser.add_argument("--base-url", default="https://api.giggy.ai")
    parser.add_argument("--save-audio-dir", default=None)
    args = parser.parse_args()

    api_key = os.environ.get("GIGGY_API_KEY", "").strip()
    if not api_key:
        print("Error: set GIGGY_API_KEY in environment.", file=sys.stderr)
        return 2

    if args.mode == "parity":
        save_dir = Path(args.save_audio_dir) if args.save_audio_dir else None
        run_parity_suite(args.base_url, api_key, save_dir)
    else:
        run_probe(args.base_url, api_key)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
