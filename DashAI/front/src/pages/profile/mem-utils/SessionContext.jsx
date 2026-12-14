import React, {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useRef,
  useState,
} from "react";
import PropTypes from "prop-types";

import { setUnauthorizedHandler } from "../../../api/api";
import { resetCredentialStatuses } from "../../../components/credentials/credentialStatus";
import * as authService from "./authService";

const SessionContext = createContext(null);

/**
 * Keeps the logged-in user and exposes the session actions to the whole app
 * through `useSession()`.
 */
export function SessionProvider({ children }) {
  const [user, setUser] = useState(null);
  // True until the backend has said who is logged in; guards wait for it
  const [loading, setLoading] = useState(true);
  // True when a session that was open stopped being valid
  const [expired, setExpired] = useState(false);

  // Read by the 401 handler, which is registered once
  const userRef = useRef(null);
  useEffect(() => {
    userRef.current = user;
  }, [user]);

  useEffect(() => {
    // A 401 without a session (wrong password, first load) is not an expiry
    setUnauthorizedHandler(() => {
      if (userRef.current) {
        resetCredentialStatuses();
        setUser(null);
        setExpired(true);
      }
    });
    return () => setUnauthorizedHandler(null);
  }, []);

  useEffect(() => {
    authService
      .getCurrentUser()
      // An unreachable backend is treated as no session
      .catch(() => null)
      .then((currentUser) => {
        setUser(currentUser);
        setLoading(false);
      });
  }, []);

  const login = useCallback(async (identifier, password) => {
    const loggedUser = await authService.login(identifier, password);
    // Credentials belong to each user, so the cached statuses are not theirs
    resetCredentialStatuses();
    setUser(loggedUser);
    setExpired(false);
    return loggedUser;
  }, []);

  const logout = useCallback(async () => {
    await authService.logout();
    resetCredentialStatuses();
    setUser(null);
  }, []);

  // The backend starts a session for the new account right away
  const register = useCallback(async (data) => {
    const newUser = await authService.register(data);
    resetCredentialStatuses();
    setUser(newUser);
    setExpired(false);
    return newUser;
  }, []);

  // Other accounts are managed from the admin views (api/users)
  const updateProfile = useCallback(async (changes) => {
    setUser(await authService.updateProfile(changes));
  }, []);

  const changePassword = useCallback(
    (currentPassword, newPassword) =>
      authService.changePassword(currentPassword, newPassword),
    [],
  );

  // Permissions come from the global role, as computed by the backend;
  // project roles are not checked yet
  const can = useCallback(
    (permission) => Boolean(user) && user.permissions.includes(permission),
    [user],
  );

  const value = useMemo(
    () => ({
      user,
      loading,
      expired,
      isAuthenticated: Boolean(user),
      login,
      logout,
      register,
      updateProfile,
      changePassword,
      can,
    }),
    [
      user,
      loading,
      expired,
      login,
      logout,
      register,
      updateProfile,
      changePassword,
      can,
    ],
  );

  return (
    <SessionContext.Provider value={value}>{children}</SessionContext.Provider>
  );
}

SessionProvider.propTypes = {
  children: PropTypes.node.isRequired,
};

export function useSession() {
  const context = useContext(SessionContext);
  if (!context) {
    throw new Error("useSession must be used within a SessionProvider");
  }
  return context;
}

/**
 * Tells whether the logged-in user has a global permission. Unlike
 * `useSession()`, it answers false outside a SessionProvider, so shared
 * controls rendered on their own (as in tests) hide what needs it.
 */
export function useCan(permission) {
  const context = useContext(SessionContext);
  return Boolean(context?.can(permission));
}
