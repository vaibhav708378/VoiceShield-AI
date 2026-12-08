# System architecture

VoiceShield AI is a local-development web application made up of a React/Vite
client, a FastAPI service, MongoDB, and separately loaded inference models.
The deployment files describe a local Docker Compose stack; they are not a
production security configuration.

```mermaid
flowchart LR
    Browser[React dashboard] -->|HTTPS REST| API[FastAPI]
    Browser <-->|WSS PCM stream| WS[WebSocket handler]
    API --> DB[(MongoDB)]
    WS --> DB
    API --> Deepfake[Wav2Vec2 classifier]
    API -. optional .-> ASR[Whisper ASR and phrase rules]
    API -. optional .-> Speaker[SpeechBrain speaker embeddings]
    API --> Risk[Explainable heuristic risk engine]
    WS --> Deepfake
```

## Audio upload request

1. The authenticated client uploads audio with explicit consent.
2. FastAPI checks consent, media type, and the configured byte limit.
3. SoundFile inspects duration before reading frames. Inputs are limited to
   0.25–60 seconds, 96 kHz, and two channels; stereo is downmixed and audio is
   resampled to 16 kHz.
4. The pretrained classifier returns raw `real`/`fake` scores. Low top-class
   scores are represented as `uncertain`; model load/inference errors do not
   become predictions.
5. If requested, the service invokes the speech-to-text pipeline and matches
   transcript text against listed English phrases. If a speaker profile is
   selected, its encrypted embedding is compared using cosine similarity.
6. The risk engine combines available signals. It reports `unknown` and
   `incomplete` until deepfake, speaker, and scam signals are all available.
   The output is heuristic decision support, not a probability.
7. Audio is not saved to MongoDB. History is separately opt-in and stores
   analysis summaries only; transcript text is removed before persistence.

FastAPI's multipart upload parser can spool larger uploads to temporary local
storage before route processing. The app does not intentionally retain these
files; deployments should use protected ephemeral temporary storage.

## Persistent collections

- `users`: normalized email, display name, Argon2 password hash, and creation
  time. The unique email index prevents duplicate accounts.
- `analysis_history`: user-scoped model/risk summary, audio metadata, and the
  consent timestamp. It contains no raw audio or transcript.
- `speaker_profiles`: user-scoped profile label, encrypted embedding,
  embedding model ID, creation time, and biometric-consent timestamp.
- `realtime_tickets`: SHA-256 ticket digest, user ID, and expiry. A TTL index
  cleans expired records; the handler also checks expiration and consumes a
  ticket once.

No transcript, uploaded recording, or WebSocket PCM window is persisted.
Deleting history or a voice profile removes only that user's matching
documents. Database backup, access, and retention are operator responsibilities.

## Real-time protocol

The REST API issues a random, 45-second, single-use ticket after authentication.
Only the ticket digest is stored. The client presents the ticket as the
second WebSocket subprotocol (after `voiceshield`) to avoid putting it in the
URL, then sends a JSON start control message containing explicit
consent, `pcm_s16le`, and a supported sample rate. Binary little-endian 16-bit
PCM is accumulated into three-second windows, analyzed, and discarded. A
finish message analyzes a sufficiently long final window and closes the
connection. Streams are limited to five minutes and binary chunks are capped.

This feature analyzes the browser microphone only. It does not access phone
audio, telephone calls, or mobile operating-system call interfaces.

## Failure semantics

- Invalid/malformed audio produces a client error (4xx).
- Deepfake model load/inference failure produces HTTP 503 or a WebSocket model
  error; it never becomes a fake/real fallback.
- Optional speaker/ASR failures are reported as unavailable. Required
  incomplete signals keep overall risk unknown.
- Database dependency failure is exposed by `/health` and relevant API
  responses; no success-shaped history/profile fallback is returned.

## Deployment configuration

Docker Compose reads the root `.env`; direct local backend execution reads
`backend/.env`. See each example file for supported settings. Secret values
must be supplied by the operator. The Fernet key is required to enroll speaker
profiles; losing or rotating it makes stored embeddings unreadable.

The application currently has no rate limiter, refresh-token/revocation
system, or production secrets-management integration. Use TLS, protect
MongoDB, configure a restrictive CORS allowlist, secure temporary storage, and
add operational controls before exposing it beyond localhost.