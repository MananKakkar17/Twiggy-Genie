import { createContext, useCallback, useContext, useEffect, useMemo, useRef, useState } from "react";
import { api, setAuthHooks } from "../lib/api.js";
import { clearStored, readStored, writeStored } from "../lib/storage.js";

const AuthContext = createContext(null);

function storedSession() {
  const token = readStored("token");
  return token ? { token, user: readStored("user") } : null;
}

export function AuthProvider({ children }) {
  const [session, setSession] = useState(storedSession);
  const [booting, setBooting] = useState(() => Boolean(storedSession()));
  const [notice, setNotice] = useState(null);
  const tokenRef = useRef(session?.token ?? null);

  const adopt = useCallback((token, user) => {
    tokenRef.current = token;
    writeStored("token", token);
    writeStored("user", user);
    setSession({ token, user });
  }, []);

  const signOutLocal = useCallback((why = null) => {
    tokenRef.current = null;
    clearStored();
    setSession(null);
    setNotice(why);
  }, []);

  useEffect(() => {
    setAuthHooks({
      getToken: () => tokenRef.current,
      onUnauthorized: () => signOutLocal("Your session ended. Sign in again to continue."),
    });
  }, [signOutLocal]);

  useEffect(() => {
    if (!tokenRef.current) return undefined;
    const controller = new AbortController();
    api
      .me(controller.signal)
      .then((user) => {
        writeStored("user", user);
        setSession((current) => (current ? { ...current, user } : current));
      })
      .catch(() => {})
      .finally(() => {
        if (!controller.signal.aborted) setBooting(false);
      });
    return () => controller.abort();
  }, []);

  const login = useCallback(
    async (email, password) => {
      const out = await api.login({ email, password });
      adopt(out.token, out.user);
      setNotice(null);
      return out.user;
    },
    [adopt],
  );

  const signup = useCallback(
    async (body) => {
      const out = await api.signup(body);
      adopt(out.token, out.user);
      setNotice(null);
      return out.user;
    },
    [adopt],
  );

  const startDemo = useCallback(
    async (profile) => {
      const { token } = await api.evalToken({ city: "Bengaluru", ...profile });
      tokenRef.current = token;
      const user = await api.me();
      adopt(token, user);
      setNotice(null);
      return user;
    },
    [adopt],
  );

  const logout = useCallback(async () => {
    try {
      await api.logout();
    } catch {
      return signOutLocal();
    }
    return signOutLocal();
  }, [signOutLocal]);

  const saveProfile = useCallback(async (body) => {
    const user = await api.saveProfile(body);
    writeStored("user", user);
    setSession((current) => (current ? { ...current, user } : current));
    return user;
  }, []);

  const value = useMemo(
    () => ({
      token: session?.token ?? null,
      user: session?.user ?? null,
      booting,
      notice,
      clearNotice: () => setNotice(null),
      login,
      signup,
      startDemo,
      logout,
      saveProfile,
    }),
    [session, booting, notice, login, signup, startDemo, logout, saveProfile],
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth() {
  const value = useContext(AuthContext);
  if (!value) throw new Error("useAuth needs an AuthProvider");
  return value;
}
