import { Navigate, useLocation } from "react-router-dom";
import { useAuth } from "../../state/AuthContext.jsx";
import { LogoMark } from "../Logo.jsx";

export function Splash() {
  return (
    <div className="splash" role="status" aria-live="polite">
      <span className="splash-mark">
        <LogoMark size={56} />
      </span>
      <p className="muted">Loading Twiggy Genie</p>
    </div>
  );
}

export default function RequireAuth({ children }) {
  const { token, user, booting } = useAuth();
  const location = useLocation();
  if (!token) return <Navigate to="/login" replace state={{ from: location.pathname + location.search }} />;
  if (booting && !user) return <Splash />;
  return children;
}
