import { useCallback, useState } from "react";
import Login from "./pages/Login";
import Dashboard from "./pages/Dashboard";

function App() {
  const [token, setToken] = useState(() => localStorage.getItem("access_token"));

  const handleAuthenticated = useCallback((accessToken) => {
    localStorage.setItem("access_token", accessToken);
    setToken(accessToken);
  }, []);

  const handleLogout = useCallback(() => {
    localStorage.removeItem("access_token");
    setToken(null);
  }, []);

  return token ? (
    <Dashboard onLogout={handleLogout} />
  ) : (
    <Login onAuthenticated={handleAuthenticated} />
  );
}

export default App;