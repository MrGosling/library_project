import { afterEach, beforeEach, expect, test, vi } from 'vitest';
import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter, Route, Routes } from 'react-router-dom';

import api, { TOKEN_KEY } from '../api';
import { AuthProvider } from '../context/AuthContext';
import Register from '../pages/Register';

beforeEach(() => {
  localStorage.removeItem(TOKEN_KEY);
});

afterEach(() => {
  vi.restoreAllMocks();
});

function renderRegister() {
  render(
    <MemoryRouter initialEntries={['/register']}>
      <AuthProvider>
        <Routes>
          <Route path="/register" element={<Register />} />
          <Route path="/login" element={<div>Страница входа</div>} />
        </Routes>
      </AuthProvider>
    </MemoryRouter>
  );
}

async function submitForm() {
  await userEvent.type(screen.getByLabelText('Логин'), 'reader');
  await userEvent.type(screen.getByLabelText('Email'), 'reader@example.com');
  await userEvent.type(screen.getByLabelText('Пароль'), 'test-password');
  await userEvent.click(screen.getByRole('button', { name: 'Зарегистрироваться' }));
}

test('регистрация через AuthContext отправляет данные и перенаправляет на вход', async () => {
  const post = vi.spyOn(api, 'post').mockResolvedValue({ data: { id: 1 } });
  renderRegister();
  await submitForm();

  expect(post).toHaveBeenCalledWith('/users/register', {
    username: 'reader',
    email: 'reader@example.com',
    first_name: null,
    last_name: null,
    password: 'test-password',
  });
  expect(await screen.findByText('Страница входа')).toBeInTheDocument();
  expect(localStorage.getItem(TOKEN_KEY)).toBeNull();
});

test('при ошибке регистрации пользователь остаётся на форме', async () => {
  vi.spyOn(api, 'post').mockRejectedValue(new Error('Логин уже занят'));
  renderRegister();
  await submitForm();

  expect(await screen.findByText('Логин уже занят')).toBeInTheDocument();
  expect(screen.queryByText('Страница входа')).not.toBeInTheDocument();
});
