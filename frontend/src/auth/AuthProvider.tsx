import React, { useCallback, useEffect, useMemo, useState } from 'react';
import {
  getCurrentAccount,
  loginAccount,
  registerAccount,
} from '../api/auth';
import { getAccessToken, setAccessToken } from '../api/client';
import { AuthContext, type AuthContextValue } from './authContext';
import type { AuthUser } from '../api/auth';

export const AuthProvider: React.FC<React.PropsWithChildren> = ({ children }) => {
  const [user, setUser] = useState<AuthUser | null>(null);
  const [loading, setLoading] = useState(() => Boolean(getAccessToken()));

  const logout = useCallback(() => {
    setAccessToken('');
    setUser(null);
  }, []);

  useEffect(() => {
    const handleUnauthorized = () => logout();
    window.addEventListener('polyvoice:unauthorized', handleUnauthorized);
    if (!getAccessToken()) {
      return () => window.removeEventListener('polyvoice:unauthorized', handleUnauthorized);
    }
    getCurrentAccount()
      .then(setUser)
      .catch(logout)
      .finally(() => setLoading(false));
    return () => window.removeEventListener('polyvoice:unauthorized', handleUnauthorized);
  }, [logout]);

  const value = useMemo<AuthContextValue>(() => ({
    user,
    loading,
    login: async (email, password) => {
      const response = await loginAccount(email, password);
      setAccessToken(response.access_token);
      setUser(response.user);
    },
    register: async (email, password, displayName) => {
      const response = await registerAccount(email, password, displayName);
      setAccessToken(response.access_token);
      setUser(response.user);
    },
    logout,
  }), [user, loading, logout]);

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
};
