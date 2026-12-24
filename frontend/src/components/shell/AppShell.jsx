import { motion, useReducedMotion } from "motion/react";
import { Outlet, useLocation } from "react-router-dom";
import useMcpStatus from "../../hooks/useMcpStatus.js";
import { useAuth } from "../../state/AuthContext.jsx";
import { ChatProvider } from "../../state/ChatContext.jsx";
import { ShopProvider } from "../../state/ShopContext.jsx";
import ReplaceCartDialog from "../shop/ReplaceCartDialog.jsx";
import Rail from "./Rail.jsx";
import Topbar from "./Topbar.jsx";

function Frame() {
  const { token } = useAuth();
  const mcp = useMcpStatus(token);
  const reduce = useReducedMotion();
  const { pathname } = useLocation();
  return (
    <div className="frame">
      <a href="#main" className="skip-link">
        Skip to content
      </a>
      <Rail />
      <div className="frame-main">
        <Topbar mcp={mcp} />
        <main id="main" className="frame-page" tabIndex={-1}>
          <motion.div
            key={pathname}
            className="page-anim"
            initial={reduce ? false : { opacity: 0, y: 16 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.5, ease: [0.22, 1, 0.36, 1] }}
          >
            <Outlet context={{ mcp }} />
          </motion.div>
        </main>
      </div>
      <ReplaceCartDialog />
    </div>
  );
}

export default function AppShell() {
  const { user } = useAuth();
  return (
    <ShopProvider key={user.id}>
      <ChatProvider key={user.id}>
        <Frame />
      </ChatProvider>
    </ShopProvider>
  );
}
