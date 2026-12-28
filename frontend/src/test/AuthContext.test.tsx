import { afterEach, beforeEach, expect, test, vi } from 'vitest';
import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';

import api, { TOKEN_KEY } from '../api';
import { AuthProvider, useAuth } from '../context/AuthContext';
import { makeUser } from './authFixture';

function Probe() {
  const { user, isLoading, login, logout } = useAuth();
  return (
    <>
      <p>{isLoading ? 'Проверка' : user?.role ?? 'Гость'}</p>
      <button onClick={() => void login({ email: 'reader@example.com', password: 'pass' })}>
        Войти
      </button>
      <button onClick={logout}>Выйти</button>
    </>
  );
}

function renderAuth() {
  render(<AuthProvider><Probe /></AuthProvider>);
}

beforeEach(() => localStorage.removeItem(TOKEN_KEY));
afterEach(() => {
  vi.restoreAllMocks();
  localStorage.removeItem(TOKEN_KEY);
});

test('после входа роль берётся из /auth/me, а JWT сохраняется', async () => {
  const post = vi.spyOn(api, 'post').mockResolvedValue({
    data: { access_token: 'jwt', token_type: 'bearer', user: makeUser('reader') },
  });
  const get = vi.spyOn(api, 'get').mockResolvedValue({ data: makeUser('admin') });
  renderAuth();
  await userEvent.click(screen.getByRole('button', { name: 'Войти' }));

  expect(post).toHaveBeenCalledWith('/auth/login', {
    email: 'reader@example.com', password: 'pass',
  });
  expect(await screen.findByText('admin')).toBeInTheDocument();
  expect(get).toHaveBeenCalledWith('/auth/me');
  expect(localStorage.getItem(TOKEN_KEY)).toBe('jwt');

  await userEvent.click(screen.getByRole('button', { name: 'Выйти' }));
  expect(screen.getByText('Гость')).toBeInTheDocument();
  expect(localStorage.getItem(TOKEN_KEY)).toBeNull();
});

test('профиль восстанавливается после перезагрузки', async () => {
  localStorage.setItem(TOKEN_KEY, 'jwt');
  vi.spyOn(api, 'get').mockResolvedValue({ data: makeUser() });
  renderAuth();
  expect(await screen.findByText('reader')).toBeInTheDocument();
});

test('невалидная сессия очищается', async () => {
  localStorage.setItem(TOKEN_KEY, 'expired');
  vi.spyOn(api, 'get').mockRejectedValue(new Error('Invalid token'));
  renderAuth();

  await waitFor(() => expect(localStorage.getItem(TOKEN_KEY)).toBeNull());
  expect(await screen.findByText('Гость')).toBeInTheDocument();
});
