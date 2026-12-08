import { useEffect, useState } from "react";
import API from "../services/api";
import AudioMonitor from "./AudioMonitor";
import RealtimeMonitor from "./RealtimeMonitor";

function Dashboard({ onLogout }) {
  const [user, setUser] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    let active = true;
    API.get("/auth/me")
      .then((response) => {
        if (active) setUser(response.data);
      })
      .catch((error) => {
        if (!active) return;
        if (error.response?.status === 401) {
          onLogout();
          return;
        }
        setError("Could not load your account. Check that the backend is running.");
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, [onLogout]);

  if (loading) {
    return <main className="app-shell"><p>Loading account…</p></main>;
  }
  if (error) {
    return (
      <main className="app-shell">
        <p className="error-message" role="alert">{error}</p>
        <button className="secondary-button" onClick={onLogout}>Sign out</button>
      </main>
    );
  }

  return (
    <main className="app-shell">
      <header className="topbar">
        <div>
          <p className="eyebrow">VOICE SECURITY WORKSPACE</p>
          <h1>VoiceShield <span>AI</span></h1>
        </div>
        <div className="account-actions">
          <span className="muted">{user?.name}</span>
          <button className="secondary-button" onClick={onLogout}>Sign out</button>
        </div>
      </header>
      <section className="intro-panel">
        <div>
          <p className="eyebrow">ANALYSIS CONSOLE</p>
          <h2>Understand the signal. Keep the limits visible.</h2>
          <p className="muted">
            Model scores are decision support only; an incomplete analysis is
            shown as unknown, never as proof that a voice is safe.
          </p>
        </div>
        <div className="status-pill"><span /> Local analysis</div>
      </section>
      <AudioMonitor />
      <RealtimeMonitor />
      <footer className="site-footer">
        Signed in as {user?.email}. Recordings are not kept; history is opt-in.
      </footer>
    </main>
  );
}

export default Dashboard;