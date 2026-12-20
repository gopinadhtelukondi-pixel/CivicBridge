import { Link } from "react-router-dom";
import Navbar from "../../components/Navbar";
import { useAuth } from "../../context/AuthContext";
import "./index.css";

const Profile = () => {
  const { user } = useAuth();
  return <><Navbar /><main className="profile-page"><section className="profile-card"><p className="eyebrow">YOUR ACCOUNT</p><h1>Profile</h1><dl><div><dt>Name</dt><dd>{user?.full_name}</dd></div><div><dt>Email</dt><dd>{user?.email}</dd></div><div><dt>Role</dt><dd className="capitalize">{user?.role}</dd></div>{user?.role === "officer" && <div><dt>Department</dt><dd>{user.department_name || "Not assigned"}</dd></div>}</dl><Link to={user?.role === "admin" ? "/admin" : user?.role === "officer" ? "/officer" : "/dashboard"}>Return to workspace</Link></section></main></>;
};

export default Profile;
