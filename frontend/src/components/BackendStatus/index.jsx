import { useEffect, useState } from "react";
import API from "../../services/api";
import "./index.css";

const BackendStatus = () => {
  const [status, setStatus] = useState("Checking...");

  useEffect(() => {
    API.get("/health")
      .then(() => setStatus("Backend Connected"))
      .catch(() => setStatus("Backend Disconnected"));
  }, []);

  return (
    <div className="backend-status">
      <p>{status}</p>
    </div>
  );
};

export default BackendStatus;
