import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { useAuth } from "../../context/AuthContext";
import Navbar from "../../components/Navbar";
import "./index.css";

const Login = () => {
  const { login } = useAuth();
  const navigate = useNavigate();
  const [form, setForm] = useState({ email: "", password: "" });
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  const submit = async (event) => {
    event.preventDefault();
    setError("");
    setBusy(true);
    try {
      const user = await login(form.email, form.password);
      navigate(user.role === "admin" ? "/admin" : user.role === "officer" ? "/officer" : "/dashboard");
    } catch (requestError) {
      const detail = requestError.response?.data?.detail;
      setError(Array.isArray(detail) ? detail.map((item) => item.msg).join(" ") : detail || "Unable to sign in. Check your details and try again.");
    } finally {
      setBusy(false);
    }
  };

  return <><Navbar /><main className="auth-page"><form className="auth-card" onSubmit={submit}>
    <p className="eyebrow">WELCOME BACK</p><h1>Sign in to CivicBridge</h1><p className="auth-intro">Continue to your civic information workspace.</p>
    <label>Email address<input type="email" autoComplete="email" required value={form.email} onChange={(event) => setForm({ ...form, email: event.target.value })} /></label>
    <label>Password<input type="password" autoComplete="current-password" required value={form.password} onChange={(event) => setForm({ ...form, password: event.target.value })} /></label>
    {error && <p className="form-error" role="alert">{error}</p>}
    <button className="primary-button" disabled={busy}>{busy ? "Signing in…" : "Sign in"}</button>
    <p className="auth-switch">New to CivicBridge? <Link to="/register">Create an account</Link></p>
  </form></main></>;
};

export default Login;
