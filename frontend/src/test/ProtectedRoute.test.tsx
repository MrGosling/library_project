import { test, expect, vi } from 'vitest';
import { render, screen } from '@testing-library/react';
import { MemoryRouter, Route, Routes } from 'react-router-dom';

import { AuthContext } from '../context/AuthContext';
import ProtectedRoute from '../components/ProtectedRoute';
import { makeUser } from './authFixture';

test('авторизованный пользователь видит страницу', () => {
  const authValue = {
    token: 'jwt',
    isAuthenticated: true,
    user: makeUser('reader'),
    isLoading: false,
    login: vi.fn(),
    register: vi.fn(),
    logout: vi.fn(),
  };

  render(
    <MemoryRouter initialEntries={['/profile']}>
      <AuthContext.Provider value={authValue}>
        <Routes>
          <Route
            path="/profile"
            element={
              <ProtectedRoute>
                <div>Личный кабинет</div>
              </ProtectedRoute>
            }
          />
        </Routes>
      </AuthContext.Provider>
    </MemoryRouter>
  );

  expect(screen.getByText('Личный кабинет')).toBeInTheDocument();
});

test('неавторизованный пользователь перенаправляется на логин', () => {
  const authValue = {
    token: null,
    isAuthenticated: false,
    user: null,
    isLoading: false,
    login: vi.fn(),
    register: vi.fn(),
    logout: vi.fn(),
  };

  render(
    <MemoryRouter initialEntries={['/profile']}>
      <AuthContext.Provider value={authValue}>
        <Routes>
          <Route
            path="/profile"
            element={
              <ProtectedRoute>
                <div>Личный кабинет</div>
              </ProtectedRoute>
            }
          />
          <Route path="/login" element={<div>Страница входа</div>} />
        </Routes>
      </AuthContext.Provider>
    </MemoryRouter>
  );

  expect(screen.getByText('Страница входа')).toBeInTheDocument();
  expect(screen.queryByText('Личный кабинет')).not.toBeInTheDocument();
});

test.each(['reader', 'admin'] as const)('доступ к административному маршруту: %s', (role) => {
  render(
    <MemoryRouter>
      <AuthContext.Provider value={{
        token: 'jwt', user: makeUser(role), isAuthenticated: true, isLoading: false,
        login: vi.fn(), register: vi.fn(), logout: vi.fn(),
      }}>
        <ProtectedRoute requiredRole="admin">
          <div>Редактирование книги</div>
        </ProtectedRoute>
      </AuthContext.Provider>
    </MemoryRouter>
  );
  if (role === 'admin') {
    expect(screen.getByText('Редактирование книги')).toBeInTheDocument();
  } else {
    expect(screen.getByText(/Недостаточно прав/)).toBeInTheDocument();
    expect(screen.queryByText('Редактирование книги')).not.toBeInTheDocument();
  }
});

test('ожидание /auth/me не перенаправляет на вход', () => {
  render(
    <MemoryRouter>
      <AuthContext.Provider value={{
        token: 'jwt', user: null, isAuthenticated: false, isLoading: true,
        login: vi.fn(), register: vi.fn(), logout: vi.fn(),
      }}>
        <ProtectedRoute><div>Личный кабинет</div></ProtectedRoute>
      </AuthContext.Provider>
    </MemoryRouter>
  );
  expect(screen.getByText('Проверка сессии...')).toBeInTheDocument();
  expect(screen.queryByText('Личный кабинет')).not.toBeInTheDocument();
});
