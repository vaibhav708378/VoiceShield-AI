# MongoDB collections

The backend uses the database selected by `DATABASE_NAME` and initializes the
collections and indexes below when the FastAPI application starts. MongoDB must
be reachable, and the configured database user must be allowed to create
collections and indexes.

| Collection | Contents | Indexes |
|---|---|---|
| `users` | Display name, normalized unique email, password hash, and account creation time. Passwords are never stored in plaintext. | Unique `email` |
| `analysis_history` | User-scoped analysis signals, risk summary, audio metadata, and consent timestamp. Inserted only when the user explicitly opts in. Raw audio and transcripts are not stored. | `{ user_id: 1, created_at: -1 }` |
| `security_alerts` | Reserved for user-scoped alert records. The current alerts endpoint derives alerts from opted-in analysis history instead. | `{ user_id: 1, created_at: -1 }` |
| `speaker_profiles` | User-scoped encrypted speaker embeddings and model metadata. | `{ user_id: 1, created_at: -1 }` |
| `realtime_tickets` | Short-lived, one-time WebSocket authentication tickets. Only the ticket hash is used as the document ID. | TTL index on `expires_at` |

All history, alert, and speaker-profile lookups are scoped by the authenticated
user ID. Deleting a user's analysis history does not affect another account.
MongoDB stores analysis summaries and encrypted speaker embeddings, never the
uploaded recording bytes.