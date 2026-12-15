import { useQueryClient } from '@tanstack/react-query';
import { createContext, useCallback, useContext, useEffect, useState } from 'react';
import { fetchMe } from '../services/authService';

const SessionContext = createContext(null);

function getOrCreateSessionId() {
  const key = 'smartrent_session_id';
  let id = localStorage.getItem(key);
  if (!id) {
    id = `sess_${Date.now()}_${Math.random().toString(36).slice(2, 9)}`;
    localStorage.setItem(key, id);
  }
  return id;
}

function clearBiChatHistory() {
  try {
    Object.keys(sessionStorage).forEach((k) => {
      if (k.startsWith('smartrent_bi_chat_')) {
        sessionStorage.removeItem(k);
      }
    });
  } catch {
    // Bỏ qua nếu trình duyệt chặn sessionStorage
  }
}

export function SessionProvider({ children }) {
  const queryClient = useQueryClient();
  const [sessionId] = useState(getOrCreateSessionId);
  const [sessionNotice, setSessionNotice] = useState('');
  const [user, setUser] = useState(() => {
    try {
      const saved = localStorage.getItem('smartrent_user');
      return saved ? JSON.parse(saved) : null;
    } catch {
      return null;
    }
  });

  const clearPersonalCaches = useCallback(() => {
    queryClient.invalidateQueries({ queryKey: ['smart-recommendations'] });
    queryClient.invalidateQueries({ queryKey: ['wishlist'] });
    queryClient.invalidateQueries({ queryKey: ['search-history'] });
  }, [queryClient]);

  useEffect(() => {
    const token = localStorage.getItem('smartrent_token');
    if (token) {
      fetchMe()
        .then((u) => {
          setUser(u);
          localStorage.setItem('smartrent_user', JSON.stringify(u));
        })
        .catch(() => {
          localStorage.removeItem('smartrent_token');
          localStorage.removeItem('smartrent_user');
          clearBiChatHistory();
          setUser(null);
          clearPersonalCaches();
        });
    }
  }, [clearPersonalCaches]);

  useEffect(() => {
    const handleExpired = () => {
      clearBiChatHistory();
      setUser(null);
      setSessionNotice('Phiên đăng nhập đã hết hạn, vui lòng đăng nhập lại.');
      clearPersonalCaches();
    };
    window.addEventListener('smartrent:auth-expired', handleExpired);
    return () => window.removeEventListener('smartrent:auth-expired', handleExpired);
  }, [clearPersonalCaches]);

  const setAuthSession = (token, userProfile) => {
    localStorage.setItem('smartrent_token', token);
    localStorage.setItem('smartrent_user', JSON.stringify(userProfile));
    setSessionNotice('');
    setUser(userProfile);
    clearPersonalCaches();
  };

  const logout = () => {
    localStorage.removeItem('smartrent_token');
    localStorage.removeItem('smartrent_user');
    clearBiChatHistory();
    setSessionNotice('');
    setUser(null);
    queryClient.clear();
  };

  return (
    <SessionContext.Provider
      value={{
        sessionId,
        user,
        isAdmin: user?.role === 'admin',
        sessionNotice,
        clearSessionNotice: () => setSessionNotice(''),
        setAuthSession,
        logout,
      }}
    >
      {children}
    </SessionContext.Provider>
  );
}

export function useSession() {
  const ctx = useContext(SessionContext);
  if (!ctx) {
    throw new Error('useSession must be used within SessionProvider');
  }
  return ctx;
}
