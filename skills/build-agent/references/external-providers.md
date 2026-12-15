# When Cere does not host the model

Checked 14 Dec 2026, from each vendor's public docs. Hosts and auth headers change rarely; model names, prices and
free tiers change often, so this page has none: read them from the vendor's docs (linked) when you build. These are
options, listed alphabetically within each capability, not endorsements.

## The rules

1. **Check the live catalogue first:** `GET https://inference-gateway.<domain>/api/v1/models`. Cere adds models;
   a gap you remember may be gone. Use a Cere model whenever one does the job.
2. **Say the gap once, before you build:** what Cere runs for this agent, what it does not, and what a Cere-only
   version would do (for example: text replies instead of speech, or a storyboard of frames checked by
   `qwen38_27b` instead of a video). Never mock or silently drop the missing part.
3. **Ask one question, not an interview:** offer two or three options from the tables below, "a provider you
   already have an account with", and the Cere-only version. Recommend one with a one-line reason tied to the
   request (latency for a voice agent, one account for several media types, quality). If the user names a vendor,
   use it. Don't pick silently. Write the plan with the recommended option filled in: the secret name, the command
   that stores it (next section) and the egress rule that names it for the API and media hosts, so the user sees the
   whole wiring before choosing; another choice changes only those lines.
4. **Say what it costs and where the data goes:** calls bill to the user's account with that vendor (link its pricing
   page; don't quote prices), and the user's text, audio or images go to that vendor. Get a go before the first
   expensive generation (video, long audio).
5. **The key never passes through the chat.** Give the user the vendor's docs link to create a key, and the exact
   command to store it from **their own terminal** (next section), with the secret name you will use. Then check it
   exists (`cere secret list`, names only) and go on. If a key is pasted into the chat: don't repeat it or use it,
   and tell the user to revoke it and create a new one.
6. **Wire it like any secret:** an egress rule for the vendor's host names the secret; the code sends a placeholder;
   extra non-secret headers (an API version) the code sends itself. Media the vendor returns as a URL on another host
   needs that host in the rules too.
7. **Prove it with the cheapest real call** through the egress proxy (a one-word speech, the smallest image): the
   egress log shows the vendor's host with the secret's credential added, and the output is real. Write the vendor,
   secret name, hosts and header into the project's README.

## Storing a vendor key

The user runs this in their own terminal (not in the agent's chat), with the key in the clipboard (`pbpaste` on
macOS; `xclip -o -selection clipboard` or `wl-paste` on Linux), so it lands in no file, argument or shell history.
In Claude Code they can also type it after `!`: the command holds no key, and it prints none:

```sh
pbpaste | cere secret set <name> --header Authorization --host <api host> --bearer-stdin      # Authorization: Bearer <key>
pbpaste | cere secret set <name> --header <header> --host <api host> --value-stdin             # <header>: <key>
{ printf 'Token '; pbpaste; } | cere secret set <name> --header Authorization --host <api host> --value-stdin   # Authorization: Token <key>
```

`--host` repeats for each host the key may go to (an exact name, or `*.example.com` for one more label). A sandbox
rule that names the secret for any other host is refused. The proxy sets the header on HTTPS requests and on
WebSocket upgrades (checked on devnet, 14 Dec 2026), so streaming APIs work with header auth. Use the vendor's header
form, not a key in the URL (`?key=`, `?api_key=`, `token=`): the proxy cannot add those. A vendor that signs each
request (AWS SigV4, a JWT made from a secret) does not work this way: pick another vendor or its plain-key API.

## Speech out (text to speech)

| Option | API host | Secret: header, value | Shape, and what to know | Docs |
|---|---|---|---|---|
| Cartesia | `api.cartesia.ai` | `X-API-Key: <key>` | HTTP bytes or SSE; WebSocket `wss://api.cartesia.ai/tts/websocket` for low latency. Code sends `Cartesia-Version` | https://docs.cartesia.ai |
| Deepgram (Aura) | `api.deepgram.com` | `Authorization: Token <key>` | HTTP `/v1/speak`; WebSocket `wss://api.deepgram.com/v1/speak`. Same key as Deepgram's streaming STT | https://developers.deepgram.com |
| ElevenLabs | `api.elevenlabs.io` | `xi-api-key: <key>` | HTTP (and HTTP streaming); WebSocket `/v1/text-to-speech/{voice}/stream-input`. Same key covers music, sound effects and STT | https://elevenlabs.io/docs |
| Google (Gemini TTS) | `generativelanguage.googleapis.com` | `x-goog-api-key: <key>` | Audio inline (base64), or streamed PCM. Same key as Gemini models | https://aistudio.google.com/docs |
| OpenRouter (one account, many models) | `openrouter.ai` | `Authorization: Bearer <key>` | OpenAI-style `/audio/speech` | https://openrouter.ai/docs |

OpenAI's `/v1/audio/speech` models shut down on 6 Jan 2027 (its deprecations page): don't start new work on them.

## Speech in, streaming (partial text while people talk)

Cere's speech-to-text answers per utterance; a live transcript is built from it (`../examples/live-transcribe/`).
For word-by-word partials or built-in end-of-turn detection:

| Option | WebSocket host | Secret: header, value | What to know | Docs |
|---|---|---|---|---|
| AssemblyAI | `streaming.assemblyai.com` (`streaming.eu.` for the EU) | `Authorization: <key>` (no prefix) | Turn messages with end-of-turn | https://www.assemblyai.com/docs |
| Deepgram | `api.deepgram.com` | `Authorization: Token <key>` | Interim results; a turn-aware model | https://developers.deepgram.com |
| ElevenLabs | `api.elevenlabs.io` | `xi-api-key: <key>` | Partial and committed transcripts | https://elevenlabs.io/docs |
| Speechmatics | `global.rt.speechmatics.com` (regional hosts too) | `Authorization: Bearer <key>` | Partials under a second, many languages | https://docs.speechmatics.com |

## Speech to speech (one model listens and answers)

| Option | Host | Secret: header, value | What to know | Docs |
|---|---|---|---|---|
| Google (Gemini Live) | `generativelanguage.googleapis.com` | `x-goog-api-key: <key>` | Use the SDK (`google-genai`) or set the header yourself: the raw WebSocket examples put the key in `?key=`, which the proxy cannot add | https://aistudio.google.com/docs |
| OpenAI (Realtime) | `api.openai.com` | `Authorization: Bearer <key>` | WebSocket `wss://api.openai.com/v1/realtime` | https://developers.openai.com/api/docs |

A managed voice-agent service (ElevenLabs, Deepgram) runs the whole loop at the vendor; then little runs on Cere.
Prefer Cere's speech-to-text and chat with a vendor's TTS when the user wants the agent on Cere.

## Images (generate and edit)

| Option | API host, and media host | Secret: header, value | Shape | Docs |
|---|---|---|---|---|
| Black Forest Labs (FLUX) | `api.bfl.ai`; results on `delivery.*.bfl.ai` (expire in 10 min) | `x-key: <key>` | Submit, poll the returned URL, download | https://docs.bfl.ai |
| fal (one account, many models) | `fal.run`, `queue.fal.run`; media on `fal.media`, `v3.fal.media` | `Authorization: Key <key>` | Sync, or queue and poll | https://fal.ai/docs |
| Google (Gemini image models) | `generativelanguage.googleapis.com` | `x-goog-api-key: <key>` | Image inline (base64); edits in the same call | https://aistudio.google.com/docs |
| OpenAI (image models) | `api.openai.com` | `Authorization: Bearer <key>` | `/v1/images/generations`, `/v1/images/edits`; base64 inline | https://developers.openai.com/api/docs |
| Replicate (one account, many models) | `api.replicate.com`; media on `replicate.delivery` (needs the key too; deleted after an hour) | `Authorization: Bearer <key>`, for both hosts | Create a prediction, poll | https://replicate.com/docs |

## Video

| Option | API host, and media host | Secret: header, value | Shape | Docs |
|---|---|---|---|---|
| fal (one account, many video models) | `queue.fal.run`; media on `fal.media`, `v3.fal.media` | `Authorization: Key <key>` | Queue and poll | https://fal.ai/docs |
| Google (Gemini video model) | `generativelanguage.googleapis.com` (the file downloads from the same host, with the key) | `x-goog-api-key: <key>` | Long-running; poll | https://aistudio.google.com/docs |
| Luma | `agents.lumalabs.ai` (media host not documented: read the egress log's refusal and add it) | `Authorization: Bearer <key>` | Submit, poll, presigned URL for an hour | https://docs.agents.lumalabs.ai |
| OpenRouter (one account) | `openrouter.ai` (download from the same host with the key) | `Authorization: Bearer <key>` | Submit, poll | https://openrouter.ai/docs |
| Runway | `api.dev.runwayml.com`; media on a CloudFront host (read it from the egress log) | `Authorization: Bearer <key>` | Task, poll. Code sends `X-Runway-Version` | https://docs.dev.runwayml.com |

OpenAI's Videos API shut down on 24 Sep 2026: don't offer it. Video takes minutes: a job that submits, polls with
backoff and downloads (`shapes.md`, "Generate media"), with a sandbox timeout that covers it.

## Music and sound effects

| Option | Host | Secret: header, value | Shape | Docs |
|---|---|---|---|---|
| ElevenLabs | `api.elevenlabs.io` | `xi-api-key: <key>` | Sync: music and sound effects (paid plans) | https://elevenlabs.io/docs |
| Google (Lyria) | `generativelanguage.googleapis.com` | `x-goog-api-key: <key>` | Sync, audio inline | https://aistudio.google.com/docs |
| Stability (Stable Audio) | `api.stability.ai` | `Authorization: Bearer <key>` | Sync, audio bytes | https://docs.stability.ai |

## A frontier model (when Cere's chat models are not enough)

| Option | Host | Secret: header, value | What to know | Docs |
|---|---|---|---|---|
| Anthropic | `api.anthropic.com` | `Authorization: Bearer <key>` | Code sends `anthropic-version` | https://platform.claude.com/docs |
| Google (Gemini) | `generativelanguage.googleapis.com` | `x-goog-api-key: <key>` | OpenAI-compatible base `/v1beta/openai/` takes Bearer instead | https://aistudio.google.com/docs |
| Hugging Face Inference Providers | `router.huggingface.co` | `Authorization: Bearer <key>` | Open-weight models from several providers | https://huggingface.co/docs/inference-providers |
| OpenAI | `api.openai.com` | `Authorization: Bearer <key>` | | https://developers.openai.com/api/docs |
| OpenRouter (one key, many vendors) | `openrouter.ai` | `Authorization: Bearer <key>` | OpenAI-compatible (base URL `openrouter.ai/api/v1` over HTTPS): code that reads `OPENAI_BASE_URL` works unchanged | https://openrouter.ai/docs |
| Together AI | `api.together.ai` | `Authorization: Bearer <key>` | OpenAI-compatible; also TTS and images | https://docs.together.ai/docs/introduction |
