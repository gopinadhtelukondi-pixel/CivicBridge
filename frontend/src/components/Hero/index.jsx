
import "./index.css";
import { Link } from "react-router-dom";

const Hero = () => {
  return (
    <section className="hero">
      <div className="hero-content">
        <p className="hero-tag">YOUR TRUSTED CIVIC ASSISTANT</p>

        <h1>
          Government Services,
          <span> Made Simple.</span>
        </h1>

        <p className="hero-description">
          Get reliable guidance on government services, legal rights,
          police assistance and healthcare through one platform.
        </p>

        <Link className="hero-btn" to="/login">Ask a question</Link>
      </div>
    </section>
  );
};

export default Hero;
