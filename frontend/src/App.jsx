
import { Route, Routes } from "react-router-dom";
import Hero from "./components/Hero";
import ServiceCards from "./components/ServiceCards";
import BackendStatus from "./components/BackendStatus/index.jsx";
import Footer from "./components/Footer";
import Navbar from "./components/Navbar";
import Login from "./pages/Login";
import Register from "./pages/Register";
import CitizenDashboard from "./pages/CitizenDashboard";
import AdminDashboard from "./pages/AdminDashboard";
import OfficerDashboard from "./pages/OfficerDashboard";
import Profile from "./pages/Profile";
import NotFound from "./pages/NotFound";
import ProtectedRoute from "./routes/ProtectedRoute";

const Home = () => <><div id="top"><Navbar /></div><Hero /><ServiceCards /><BackendStatus /><Footer /></>;

const App = () => {
  return (
    <Routes>
      <Route path="/" element={<Home />} />
      <Route path="/login" element={<Login />} />
      <Route path="/register" element={<Register />} />
      <Route element={<ProtectedRoute />}><Route path="/profile" element={<Profile />} /></Route>
      <Route element={<ProtectedRoute roles={["citizen"]} />}><Route path="/dashboard" element={<CitizenDashboard />} /></Route>
      <Route element={<ProtectedRoute roles={["officer"]} />}><Route path="/officer" element={<OfficerDashboard />} /></Route>
      <Route element={<ProtectedRoute roles={["admin"]} />}><Route path="/admin" element={<AdminDashboard />} /></Route>
      <Route path="*" element={<NotFound />} />
    </Routes>
  );
};

export default App;
