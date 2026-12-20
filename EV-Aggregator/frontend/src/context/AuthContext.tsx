import React, { createContext, useCallback, useContext, useEffect, useState } from 'react';
import { useQueryClient } from '@tanstack/react-query';
import { User } from '../types';
import { setMemoryAccessToken } from '../services/api';
import { authApi } from '../services/endpoints';

import {rememberCenter} from '../components/Travel';
import {home} from '../components/MapView';

interface AuthContextValue {
  user: User | null;
  loading: boolean;
  setSessionUser: (user: User | null, accessToken?: string | null) => void;
  refreshUser: () => Promise<void>;
  logout: () => Promise<void>;
}

const AuthContext = createContext<AuthContextValue | undefined>(undefined);

export const AuthProvider: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const [user, setUser] = useState<User | null>(null);
  const [loading, setLoading] = useState<boolean>(true);
  const queryClient = useQueryClient();

  const setSessionUser = useCallback((nextUser: User | null, accessToken?: string | null) => {
    if (accessToken !== undefined) {
      setMemoryAccessToken(accessToken);
    }
    setUser(nextUser);
  }, []);

  const refreshUser = useCallback(async () => {
    try {
      const me = await authApi.me();
      setUser(me);
    } catch {
      setUser(null);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    refreshUser();
  }, [refreshUser]);

  const logout = useCallback(async () => {
    try {
      await authApi.logout();
    } catch {
      // ignore
    } finally {
      setMemoryAccessToken(null);
      setUser(null);
      rememberCenter(home);
      queryClient.clear();
    }
  }, [queryClient]);

  return (
    <AuthContext.Provider value={{ user, loading, setSessionUser, refreshUser, logout }}>
      {children}
    </AuthContext.Provider>
  );
};

export function useAuth() {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error('useAuth must be used inside AuthProvider');
  return ctx;
}
