# Privacy and data handling

This document describes the current development implementation; it is not a
legal privacy notice and does not replace a deployment-specific review.

## Consent and audio processing

The upload-analysis endpoint requires an explicit consent field. Speaker
enrollment and direct speaker verification also require consent. The
application is intended for recordings that the user is authorized to submit.
The real-time feature requires a separate affirmative consent action before
microphone capture.

The application does not intentionally save source audio to MongoDB. FastAPI's
multipart parser may spool larger request bodies to temporary local storage
before endpoint processing; deployments must protect and clean temporary
storage. Audio in the real-time protocol is held in short-lived connection
buffers and is not persisted. No phone-call audio is accessed.

## Stored data

- Account: display name, normalized email, Argon2 password hash, creation time.
- Optional analysis history: model signal summaries, risk result, audio
  duration/sample-rate metadata, and consent timestamp. History is off by
  default. Transcripts are excluded.
- Optional speaker profile: user-selected name, Fernet-encrypted speaker
  embedding, embedding model ID, creation time, and consent timestamp. The
  source enrollment recording is not stored.
- Temporary real-time ticket: SHA-256 digest, account ID, and expiry. The
  plaintext ticket is returned once and should not be logged.

The client stores the bearer token in browser `sessionStorage` until logout
or the browser session ends. The server does not store access tokens for
revocation.

## Optional transcription

When enabled for an upload, the configured Whisper model transcribes audio and
English phrase rules inspect the text. The transcript is included in the live
analysis response only, not saved in history. Transcription and phrase
indicators can be inaccurate and are not a fraud probability.

## Deletion and retention

Users can delete their saved analysis history and individual speaker profiles
from the dashboard or authenticated API. These operations remove the matching
MongoDB documents. There is no self-service account deletion endpoint in this
version. Account removal and database backups remain administrator-managed.
MongoDB TTL cleanup is used for expired real-time tickets; the WebSocket
handler checks expiry itself rather than relying on TTL timing.

Deleting or rotating `VOICE_EMBEDDING_KEY` makes existing encrypted
embeddings unreadable. Back up the key securely if profiles must remain
usable; do not put it in source control.

## Security boundaries and limitations

Authentication uses a 24-hour bearer token and Argon2 password hashing.
Tokens are stored in `sessionStorage`, which remains exposed to scripts
running in the same origin. The local Compose configuration binds services to
localhost, but it does not provide production TLS, rate limiting, token
revocation, or managed secrets. Production operators must secure transport,
MongoDB, backups, logs, temporary files, access controls, and key management.

Audio and model results can be wrong. Deepfake scores are uncalibrated, scam
rules are simple English phrase matches, and speaker similarity thresholds
require local validation. The overall risk index is a heuristic. Do not use
the system to make high-impact decisions or as proof of fraud or identity.