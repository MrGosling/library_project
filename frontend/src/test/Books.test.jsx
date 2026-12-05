import { act, render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter } from 'react-router-dom';
import { beforeEach, expect, test, vi } from 'vitest';

import { AuthContext } from '../context/AuthContext.jsx';
import Books from '../pages/Books.jsx';
import { getBooks } from '../services/books.js';
import { getAuthors, getCategories, getGenres } from '../services/catalog.js';

vi.mock('../services/books.js');
vi.mock('../services/catalog.js');

function renderBooks() {
  render(
    <MemoryRouter>
      <AuthContext.Provider value={{ isAuthenticated: false }}>
        <Books />
      </AuthContext.Provider>
    </MemoryRouter>
  );
}

beforeEach(() => {
  getBooks.mockResolvedValue([]);
  getAuthors.mockResolvedValue([]);
  getCategories.mockResolvedValue([]);
  getGenres.mockResolvedValue([]);
});

test('после сброса запоздавший ответ поиска не меняет каталог', async () => {
  const user = userEvent.setup();
  let finishSearch;
  const search = new Promise((resolve) => {
    finishSearch = resolve;
  });
  getBooks.mockImplementation(({ search: term }) =>
    term ? search : Promise.resolve([{ id: 1, title: 'Атлас' }])
  );
  renderBooks();
  await screen.findByText('Атлас');
  await user.type(screen.getByPlaceholderText(/Поиск по названию/), 'море');
  await user.click(screen.getByRole('button', { name: 'Найти' }));
  expect(getBooks).toHaveBeenLastCalledWith(
    expect.objectContaining({ search: 'море' })
  );
  await user.click(screen.getByRole('button', { name: 'Сбросить' }));
  await screen.findByText('Атлас');
  await act(async () => {
    finishSearch([]);
  });
  expect(screen.getByText('Атлас')).toBeInTheDocument();
});

test('ошибка загрузки жанров видна рядом с недоступным фильтром', async () => {
  getGenres.mockRejectedValueOnce(new Error('Network error'));
  renderBooks();
  expect(await screen.findByRole('alert')).toHaveTextContent(
    'Не удалось загрузить жанры'
  );
  expect(screen.getByRole('combobox', { name: 'Жанр' })).toBeDisabled();
  expect(screen.getByRole('button', { name: 'Найти' })).toBeEnabled();
});
