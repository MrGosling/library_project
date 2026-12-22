import { act, render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter } from 'react-router-dom';
import { beforeEach, expect, test, vi } from 'vitest';

import { AuthContext } from '../context/AuthContext';
import Books from '../pages/Books';
import { getBooks } from '../services/books';
import { getAuthors, getCategories, getGenres } from '../services/catalog';
import type { Book, ListParams } from '../types';

vi.mock('../services/books');
vi.mock('../services/catalog');

const mockedGetBooks = vi.mocked(getBooks);
const mockedGetAuthors = vi.mocked(getAuthors);
const mockedGetCategories = vi.mocked(getCategories);
const mockedGetGenres = vi.mocked(getGenres);

function renderBooks() {
  render(
    <MemoryRouter>
      <AuthContext.Provider
        value={{
          token: null,
          userId: null,
          isAuthenticated: false,
          login: vi.fn(),
          logout: vi.fn(),
        }}
      >
        <Books />
      </AuthContext.Provider>
    </MemoryRouter>
  );
}

beforeEach(() => {
  mockedGetBooks.mockResolvedValue([]);
  mockedGetAuthors.mockResolvedValue([]);
  mockedGetCategories.mockResolvedValue([]);
  mockedGetGenres.mockResolvedValue([]);
});

test('после сброса запоздавший ответ поиска не меняет каталог', async () => {
  const user = userEvent.setup();
  let finishSearch: ((value: Book[]) => void) | undefined;
  const search = new Promise<Book[]>((resolve) => {
    finishSearch = resolve;
  });

  mockedGetBooks.mockImplementation((params?: ListParams) =>
    params?.search
      ? search
      : Promise.resolve([{ id: 1, title: 'Атлас', pub_year: 2020, author_id: 1 }])
  );

  renderBooks();

  await screen.findByText('Атлас');
  await user.type(screen.getByPlaceholderText(/Поиск по названию/), 'море');
  await user.click(screen.getByRole('button', { name: 'Найти' }));

  expect(mockedGetBooks).toHaveBeenLastCalledWith(
    expect.objectContaining({ search: 'море' })
  );

  await user.click(screen.getByRole('button', { name: 'Сбросить фильтры' }));
  await screen.findByText('Атлас');

  await act(async () => {
    finishSearch?.([]);
  });

  expect(screen.getByText('Атлас')).toBeInTheDocument();
});

test('ошибка загрузки жанров видна рядом с недоступным фильтром', async () => {
  mockedGetGenres.mockRejectedValueOnce(new Error('Network error'));
  renderBooks();

  expect(await screen.findByRole('alert')).toHaveTextContent(
    'Не удалось загрузить жанры'
  );
  expect(screen.getByRole('group', { name: 'Жанры' })).toBeDisabled();
  expect(screen.getByRole('button', { name: 'Найти' })).toBeEnabled();
});