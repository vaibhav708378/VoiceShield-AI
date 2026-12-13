import { useEffect, useState } from "react";
import API from "../services/api";

function messageFromError(error) {
  const detail = error.response?.data?.detail;
  return Array.isArray(detail)
    ? detail.map((item) => item.msg).join(", ")
    : detail || "The request could not be completed.";
}

function SignalPanel({ title, signal }) {
  if (!signal) return null;
  const available = signal.status === "available";
  return (
    <article className="signal-card">
      <div className="signal-heading">
        <h4>{title}</h4>
        <span className={`tag ${available ? "tag-ready" : "tag-muted"}`}>
          {signal.status}
        </span>
      </div>
      {signal.label && (
        <p className="signal-label">
          {signal.label === "fake" ? "Synthetic indicators" : signal.label}
        </p>
      )}
      {signal.confidence !== undefined && (
        <p className="score-line">
          Top-class model score <strong>{(signal.confidence * 100).toFixed(1)}%</strong>
        </p>
      )}
      {signal.scores && (
        <div className="score-grid">
          {Object.entries(signal.scores).map(([label, value]) => (
            <div key={label}>
              <span>{label}</span>
              <strong>{(value * 100).toFixed(1)}%</strong>
            </div>
          ))}
        </div>
      )}
      {signal.cosine_similarity !== undefined && (
        <p className="score-line">
          Voice similarity <strong>{signal.cosine_similarity.toFixed(3)}</strong>
          {signal.threshold === null && " · match threshold not configured"}
        </p>
      )}
      {signal.indicator_score !== undefined && (
        <p className="score-line">
          Phrase-indicator score <strong>{signal.indicator_score}/100</strong>
          <span className="field-hint"> heuristic, not a probability</span>
        </p>
      )}
      {signal.indicators?.map((indicator) => (
        <p className="indicator" key={indicator.category}>
          <strong>{indicator.category.replaceAll("_", " ")}:</strong>{" "}
          {indicator.phrases.join(", ")}
        </p>
      ))}
      {signal.transcript && (
        <details>
          <summary>View temporary transcript</summary>
          <p className="transcript">{signal.transcript}</p>
        </details>
      )}
      {signal.explanation && <p className="muted small">{signal.explanation}</p>}
      {signal.limitations?.map((limitation) => (
        <p className="muted small" key={limitation}>{limitation}</p>
      ))}
    </article>
  );
}

function AudioMonitor() {
  const [file, setFile] = useState(null);
  const [consent, setConsent] = useState(false);
  const [saveHistory, setSaveHistory] = useState(false);
  const [includeScam, setIncludeScam] = useState(false);
  const [selectedProfile, setSelectedProfile] = useState("");
  const [busy, setBusy] = useState(false);
  const [result, setResult] = useState(null);
  const [error, setError] = useState("");
  const [history, setHistory] = useState([]);
  const [historyError, setHistoryError] = useState("");
  const [profiles, setProfiles] = useState([]);
  const [profileError, setProfileError] = useState("");
  const [profileFile, setProfileFile] = useState(null);
  const [profileName, setProfileName] = useState("My voice");
  const [speakerConsent, setSpeakerConsent] = useState(false);
  const [speakerBusy, setSpeakerBusy] = useState(false);

  const loadHistory = async () => {
    try {
      const response = await API.get("/api/analysis/history");
      setHistory(response.data);
      setHistoryError("");
    } catch (requestError) {
      setHistoryError(messageFromError(requestError));
    }
  };

  const loadProfiles = async () => {
    try {
      const response = await API.get("/api/speakers");
      setProfiles(response.data);
      setProfileError("");
    } catch (requestError) {
      setProfileError(messageFromError(requestError));
    }
  };

  useEffect(() => {
    let active = true;
    API.get("/api/analysis/history")
      .then((response) => {
        if (active) setHistory(response.data);
      })
      .catch((requestError) => {
        if (active) setHistoryError(messageFromError(requestError));
      });
    API.get("/api/speakers")
      .then((response) => {
        if (active) {
          setProfiles(response.data);
          setProfileError("");
        }
      })
      .catch((requestError) => {
        if (active) setProfileError(messageFromError(requestError));
      });
    return () => {
      active = false;
    };
  }, []);

  const analyze = async (event) => {
    event.preventDefault();
    if (!file || !consent) return;
    setBusy(true);
    setError("");
    setResult(null);

    const form = new FormData();
    form.append("audio", file);
    form.append("consent", "true");
    form.append("save_history", String(saveHistory));
    form.append("include_scam_analysis", String(includeScam));
    if (selectedProfile) form.append("speaker_profile_id", selectedProfile);

    try {
      const response = await API.post("/api/analyze", form);
      setResult(response.data);
      if (response.data.history_saved) loadHistory();
    } catch (requestError) {
      setError(messageFromError(requestError));
    } finally {
      setBusy(false);
    }
  };

  const enrollSpeaker = async (event) => {
    event.preventDefault();
    if (!profileFile || !speakerConsent) return;
    setSpeakerBusy(true);
    setError("");
    const form = new FormData();
    form.append("audio", profileFile);
    form.append("consent", "true");
    form.append("name", profileName);
    try {
      await API.post("/api/speakers/enroll", form);
      setProfileFile(null);
      setSpeakerConsent(false);
      await loadProfiles();
    } catch (requestError) {
      setError(messageFromError(requestError));
    } finally {
      setSpeakerBusy(false);
    }
  };

  const deleteHistory = async () => {
    if (!window.confirm("Delete all saved analysis summaries? Audio is not stored.")) {
      return;
    }
    try {
      await API.delete("/api/analysis/history");
      setHistory([]);
      setHistoryError("");
    } catch (requestError) {
      setHistoryError(messageFromError(requestError));
    }
  };

  const deleteProfile = async (profileId) => {
    if (!window.confirm("Delete this encrypted voice profile?")) return;
    try {
      await API.delete(`/api/speakers/${profileId}`);
      setProfiles((current) => current.filter((profile) => profile.id !== profileId));
      if (selectedProfile === profileId) setSelectedProfile("");
    } catch (requestError) {
      setError(messageFromError(requestError));
    }
  };

  return (
    <section className="workspace-grid">
      <div className="panel analysis-panel">
        <div className="panel-header">
          <div>
            <p className="eyebrow">01 / AUDIO CLASSIFICATION</p>
            <h2>Analyze a recording</h2>
          </div>
          <span className="tag tag-ready">WAV / MP3 / FLAC / M4A / OGG</span>
        </div>
        <form className="form-stack" onSubmit={analyze}>
          <label>
            Audio file
            <input
              type="file"
              accept="audio/*,.wav,.mp3,.flac,.m4a,.ogg"
              onChange={(event) => setFile(event.target.files?.[0] || null)}
              required
            />
          </label>
          <label className="check-row">
            <input
              type="checkbox"
              checked={consent}
              onChange={(event) => setConsent(event.target.checked)}
            />
            I have permission to analyze this recording and consent to processing.
          </label>
          <label className="check-row">
            <input
              type="checkbox"
              checked={saveHistory}
              onChange={(event) => setSaveHistory(event.target.checked)}
            />
            Save a summary to my account history (audio and transcript are not saved).
          </label>
          <label className="check-row">
            <input
              type="checkbox"
              checked={includeScam}
              onChange={(event) => setIncludeScam(event.target.checked)}
            />
            Transcribe for scam phrase indicators (optional; first run downloads an ASR model).
          </label>
          {profiles.length > 0 && (
            <label>
              Compare with an enrolled voice (optional)
              <select
                value={selectedProfile}
                onChange={(event) => setSelectedProfile(event.target.value)}
              >
                <option value="">Do not compare</option>
                {profiles.map((profile) => (
                  <option value={profile.id} key={profile.id}>{profile.name}</option>
                ))}
              </select>
            </label>
          )}
          <button className="primary-button" type="submit" disabled={busy || !consent || !file}>
            {busy ? "Analyzing on CPU…" : "Analyze audio"}
          </button>
        </form>
        <p className="fine-print">
          Audio is not saved to your account. Upload handling may use temporary
          local storage; results can be wrong.
        </p>
        {error && <p className="error-message" role="alert">{error}</p>}
        {result && (
          <section className="results">
            <div className="result-banner">
              <div>
                <p className="eyebrow">ANALYSIS RESULT</p>
                <h3>
                  Overall risk:{" "}
                  {result.risk.risk_level === "unknown"
                    ? "Unknown"
                    : result.risk.risk_level}
                </h3>
              </div>
              <span className={`tag ${result.risk.status === "complete" ? "tag-ready" : "tag-muted"}`}>
                {result.risk.status}
              </span>
            </div>
            {result.risk.partial_indicator_index !== null && (
              <p className="score-line">
                Partial indicator index{" "}
                <strong>{(result.risk.partial_indicator_index * 100).toFixed(1)}%</strong>
                {" "}· not a calibrated probability
              </p>
            )}
            <p className="muted small">{result.risk.explanation}</p>
            {result.risk.coverage?.missing_or_unavailable?.length > 0 && (
              <p className="muted small">
                Not included or unavailable:{" "}
                {result.risk.coverage.missing_or_unavailable.join(", ")}.
              </p>
            )}
            <div className="signal-grid">
              <SignalPanel title="Deepfake classifier" signal={result.signals.deepfake} />
              <SignalPanel title="Speaker comparison" signal={result.signals.speaker} />
              <SignalPanel title="Scam phrase analysis" signal={result.signals.scam} />
            </div>
            <p className="fine-print">
              {result.history_saved
                ? "A summary was saved to your history; the audio was not saved."
                : "This result was not saved to your account."}
            </p>
          </section>
        )}
      </div>

      <aside className="panel privacy-panel">
        <p className="eyebrow">02 / PRIVACY CONTROLS</p>
        <h2>Voice profiles</h2>
        <p className="muted">
          Enrollment stores an encrypted voice embedding only. Keep enrollment
          consent separate; delete profiles whenever you choose.
        </p>
        <form className="form-stack" onSubmit={enrollSpeaker}>
          <label>
            Profile name
            <input
              value={profileName}
              maxLength={100}
              onChange={(event) => setProfileName(event.target.value)}
              required
            />
          </label>
          <label>
            Enrollment recording
            <input
              type="file"
              accept="audio/*,.wav,.mp3,.flac,.m4a,.ogg"
              onChange={(event) => setProfileFile(event.target.files?.[0] || null)}
              required
            />
          </label>
          <label className="check-row">
            <input
              type="checkbox"
              checked={speakerConsent}
              onChange={(event) => setSpeakerConsent(event.target.checked)}
            />
            I explicitly consent to biometric voice-profile creation.
          </label>
          <button className="secondary-button" disabled={speakerBusy || !speakerConsent || !profileFile}>
            {speakerBusy ? "Creating encrypted profile…" : "Enroll my voice"}
          </button>
        </form>
        <p className="fine-print">
          Verification similarity needs a locally calibrated threshold before it can return a match.
        </p>
        <div className="profile-list">
          {profileError && <p className="error-message" role="alert">{profileError}</p>}
          {profiles.map((profile) => (
            <div className="profile-row" key={profile.id}>
              <span>{profile.name}</span>
              <button
                className="text-button"
                onClick={() => deleteProfile(profile.id)}
                aria-label={`Delete ${profile.name} profile`}
              >
                Delete
              </button>
            </div>
          ))}
          {!profiles.length && <p className="muted small">No enrolled voice profiles.</p>}
        </div>
      </aside>

      <section className="panel history-panel">
        <div className="panel-header">
          <div>
            <p className="eyebrow">03 / YOUR DATA</p>
            <h2>Analysis history</h2>
          </div>
          <button className="text-button danger-text" onClick={deleteHistory} disabled={!history.length}>
            Delete all
          </button>
        </div>
        <p className="muted small">
          Only summaries you opted to save appear here; original audio and scam transcripts are excluded.
        </p>
        {historyError && <p className="error-message" role="alert">{historyError}</p>}
        <div className="history-list">
          {history.some((item) => ["high", "medium"].includes(item.risk.risk_level)) && (
            <div className="alert-banner" role="status">
              <strong>Review saved risk alerts.</strong>
              <span>
                These are model/rule indicators, not verified fraud findings.
              </span>
            </div>
          )}
          {history.map((item) => (
            <article className="history-row" key={item.id}>
              <div>
                <strong>{item.signals.deepfake?.label || "Uncertain"}</strong>
                <span className="muted small">
                  {new Date(item.created_at).toLocaleString()}
                </span>
              </div>
              <span className={`tag ${item.risk.risk_level === "unknown" ? "tag-muted" : "tag-ready"}`}>
                {item.risk.risk_level}
              </span>
            </article>
          ))}
          {!history.length && !historyError && (
            <p className="muted small">No saved analyses yet.</p>
          )}
        </div>
      </section>
    </section>
  );
}

export default AudioMonitor;
