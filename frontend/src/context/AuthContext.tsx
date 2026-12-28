import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useState,
  type ReactNode,
} from 'react';

import { AUTH_LOGOUT_EVENT, TOKEN_KEY } from '../api';
import * as authService from '../services/auth';
import type { AuthLoginResponse, LoginCredentials, RegisterPayload, User } from '../types';

// Типизируем объект, который будет лежать в контексте
export interface AuthContextType {
  token: string | null;
  user: User | null;
  isLoading: boolean;
  isAuthenticated: boolean;
  login: (credentials: LoginCredentials) => Promise<AuthLoginResponse>;
  register: (payload: RegisterPayload) => Promise<User>;
  logout: () => void;
}

// eslint-disable-next-line react-refresh/only-export-components
export const AuthContext = createContext<AuthContextType | null>(null);

interface Session {
  token: string | null;
  user: User | null;
}

interface AuthProviderProps {
  children: ReactNode;
}

export function AuthProvider({ children }: AuthProviderProps) {
  const [{ token, user }, setSession] = useState<Session>(() => ({
    token: localStorage.getItem(TOKEN_KEY),
    user: null,
  }));

  const logout = useCallback(() => {
    localStorage.removeItem(TOKEN_KEY);
    setSession({ token: null, user: null });
  }, []);

  const login = useCallback(async (credentials: LoginCredentials) => {
    const data = await authService.login(credentials);
    const accessToken = data.access_token;
    localStorage.setItem(TOKEN_KEY, accessToken);
    setSession({ token: null, user: null });
    try {
      const currentUser = await authService.getMe();
      if (localStorage.getItem(TOKEN_KEY) !== accessToken) {
        throw new Error('Сессия изменилась. Войдите снова.');
      }
      setSession({ token: accessToken, user: currentUser });
      return data;
    } catch (error) {
      if (localStorage.getItem(TOKEN_KEY) === accessToken) logout();
      throw error;
    }
  }, [logout]);

  // Сбрасываем состояние при принудительном выходе (401) и при изменении
  // токена в другой вкладке.
  useEffect(() => {
    const handleLogout = () => setSession({ token: null, user: null });
    const handleStorage = (event: StorageEvent) => {
      if (event.key === TOKEN_KEY || event.key === null) {
        setSession({ token: localStorage.getItem(TOKEN_KEY), user: null });
      }
    };
    window.addEventListener(AUTH_LOGOUT_EVENT, handleLogout);
    window.addEventListener('storage', handleStorage);
    return () => {
      window.removeEventListener(AUTH_LOGOUT_EVENT, handleLogout);
      window.removeEventListener('storage', handleStorage);
    };
  }, []);

  // При восстановлении сессии проверяем JWT и получаем профиль с сервера.
  // Пока профиль проверяется, защищённые страницы не отображаются.
  useEffect(() => {
    if (!token || user) return;
    let active = true;
    authService.getMe()
      .then((currentUser) => {
        if (active && localStorage.getItem(TOKEN_KEY) === token) {
          setSession({ token, user: currentUser });
        }
      })
      .catch(() => {
        if (active && localStorage.getItem(TOKEN_KEY) === token) logout();
      });
    return () => { active = false; };
  }, [token, user, logout]);

  const value = useMemo<AuthContextType>(
    () => ({
      token,
      user,
      isLoading: Boolean(token && !user),
      isAuthenticated: Boolean(token && user),
      login,
      register: authService.register,
      logout,
    }),
    [token, user, login, logout]
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

// eslint-disable-next-line react-refresh/only-export-components
export function useAuth() {
  const context = useContext(AuthContext);
  if (!context) {
    throw new Error('useAuth должен использоваться внутри AuthProvider');
  }
  return context;
}
