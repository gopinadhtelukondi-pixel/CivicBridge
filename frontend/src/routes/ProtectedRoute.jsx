import { Navigate, Outlet } from "react-router-dom";
import { useAuth } from "../context/AuthContext";

const ProtectedRoute = ({ roles }) => {
  const { user, loading } = useAuth();
  if (loading) return <main className="page-loading">Loading your account…</main>;
  if (!user) return <Navigate to="/login" replace />;
  if (roles && !roles.includes(user.role)) {
    const home = user.role === "admin" ? "/admin" : user.role === "officer" ? "/officer" : "/dashboard";
    return <Navigate to={home} replace />;
  }
  return <Outlet />;
};

export default ProtectedRoute;
