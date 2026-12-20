import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { useAuth } from "../../context/AuthContext";
import Navbar from "../../components/Navbar";
import "../Login/index.css";

const Register = () => {
  const { register } = useAuth();
  const navigate = useNavigate();
  const [form, setForm] = useState({ full_name: "", email: "", password: "" });
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  const submit = async (event) => {
    event.preventDefault();
    setError("");
    setBusy(true);
    try {
      await register(form.full_name, form.email, form.password);
      navigate("/dashboard");
    } catch (requestError) {
      const detail = requestError.response?.data?.detail;
      setError(Array.isArray(detail) ? detail.map((item) => item.msg).join(" ") : detail || "Unable to create your account. Please try again.");
    } finally {
      setBusy(false);
    }
  };

  return <><Navbar /><main className="auth-page"><form className="auth-card" onSubmit={submit}>
    <p className="eyebrow">GET STARTED</p><h1>Create your account</h1><p className="auth-intro">Registration creates a citizen account.</p>
    <label>Full name<input autoComplete="name" required minLength="2" maxLength="150" value={form.full_name} onChange={(event) => setForm({ ...form, full_name: event.target.value })} /></label>
    <label>Email address<input type="email" autoComplete="email" required value={form.email} onChange={(event) => setForm({ ...form, email: event.target.value })} /></label>
    <label>Password<input type="password" autoComplete="new-password" required minLength="8" maxLength="128" value={form.password} onChange={(event) => setForm({ ...form, password: event.target.value })} /><small>Use at least 8 characters.</small></label>
    {error && <p className="form-error" role="alert">{error}</p>}
    <button className="primary-button" disabled={busy}>{busy ? "Creating account…" : "Create account"}</button>
    <p className="auth-switch">Already registered? <Link to="/login">Sign in</Link></p>
  </form></main></>;
};

export default Register;
