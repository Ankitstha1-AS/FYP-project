import { useQueryClient } from "@tanstack/react-query";
import {
  createContext,
  useContext,
  useEffect,
  useMemo,
  useState,
  useSyncExternalStore,
  type ReactNode,
} from "react";

import { meKey, useLogin, useLogout, useMe } from "../../api/auth";
import { refreshTokens } from "../../api/client";
import { ratingKeys } from "../../api/ratings";
import { session } from "../../api/session";
import type { LoginCredentials, UserRead } from "../../api/types";

interface AuthContextValue {
  /** The signed-in user, or `null` when signed out (or still loading). */
  user: UserRead | null;
  /** True while the session is being restored or the profile is loading. */
  isLoading: boolean;
  login: (credentials: LoginCredentials) => Promise<UserRead>;
  logout: () => Promise<void>;
}

const AuthContext = createContext<AuthContextValue | null>(null);

interface AuthProviderProps {
  children: ReactNode;
}

export function AuthProvider({ children }: AuthProviderProps): JSX.Element {
  const queryClient = useQueryClient();
  const accessToken = useSyncExternalStore(session.subscribe, session.getAccessToken);
  // After a reload only the refresh token survives: trade it for a new access token first.
  const [restoring, setRestoring] = useState(
    () => session.getAccessToken() === null && session.getRefreshToken() !== null,
  );
  const me = useMe(accessToken !== null && !restoring);
  const { mutateAsync: login } = useLogin();
  const { mutateAsync: logout } = useLogout();

  useEffect(() => {
    if (!restoring) return;
    void refreshTokens().finally(() => setRestoring(false));
  }, [restoring]);

  // Whenever the session ends (logout or a failed refresh), drop all per-user cached data.
  useEffect(
    () =>
      session.subscribe(() => {
        if (session.getAccessToken() !== null) return;
        queryClient.removeQueries({ queryKey: meKey });
        queryClient.removeQueries({ queryKey: ratingKeys.all });
      }),
    [queryClient],
  );

  const value = useMemo<AuthContextValue>(
    () => ({
      user: accessToken !== null ? (me.data ?? null) : null,
      isLoading: restoring || (accessToken !== null && me.isPending),
      login,
      logout,
    }),
    [accessToken, me.data, me.isPending, restoring, login, logout],
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth(): AuthContextValue {
  const value = useContext(AuthContext);
  if (!value) throw new Error("useAuth must be used inside <AuthProvider>");
  return value;
}
