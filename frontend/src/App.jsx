import { lazy, Suspense } from "react";
import { Navigate, Route, Routes } from "react-router-dom";
import RequireAuth, { Splash } from "./components/shell/RequireAuth.jsx";
import { AuthProvider } from "./state/AuthContext.jsx";
import { ToastProvider } from "./state/ToastContext.jsx";

const AppShell = lazy(() => import("./components/shell/AppShell.jsx"));
const AuthPage = lazy(() => import("./pages/AuthPage.jsx"));
const BrowsePage = lazy(() => import("./pages/app/BrowsePage.jsx"));
const ConnectPage = lazy(() => import("./pages/app/ConnectPage.jsx"));
const GeniePage = lazy(() => import("./pages/app/GeniePage.jsx"));
const GuardrailsPage = lazy(() => import("./pages/app/GuardrailsPage.jsx"));
const OrdersPage = lazy(() => import("./pages/app/OrdersPage.jsx"));
const PaymentsPage = lazy(() => import("./pages/app/PaymentsPage.jsx"));
const ProfilePage = lazy(() => import("./pages/app/ProfilePage.jsx"));
const RestaurantPage = lazy(() => import("./pages/app/RestaurantPage.jsx"));
const RunsPage = lazy(() => import("./pages/app/RunsPage.jsx"));
const ArtGallery = lazy(() => import("./pages/dev/ArtGallery.jsx"));
const OgCard = lazy(() => import("./pages/dev/OgCard.jsx"));
const LandingPage = lazy(() => import("./pages/landing/LandingPage.jsx"));

export default function App() {
  return (
    <AuthProvider>
      <ToastProvider>
        <Suspense fallback={<Splash />}>
          <Routes>
            <Route path="/" element={<LandingPage />} />
            <Route path="/login" element={<AuthPage mode="login" />} />
            <Route path="/signup" element={<AuthPage mode="signup" />} />
            {import.meta.env.DEV ? <Route path="/dev/art" element={<ArtGallery />} /> : null}
            {import.meta.env.DEV ? <Route path="/dev/og" element={<OgCard />} /> : null}
            <Route
              path="/app"
              element={
                <RequireAuth>
                  <AppShell />
                </RequireAuth>
              }
            >
              <Route index element={<GeniePage />} />
              <Route path="browse" element={<BrowsePage />} />
              <Route path="restaurant/:id" element={<RestaurantPage />} />
              <Route path="orders" element={<OrdersPage />} />
              <Route path="payments" element={<PaymentsPage />} />
              <Route path="guardrails" element={<GuardrailsPage />} />
              <Route path="runs" element={<RunsPage />} />
              <Route path="connect" element={<ConnectPage />} />
              <Route path="profile" element={<ProfilePage />} />
              <Route path="*" element={<Navigate to="/app" replace />} />
            </Route>
            <Route path="*" element={<Navigate to="/" replace />} />
          </Routes>
        </Suspense>
      </ToastProvider>
    </AuthProvider>
  );
}
