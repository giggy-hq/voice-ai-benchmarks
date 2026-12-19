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
| `tts_pricing.csv` | Published TTS API rates (USD per 1M characters) with source URLs | 21 |
| `stt_pricing.csv` | Published recorded & streaming STT API rates (USD per audio hour) with source URLs | 29 |
| `tts_intelligibility_wer_cer.csv` | Multilingual WER/CER intelligibility results across 24 languages | 24 |
| `benchmarks.json` | Combined structured JSON of all tables and verification dates | — |

## Text-to-Speech API Pricing Snapshot

*ElevenLabs, OpenAI, Deepgram, Google, Amazon and Azure checked November 11, 2026; DeepInfra and deAPI December 2; Fish October 20; Inworld December 16; Cartesia and MiniMax October 13. Speechify, Rime (estimated from per-minute rates), IBM and DeepInfra Chatterbox checked December 5, 2026.*

| Provider | Model | USD / 1M chars | Source |
| --- | --- | ---: | --- |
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
