# VoiceShield AI

VoiceShield AI is an experimental web application for consent-based audio
analysis. It combines a pretrained deepfake audio classifier with optional
speaker comparison, speech-to-text phrase indicators, explainable risk
coverage, account history, and short-window microphone streaming.

**It is not a phone-call monitor, a fraud detector, or proof that a voice is
genuine or synthetic.** Model scores are not calibrated probabilities. Do not
use results as the sole basis for financial, legal, employment, or other
high-impact decisions.

## What is implemented

- FastAPI REST API with registration, login, and authenticated analysis.
- Deepfake classification using `Vansh180/deepfake-audio-wav2vec2`.
- Optional SpeechBrain speaker embeddings; encrypted at rest using Fernet.
- Optional Whisper tiny.en transcription and transparent English phrase indicators.
- Risk output that stays `unknown`/`incomplete` when any required signal is
  missing. Its index is heuristic, not a probability.
- Opt-in history containing analysis summaries only; uploaded audio and
  transcripts are not saved.
- Account-scoped history/profile deletion and a saved-alerts API.
- Authenticated WebSocket microphone streaming with single-use tickets,
  three-second windows, and no audio persistence.
- React/Vite dashboard, local Docker Compose stack, focused tests, and an
  evaluation script for user-supplied labeled data.

Optional speaker and transcription features require their model dependencies
and first-run downloads. If a model cannot load or inference fails, the API
returns an explicit error or an unavailable signal; it does not invent a
prediction.

## Architecture

```text
React/Vite ── REST + WebSocket ── FastAPI ── MongoDB
                                     │
                                     ├── deepfake classifier (Transformers/PyTorch)
                                     ├── optional ASR (Whisper)
                                     ├── optional speaker embeddings (SpeechBrain)
                                     └── heuristic risk engine
```

All uploaded audio is limited to 10 MiB by default and must be 0.25–60 seconds
long, at no more than 96 kHz and two channels. Audio is decoded with SoundFile,
downmixed, resampled to 16 kHz, and
processed by the application without being saved to the database. Multipart
handling may use temporary local storage for larger files; use a secured,
ephemeral temp directory in deployments. The live microphone workflow only
analyzes audio and doesn't monitor telephone calls.

## Run with Docker Compose

Prerequisites: Docker with Compose support and internet access for initial
model downloads.

From the repository root, copy `.env.example` to `.env`. Set unique values for
`MONGO_ROOT_PASSWORD` and `SECRET_KEY` (at least 32 characters). To generate
values in PowerShell:

```powershell
Copy-Item .env.example .env
python -c "import secrets; print(secrets.token_urlsafe(48))"
python -c "import base64,secrets; print(base64.urlsafe_b64encode(secrets.token_bytes(32)).decode())"
```

Copy the second value into `VOICE_EMBEDDING_KEY` only if you intend to enroll
speaker profiles. Keep `.env` private; changing this key makes existing
encrypted profiles unreadable. Do not configure `SPEAKER_MATCH_THRESHOLD`
until you have calibrated and validated it on consented, representative data.

Start the services:

```powershell
docker compose up --build
```

Open `http://localhost:5173`. The API is at `http://localhost:8000`; Swagger
documentation is at `/docs` and health is at `/health`. Stop with
`Ctrl+C`, or run `docker compose down` from another terminal. MongoDB data is
kept in the named `mongodb_data` volume; deleting that volume deletes stored
accounts and summaries. Downloaded model files are kept in the
`huggingface_cache` volume.

## Run locally

Prerequisites: Python 3.13 or later, Node.js/npm, and MongoDB. Configure
`backend/.env` using `backend/.env.example`; provide a strong `SECRET_KEY`.
For speaker enrollment also set a generated Fernet `VOICE_EMBEDDING_KEY`.

```powershell
Copy-Item .\backend\.env.example .\backend\.env
python -c "import secrets; print(secrets.token_urlsafe(48))"
python -c "import base64,secrets; print(base64.urlsafe_b64encode(secrets.token_bytes(32)).decode())"
```

Set the first generated value as `SECRET_KEY` in `backend/.env`. Set the second
as `VOICE_EMBEDDING_KEY` if you intend to enroll speaker profiles. Keep the
local `.env` file and both values private; keep the voice key stable because
changing it makes existing encrypted profiles unreadable.

In PowerShell, from the repository root:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r .\ai-engine\requirements.txt
python -m pip install -r .\backend\requirements.txt
```

In VS Code, select `.venv` as the Python interpreter if it is not selected
automatically.

Start the backend in one terminal:

```powershell
Set-Location backend
python -m uvicorn app.main:app --reload
```

Start the frontend in another:

```powershell
Set-Location frontend
npm install
npm run dev
```

The local Vite app is usually `http://localhost:5173`. The backend expects
MongoDB at the URL configured in `backend/.env`. The first inference request
downloads model files; allow sufficient disk space and time.

## Check model setup

With the project virtual environment active, verify the pretrained classifier
loads and run a prediction on an audio file you are authorized to analyze:

```powershell
python .\ai-engine\inference\test_deepfake_model.py
python .\ai-engine\inference\predict.py "D:\path\to\recording.wav"
```

The test command checks model loading; it does not measure accuracy. A
prediction is also not a performance benchmark.

## API overview

All `/api` endpoints require a bearer token except registration/login.

| Method | Path | Purpose |
| --- | --- | --- |
| `POST` | `/auth/register` | Create an account |
| `POST` | `/auth/login` | Obtain a 24-hour bearer token |
| `GET` | `/auth/me` | Read the authenticated account |
| `POST` | `/api/analyze` | Consent-gated audio analysis; opt into history/ASR |
| `GET` | `/api/analysis/history` | Read up to 100 saved summaries |
| `DELETE` | `/api/analysis/history` | Delete the account's saved summaries |
| `GET` | `/api/alerts` | Read up to 50 saved medium/high heuristic alerts |
| `GET` | `/api/speakers` | List the account's speaker profiles |
| `POST` | `/api/speakers/enroll` | Consent-gated encrypted speaker enrollment |
| `POST` | `/api/speakers/{id}/verify` | Compare consented audio to a profile |
| `DELETE` | `/api/speakers/{id}` | Delete a speaker profile |
| `POST` | `/api/realtime/ticket` | Issue a 45-second, single-use stream ticket |
| WebSocket | `/ws/audio` | Stream consented PCM audio with a ticket subprotocol |

Analysis uses `multipart/form-data`: `audio` (file), `consent=true`, and
optional `save_history`, `include_scam_analysis`, and `speaker_profile_id`.
The ASR transcript is returned only in the live response and is removed from
saved history. If a requested profile or optional model cannot be used, the
corresponding signal is unavailable; an incomplete signal set yields an
unknown overall risk level.

The client offers the `voiceshield` and short-lived ticket values as WebSocket
subprotocols (not URL query parameters, to avoid routine URL logging). The
WebSocket accepts a JSON `start` message with `consent: true`,
`format: "pcm_s16le"`, and a supported `sample_rate`, then little-endian PCM
16-bit binary chunks. Send `{"type":"finish"}` to stop. It processes
three-second windows, limits streams to five minutes, and doesn't persist
audio. Speaker and scam signals are not run in stream mode.

## Model evaluation

No labeled benchmark dataset or validated accuracy results are included. Do
not infer model quality from a successful model load or a smoke test. Prepare
a private CSV with columns `audio_path,label`, where each label is `real` or
`fake`; audio paths are relative to the CSV. Then run:

```powershell
python .\ai-engine\training\evaluate_model.py D:\private-data\evaluation.csv
```

The evaluator reports accuracy, precision, recall, F1, a confusion matrix,
false-positive/negative rates, and inference latency. Keep private recordings
and their labels out of the repository. Results only describe the supplied
dataset and require a representative, consented evaluation set.

## Tests and checks

From the repository root:

```powershell
python -m unittest discover -s tests -v
```

In `frontend/`:

```powershell
npm run lint
npm run build
```

## Privacy, security, and limitations

- Consent is required before upload analysis and before speaker enrollment.
- Raw recordings aren't written to the database. Multipart request handling
  can spool temporary files locally; secure and clear temporary storage.
- History is off by default. Saved summaries omit transcripts and can be
  deleted from the dashboard or API.
- Speaker embeddings are biometric data. They are encrypted with the
  configured Fernet key; secure and back up that key appropriately.
- Authentication uses a server secret and MongoDB. Use HTTPS and secure
  operational controls before exposing this development stack to a network.
- The deepfake model's raw class score isn't calibrated. A model can be wrong
  or behave differently across languages, speakers, codecs, and devices.
- Scam indicators are English phrase heuristics, not scam-intent probabilities.
- Speaker matching requires local threshold calibration; without a threshold,
  the result is uncertain and no match is declared.
- The weighted risk index is a heuristic and requires all three signals to
  emit a level. Missing/unavailable evidence results in `unknown`.
- Android support and telephony/call monitoring are not implemented.

See [API documentation](docs/api-documentation.md),
[system architecture](docs/system-architecture.md), and
[privacy policy](docs/privacy-policy.md) for additional detail.
