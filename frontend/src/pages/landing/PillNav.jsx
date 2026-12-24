import { Link } from "react-router-dom";
import Logo from "../../components/Logo.jsx";
import { useAuth } from "../../state/AuthContext.jsx";

const LINKS = [
  ["How it works", "#how"],
  ["Safety", "#safety"],
  ["Tracking", "#track"],
  ["Personas", "#personas"],
  ["Connect", "#connect"],
];

export default function PillNav() {
  const { token } = useAuth();
  return (
    <header className="pillnav-wrap">
      <nav className="pillnav" aria-label="Main">
        <Link to="/" className="pillnav-logo" aria-label="Twiggy Genie home">
          <Logo size={30} />
        </Link>
        <ul className="pillnav-links">
          {LINKS.map(([label, href]) => (
            <li key={href}>
              <a href={href}>{label}</a>
            </li>
          ))}
        </ul>
        {token ? (
          <Link to="/app" className="btn btn-sm">
            Open app
          </Link>
        ) : (
          <div className="pillnav-actions">
            <Link to="/login" className="pillnav-login">
              Sign in
            </Link>
            <Link to="/signup" className="btn btn-sm">
              Try Genie
            </Link>
          </div>
        )}
      </nav>
    </header>
  );
}
