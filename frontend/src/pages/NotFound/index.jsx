import { Link } from "react-router-dom";
import Navbar from "../../components/Navbar";
import "./index.css";

const NotFound = () => <><Navbar /><main className="not-found"><p className="eyebrow">404</p><h1>That page is unavailable</h1><p>The link may have changed or you may not have access to it.</p><Link to="/">Return home</Link></main></>;

export default NotFound;
