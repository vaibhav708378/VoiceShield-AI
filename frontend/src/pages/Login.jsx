import { useState } from "react";
import API from "../services/api";

function Login({ onAuthenticated }) {
  const [mode, setMode] = useState("login");
  const [name, setName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [message, setMessage] = useState("");
  const [busy, setBusy] = useState(false);

  const handleLogin = async (e) => {
    e.preventDefault();
    setBusy(true);
    setMessage("");

    try {
      if (mode === "register") {
        await API.post("/auth/register", { name, email, password });
      }
      const response = await API.post("/auth/login", { email, password });
      onAuthenticated(response.data.access_token);
    } catch (error) {
      const detail = error.response?.data?.detail;
      setMessage(
        Array.isArray(detail)
          ? detail.map((item) => item.msg).join(", ")
          : detail || "Unable to sign in. Check the API connection and your details.",
      );
    } finally {
      setBusy(false);
    }
  };

  return (
    <main className="auth-page">
      <section className="auth-card">
        <p className="eyebrow">VOICE SECURITY WORKSPACE</p>
        <h1>VoiceShield AI</h1>
        <p className="muted">
          Analyze recordings with clear model limits and privacy controls.
        </p>
        <div className="auth-tabs" role="tablist" aria-label="Account action">
          <button
            type="button"
            className={mode === "login" ? "tab active" : "tab"}
            onClick={() => {
              setMode("login");
              setMessage("");
            }}
          >
            Sign in
          </button>
          <button
            type="button"
            className={mode === "register" ? "tab active" : "tab"}
            onClick={() => {
              setMode("register");
              setMessage("");
            }}
          >
            Create account
          </button>
        </div>
        <form className="form-stack" onSubmit={handleLogin}>
          {mode === "register" && (
            <label>
              Name
              <input
                autoComplete="name"
                maxLength={100}
                value={name}
                onChange={(event) => setName(event.target.value)}
                required
              />
            </label>
          )}
          <label>
            Email
            <input
              autoComplete="email"
              type="email"
              value={email}
              onChange={(event) => setEmail(event.target.value)}
              required
            />
          </label>
          <label>
            Password
            <input
              autoComplete={mode === "login" ? "current-password" : "new-password"}
              type="password"
              minLength={mode === "register" ? 12 : 1}
              maxLength={128}
              value={password}
              onChange={(event) => setPassword(event.target.value)}
              required
            />
            {mode === "register" && (
              <span className="field-hint">Use at least 12 characters.</span>
            )}
          </label>
          <button className="primary-button" type="submit" disabled={busy}>
            {busy ? "Please wait…" : mode === "login" ? "Sign in" : "Create account"}
          </button>
        </form>
        {message && <p className="error-message" role="alert">{message}</p>}
        <p className="fine-print">
          Audio is analyzed only after you give explicit consent.
        </p>
      </section>
    </main>
  );
}

export default Login;