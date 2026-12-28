import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter } from 'react-router-dom';
import { expect, test, vi } from 'vitest';
import App from '../App';
import { AuthContext } from '../context/AuthContext';
import Button from '../components/ui/Button';
import Input from '../components/ui/Input';
import Table from '../components/ui/Table';

test('универсальная кнопка вызывает обработчик', async () => {
  const onClick = vi.fn();
  render(<Button variant="secondary" onClick={onClick}>Назад</Button>);
  await userEvent.click(screen.getByRole('button', { name: 'Назад' }));
  expect(onClick).toHaveBeenCalledOnce();
});

test('поле ввода связано с подписью и ошибкой', () => {
  render(<Input label="Название" error="Обязательное поле" />);
  const input = screen.getByLabelText('Название');
  expect(input).toHaveAttribute('aria-invalid', 'true');
  expect(input).toHaveAccessibleDescription('Обязательное поле');
});

test('таблица отображает переданные строки', () => {
  render(<Table data={[{ id: 1, title: 'Атлас' }]} rowKey={(row) => row.id}
    columns={[{ key: 'title', title: 'Название' }]} />);
  expect(screen.getByRole('columnheader', { name: 'Название' })).toBeInTheDocument();
  expect(screen.getByRole('cell', { name: 'Атлас' })).toBeInTheDocument();
});

test.each(['/books/new', '/books/1/edit'])('защищённая форма %s требует входа', (path) => {
  render(<MemoryRouter initialEntries={[path]}>
    <AuthContext.Provider value={{ token: null, user: null, isLoading: false, isAuthenticated: false, login: vi.fn(), register: vi.fn(), logout: vi.fn() }}>
      <App />
    </AuthContext.Provider>
  </MemoryRouter>);
  expect(screen.getByLabelText('Email')).toBeInTheDocument();
});
