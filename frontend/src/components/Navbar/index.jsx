
import "./index.css";
import { Link } from "react-router-dom";
import { useAuth } from "../../context/AuthContext";

const Navbar = () => {
  const { user } = useAuth();
  const destination = !user ? "/login" : user.role === "admin" ? "/admin" : user.role === "officer" ? "/officer" : "/dashboard";

  return (
    <nav className="navbar">
      <div className="nav-container">
        <Link to="/" className="logo">CivicBridge</Link>

        <div className="nav-links">
          <Link to="/">Home</Link>
          <Link to="/#services">Services</Link>
          <Link to="/#about">About</Link>
          {user && <Link to="/profile">Profile</Link>}
        </div>

        <Link className="login-btn" to={destination}>{user ? "Workspace" : "Login"}</Link>
      </div>
    </nav>
  );
};

export default Navbar;
