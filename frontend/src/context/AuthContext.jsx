import { createContext, useCallback, useContext, useEffect, useMemo, useState } from "react";
import API from "../services/api";

const AuthContext = createContext(null);

export const AuthProvider = ({ children }) => {
  const [user, setUser] = useState(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    // Discard the old client-only profile cache; authorization now comes from the API token.
    localStorage.removeItem("civicbridge_user");
    const token = localStorage.getItem("civicbridge_token");
    if (!token) {
      setLoading(false);
      return;
    }

    API.get("/auth/me")
      .then(({ data }) => setUser(data))
      .catch(() => {
        localStorage.removeItem("civicbridge_token");
        setUser(null);
      })
      .finally(() => setLoading(false));
  }, []);

  useEffect(() => {
    const handleUnauthorized = () => setUser(null);
    window.addEventListener("civicbridge:unauthorized", handleUnauthorized);
    return () => window.removeEventListener("civicbridge:unauthorized", handleUnauthorized);
  }, []);

  const login = useCallback(async (email, password) => {
    const { data } = await API.post("/auth/login", { email, password });
    localStorage.setItem("civicbridge_token", data.access_token);
    const profile = await API.get("/auth/me");
    setUser(profile.data);
    return profile.data;
  }, []);

  const register = useCallback(async (full_name, email, password) => {
    await API.post("/auth/register", { full_name, email, password });
    return login(email, password);
  }, [login]);

  const logout = useCallback(() => {
    localStorage.removeItem("civicbridge_token");
    setUser(null);
  }, []);

  const value = useMemo(() => ({ user, loading, login, register, logout }), [user, loading, login, register, logout]);
  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
};

export const useAuth = () => useContext(AuthContext);
