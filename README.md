---
license: cc-by-4.0
task_categories:
  - text-to-speech
  - automatic-speech-recognition
tags:
  - voice-ai
  - tts
  - stt
  - pricing
  - benchmark
  - wer
  - cer
pretty_name: Voice AI Pricing & Intelligibility Benchmarks (TTS & STT)
---

# Voice AI Pricing & Intelligibility Benchmarks (TTS & STT)

Machine-readable pricing and intelligibility (WER/CER) tables comparing Text-to-Speech (TTS) and Speech-to-Text (STT) API providers, maintained by [Giggy AI](https://giggy.ai).

- **Full live tracker & methodology:** [Weekly TTS & STT Price vs. Latency Benchmark Tracker](https://giggy.ai/docs/guides/tts-stt-price-latency-benchmark)
- **TTS API price comparison:** [Cheapest Text-to-Speech API](https://giggy.ai/compare/cheapest-text-to-speech-api)
- **STT API price comparison:** [Cheapest Speech-to-Text API](https://giggy.ai/compare/cheapest-speech-to-text-api)
- **Interactive calculators:** [TTS Cost Calculator](https://giggy.ai/tools/text-to-speech-cost-calculator) · [Transcription Cost Calculator](https://giggy.ai/tools/transcription-cost-calculator)
- **OpenAI TTS migration (Jan 6, 2027 shutdown):** [OpenAI TTS Alternative](https://giggy.ai/compare/openai-tts-alternative)

## Files

| File | Description | Rows |
| --- | --- | ---: |
| `tts_pricing.csv` | Published TTS API rates (USD per 1M characters) with source URLs | 25 |
| `stt_pricing.csv` | Published recorded & streaming STT API rates (USD per audio hour) with source URLs | 29 |
| `tts_intelligibility_wer_cer.csv` | Multilingual WER/CER intelligibility results across 24 languages | 24 |
| `batch_quality_parity.json` | Live Batch vs. Fast SHA-256 parity, exact MP3 durations & round-trip WER | 4 prompts + 3 ladder runs |
| `batch_completion_times.csv` | Aggregated wall-clock turnaround from live reproducible `benchmark_batch.py` runs | updated by CI |
| `batch_production_24h_snapshot.csv` | Trailing 24h production Batch TTS (18,194 jobs) & Batch STT (108 jobs) percentiles | 6 buckets |
| `batch_tts_runs.jsonl` | Raw append-only JSONL log of every reproducible live Batch TTS run | append-only |
| `samples/batch_parity/` | Side-by-side MP3 pairs (`*_fast.mp3` vs `*_batch.mp3`) for direct listening | 8 MP3s |
| `benchmarks.json` | Combined structured JSON of all tables and verification dates | — |

## Batch TTS Quality Parity & Completion Times

Two common questions about Batch TTS ($0.60 / 1M characters vs. Fast $0.80 / 1M) are whether audio quality is degraded and whether jobs sit in a 24-hour queue. Both are directly testable with [`scripts/benchmark_batch.py`](scripts/benchmark_batch.py).

### 1. Quality parity: Batch vs. Fast (deterministic seed test)

Running `POST https://api.giggy.ai/v1/text-to-speech` (`Prefer: respond-async`, voice `Abigail Richardson`, `0004a630-3bbc-51aa-9820-f2ced00ba1ad`, `mp3_24000_160`) with identical neutral prompts and `seed` across `mode: "fast"` ($0.80/M) and `mode: "batch"` ($0.60/M) produces **byte-for-byte identical MP3 files** (matching SHA-256 hashes, durations, and round-trip transcripts) across English and Spanish:

| Prompt | Lang | Chars | Audio | Fast / Batch (s) | Round-Trip WER | Byte-Identical (SHA-256) | Audio Samples |
| --- | :---: | ---: | ---: | ---: | ---: | :---: | --- |
| `en_literary_narration` | en | 150 | 9.46 s | 29.03 / 4.03 | 8.33% / 8.33% | **Yes** (`ed8362e0…`) | [fast](samples/batch_parity/en_literary_narration_fast.mp3) · [batch](samples/batch_parity/en_literary_narration_batch.mp3) |
| `en_technical_docs` | en | 164 | 12.07 s | 3.89 / 4.81 | **0.0%** / **0.0%** | **Yes** (`db6e8a63…`) | [fast](samples/batch_parity/en_technical_docs_fast.mp3) · [batch](samples/batch_parity/en_technical_docs_batch.mp3) |
| `en_expressive_tags` | en | 126 | 6.82 s | 9.42 / 9.69 | **0.0%** / **0.0%** | **Yes** (`9aede903…`) | [fast](samples/batch_parity/en_expressive_tags_fast.mp3) · [batch](samples/batch_parity/en_expressive_tags_batch.mp3) |
| `es_narration` | es | 147 | 10.51 s | 5.36 / 4.03 | **0.0%** / **0.0%** | **Yes** (`47d06961…`) | [fast](samples/batch_parity/es_narration_fast.mp3) · [batch](samples/batch_parity/es_narration_batch.mp3) |

Batch does not use a smaller or quantized model—it runs the exact same `giggyspeech` weights at lower queue priority (`p5`).

### 2. Reproducible live completion times by payload size

Measured end-to-end (`POST /v1/text-to-speech` with `Prefer: respond-async` → poll `GET /v1/generations/{uuid}` → download signed MP3) on December 28, 2026:

| Payload Size | Wall-Clock Time | Server Inference | Queue Wait | Output Audio (MP3) | Cost at $0.60/M |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 248 chars | **6.17 s** | 2.59 s | 0 ms | 16.27 s (325 KB) | $0.00015 |
| 1,998 chars | **13.80 s** | 8.45 s | 0 ms | 128.09 s / 2m 08s (2.56 MB) | $0.00120 |
| 9,997 chars | **109.16 s** | 57.15 s | 0 ms | 645.70 s / 10m 46s (12.91 MB) | $0.00600 |

#### Continuous live probe summary (auto-updated from `batch_tts_runs.jsonl`)

<!-- BATCH_PROBE_START -->
| Size Bucket | Runs | Failed | Avg Chars | p50 Wall-Clock | p95 Wall-Clock | Max | Last Run (UTC) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| `<500 chars` | 14 | 0 | 219 | **4.29 s** | **8.10 s** | 9.69 s | 2027-01-02 06:28:23Z |
| `500-1,999 chars` | 10 | 0 | 1,998 | **8.90 s** | **16.13 s** | 18.04 s | 2027-01-02 06:28:42Z |
| `5,000-20,000 chars` | 1 | 0 | 9,997 | **109.16 s** | **109.16 s** | 109.16 s | 2026-12-28 07:51:33Z |
<!-- BATCH_PROBE_END -->

### 3. Production 24-hour aggregate (non-preview traffic)

Trailing 24-hour snapshot from Giggy production (`2026-12-27 07:39 UTC` – `2026-12-28 07:26 UTC`, excluding homepage/playground previews; see [`batch_production_24h_snapshot.csv`](batch_production_24h_snapshot.csv)):

| Service (Batch) | Size / Duration Bucket | Completed | Failed | p50 | p90 | p95 | p99 |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Batch TTS ($0.60/M) | `<500 chars` | 18,121 | 0 | **2.16 s** | 4.77 s | **7.49 s** | 17.51 s |
| Batch TTS ($0.60/M) | `500–1,999 chars` | 57 | 0 | **10.58 s** | 20.23 s | **23.45 s** | 197.06 s |
| Batch TTS ($0.60/M) | `2,000–4,999 chars` | 10 | 0 | **14.72 s** | 19.65 s | **21.01 s** | 22.10 s |
| Batch TTS ($0.60/M) | `5,000–20,000 chars` *(n=6)* | 6 | 0 | **49.28 s** | 120.99 s | **148.49 s** | 170.49 s |
| Batch STT (2,000 cr/hr)* | `<1 min` | 77 | 0 | **4.87 s** | 7.41 s | **8.90 s** | 11.24 s |
| Batch STT (2,000 cr/hr)* | `1–10 min` | 31 | 0 | **4.55 s** | 5.14 s | **6.11 s** | 7.15 s |

*\*Note: The 108 Batch STT jobs above occurred during a 24-minute production burst (`07:39–08:03 UTC`). Batch runs at the lowest queue priority (`p5`) with a 24-hour SLA; under heavy real-time Streaming/Fast bursts, queue times can rise. Callers needing guaranteed priority can use `mode: "fast"` ($0.80/M) or upgrade a queued Batch job atomically via `POST /v1/generations/:uuid/upgrade`.*

### Reproduce it yourself (zero dependencies)

```bash
GIGGY_API_KEY=giggy_sk_... python scripts/benchmark_batch.py --mode parity --save-audio-dir samples/batch_parity
```

A scheduled GitHub Action ([`.github/workflows/batch-timing-probe.yml`](.github/workflows/batch-timing-probe.yml)) runs `--mode probe` every 6 hours to append continuous public timing logs to `batch_tts_runs.jsonl` and refresh the table above.

## Text-to-Speech API Pricing Snapshot

*ElevenLabs, OpenAI, Deepgram, Google, Amazon and Azure checked November 11, 2026; DeepInfra and deAPI December 2; Fish October 20; Inworld December 16; Cartesia and MiniMax October 13. Speechify, Rime (estimated from per-minute rates), IBM and DeepInfra Chatterbox checked December 5, 2026.*

| Provider | Model | USD / 1M chars | Source |
| --- | --- | ---: | --- |
| Giggy AI | GiggySpeech · Batch (`mode=batch`) | $0.60 | [pricing](https://giggy.ai/pricing) |
| Giggy AI | GiggySpeech · Fast (`mode=fast`) | $0.80 | [pricing](https://giggy.ai/pricing) |
| Giggy AI | GiggySpeech · Streaming (Latin REST / base) | $5 / $10 | [pricing](https://giggy.ai/pricing) |
| Fish Audio | S2.1 Pro | $15 | [pricing](https://docs.fish.audio/developer-guide/models-pricing/pricing-and-rate-limits) |
| Inworld | Realtime TTS-2 | $20 | [pricing](https://inworld.ai/pricing) |
| Inworld | Realtime TTS-2 Flash | $15 | [pricing](https://inworld.ai/pricing) |
| Cartesia | Sonic-3.6 · Scale overage | $38 | [pricing](https://www.cartesia.ai/pricing) |
| ElevenLabs | Flash v2.5 | $40 | [pricing](https://elevenlabs.io/pricing/api) |
| ElevenLabs | Multilingual v2 / v3 / v4 | $80 | [pricing](https://elevenlabs.io/pricing/api) |
| Amazon | Polly Generative | $30 | [pricing](https://aws.amazon.com/polly/pricing/) |
| Deepgram | Aura-2 | $30 | [pricing](https://deepgram.com/pricing) |
| Google | Chirp 3: HD | $30 | [pricing](https://cloud.google.com/text-to-speech/pricing) |
| MiniMax | Speech 2.8 HD | $100 | [pricing](https://platform.minimax.io/docs/guides/pricing-paygo) |
| OpenAI | tts-1 | $15 | [pricing](https://developers.openai.com/api/docs/pricing) |
| OpenAI | tts-1-hd | $30 | [pricing](https://developers.openai.com/api/docs/pricing) |
| Azure | Neural TTS | $15 | [pricing](https://azure.microsoft.com/en-us/pricing/details/speech/) |
| DeepInfra | Kokoro-82M | $0.99 | [pricing](https://deepinfra.com/hexgrad/Kokoro-82M) |
| deAPI | Kokoro | $0.77 | [pricing](https://deapi.ai/compare/text-to-speech-api-pricing) |
| Speechify | Simba 3.0 / 3.2 · Scale plan | $6 | [pricing](https://speechify.ai/) |
| Speechify | Simba 3.5 · Scale plan | $10 | [pricing](https://speechify.ai/) |
| Rime | Mist v3 · Flex (est. from $0.030/min at ~1K chars/min) | $30 | [pricing](https://rime.ai/pricing) |
| Rime | Coda v2 · Flex (est. from $0.050/min at ~1K chars/min) | $50 | [pricing](https://rime.ai/pricing) |
| IBM | Watson TTS Standard · from | $20 | [pricing](https://www.ibm.com/products/text-to-speech/pricing) |
| DeepInfra | Chatterbox Multilingual | $1 | [pricing](https://deepinfra.com/models/text-to-speech) |

## Citation & License

Released under **CC-BY-4.0**. If you cite or reuse these tables in articles, benchmarks, or apps, please link to [https://giggy.ai/docs/guides/tts-stt-price-latency-benchmark](https://giggy.ai/docs/guides/tts-stt-price-latency-benchmark).
