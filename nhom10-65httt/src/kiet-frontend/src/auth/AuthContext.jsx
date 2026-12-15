import React, { createContext, useCallback, useContext, useEffect, useMemo, useState } from 'react';
import { isSupabaseConfigured, supabase } from '../services/supabase';

const AuthContext = createContext(null);

export function AuthProvider({ children }) {
  const [session, setSession] = useState(null);
  const [sessionLoading, setSessionLoading] = useState(true);
  const [role, setRole] = useState(null);
  const [roleLoading, setRoleLoading] = useState(false);
  const [error, setError] = useState(null);

  useEffect(() => {
    if (!isSupabaseConfigured) {
      setSessionLoading(false);
      return undefined;
    }

    let active = true;
    const { data: { subscription } } = supabase.auth.onAuthStateChange((_event, nextSession) => {
      if (active) {
        setSession(nextSession);
        setError(null);
      }
    });

    supabase.auth.getSession()
      .then(({ data, error: sessionError }) => {
        if (!active) return;
        if (sessionError) setError(sessionError.message);
        setSession(data.session);
        setSessionLoading(false);
      })
      .catch((sessionError) => {
        if (!active) return;
        setError(sessionError.message || 'Không thể khôi phục phiên đăng nhập.');
        setSessionLoading(false);
      });

    return () => {
      active = false;
      subscription.unsubscribe();
    };
  }, []);

  const refreshRole = useCallback(async () => {
    if (!session?.user) return null;
    setRoleLoading(true);
    setError(null);
    try {
      const { data, error: roleError } = await supabase
        .from('profiles')
        .select('role')
        .eq('user_id', session.user.id)
        .maybeSingle();
      if (roleError) throw roleError;
      if (!data) throw new Error('Không tìm thấy hồ sơ quyền. Hãy chạy migration Supabase mới nhất.');
      setRole(data.role);
      return data.role;
    } catch (roleError) {
      setRole(null);
      setError(roleError.message || 'Không thể tải quyền tài khoản.');
      return null;
    } finally {
      setRoleLoading(false);
    }
  }, [session?.user?.id]);

  useEffect(() => {
    if (session?.user) {
      refreshRole();
    } else {
      setRole(null);
      setRoleLoading(false);
    }
  }, [session?.user?.id, refreshRole]);

  const value = useMemo(() => ({
    session,
    user: session?.user || null,
    role,
    loading: sessionLoading || roleLoading,
    error,
    refreshRole,
    signIn(email, password) {
      if (!supabase) throw new Error('Supabase chưa được cấu hình.');
      return supabase.auth.signInWithPassword({ email, password });
    },
    signUp(email, password) {
      if (!supabase) throw new Error('Supabase chưa được cấu hình.');
      return supabase.auth.signUp({ email, password });
    },
    async signOut() {
      if (!supabase) throw new Error('Supabase chưa được cấu hình.');
      const { error: signOutError } = await supabase.auth.signOut();
      if (signOutError) throw signOutError;
    },
  }), [session, role, sessionLoading, roleLoading, error, refreshRole]);

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth() {
  const context = useContext(AuthContext);
  if (!context) throw new Error('useAuth must be used inside AuthProvider.');
  return context;
}
