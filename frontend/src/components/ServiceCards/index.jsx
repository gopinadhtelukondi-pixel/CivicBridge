import { Building2, HeartPulse, Scale, Shield } from "lucide-react";
import "./index.css";

const services = [
  { icon: Building2, title: "Government Services", description: "Understand government schemes, certificates and public services." },
  { icon: Scale, title: "Legal Assistance", description: "Learn about legal rights, procedures and basic legal guidance." },
  { icon: Shield, title: "Police Assistance", description: "Get information about complaints, safety and police procedures." },
  { icon: HeartPulse, title: "Healthcare", description: "Find guidance about public healthcare services and facilities." }
];

const ServiceCards = () => <section className="services-section" id="services">
  <div className="services-heading"><h2>How Can We Help You?</h2><p>Choose a category to get the assistance you need.</p></div>
  <div className="services-grid">{services.map((service) => {
    const Icon = service.icon;
    return <article className="service-card" key={service.title}><div className="service-icon"><Icon size={28} strokeWidth={1.8} /></div><h3>{service.title}</h3><p>{service.description}</p></article>;
  })}</div>
</section>;

export default ServiceCards;
