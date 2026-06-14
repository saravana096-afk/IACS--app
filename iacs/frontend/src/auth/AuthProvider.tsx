import React, { createContext, useContext, useEffect, useState } from "react";
import keycloak from "./keycloak";

export interface AuthUser {
  sub: string;
  name: string;
  email: string;
  role: string;
  entity_id?: number;
  sector_id?: number;
  department_id?: number;
  section_id?: number;
}

interface AuthContextValue {
  user: AuthUser | null;
  ready: boolean;
  logout: () => void;
  token: () => Promise<string>;
}

const AuthContext = createContext<AuthContextValue>({
  user: null,
  ready: false,
  logout: () => {},
  token: async () => "",
});

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [user, setUser] = useState<AuthUser | null>(null);
  const [ready, setReady] = useState(false);

  useEffect(() => {
    keycloak
      .init({ onLoad: "login-required", checkLoginIframe: false })
      .then((authenticated) => {
        if (authenticated && keycloak.tokenParsed) {
          const p = keycloak.tokenParsed as Record<string, unknown>;
          setUser({
            sub: p.sub as string,
            name: (p.name ?? p.preferred_username ?? "") as string,
            email: (p.email ?? "") as string,
            role: (p.role ?? "") as string,
            entity_id: p.entity_id ? Number(p.entity_id) : undefined,
            sector_id: p.sector_id ? Number(p.sector_id) : undefined,
            department_id: p.department_id ? Number(p.department_id) : undefined,
            section_id: p.section_id ? Number(p.section_id) : undefined,
          });
        }
        setReady(true);
      })
      .catch(() => setReady(true));
  }, []);

  const logout = () => keycloak.logout();

  const token = async (): Promise<string> => {
    await keycloak.updateToken(30);
    return keycloak.token ?? "";
  };

  return (
    <AuthContext.Provider value={{ user, ready, logout, token }}>
      {children}
    </AuthContext.Provider>
  );
}

export const useAuth = () => useContext(AuthContext);
