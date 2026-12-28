import { beforeEach, describe, expect, it, vi } from 'vitest';
import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter } from 'react-router-dom';
import Books from '../pages/Books';
import { getBooksPage } from '../services/books';
import { getAuthors, getCategories, getGenres } from '../services/catalog';

vi.mock('../services/books', () => ({
  getBooksPage: vi.fn(),
  deleteBook: vi.fn(),
  createBook: vi.fn(),
  updateBook: vi.fn(),
}));

vi.mock('../services/catalog', () => ({
  getAuthors: vi.fn(),
  getCategories: vi.fn(),
  getGenres: vi.fn(),
  getAuthorsPage: vi.fn(),
  deleteAuthor: vi.fn(),
}));

vi.mock('../context/AuthContext', () => ({
  useAuth: () => ({ isAuthenticated: false, user: null }),
}));

vi.mock('../context/NotificationContext', () => ({
  useNotification: () => ({ notify: vi.fn() }),
}));

const booksPage = {
  items: [
    {
      id: 1,
      title: 'Атлас',
      pub_year: 2020,
      author_id: 1,
      description: 'Описание',
    },
  ],
  total: 1,
  page: 1,
  per_page: 12,
  total_pages: 1,
};

describe('Books genre filter', () => {
  beforeEach(() => {
    vi.clearAllMocks();
    vi.mocked(getBooksPage).mockResolvedValue(booksPage as never);
    vi.mocked(getAuthors).mockResolvedValue([
      { id: 1, full_name: 'Лев Толстой' },
    ] as never);
    vi.mocked(getCategories).mockResolvedValue([
      { id: 1, name: 'Классика' },
    ] as never);
    vi.mocked(getGenres).mockResolvedValue([
      { id: 10, name: 'Фантастика' },
      { id: 20, name: 'Детектив' },
    ] as never);
  });

  it('отправляет genre_id при выборе жанра в селекте', async () => {
    const user = userEvent.setup();

    render(
      <MemoryRouter>
        <Books />
      </MemoryRouter>
    );

    await screen.findByText('Атлас');

    const genreSelect = await screen.findByRole('combobox', { name: 'Жанр' });
    await user.selectOptions(genreSelect, '10');
    await user.click(screen.getByRole('button', { name: 'Найти' }));

    await waitFor(() => {
      expect(getBooksPage).toHaveBeenLastCalledWith(
        expect.objectContaining({
          genre_id: 10,
        })
      );
    });

    const calls = vi.mocked(getBooksPage).mock.calls;
    const lastArg = calls[calls.length - 1]?.[0] as
      | Record<string, unknown>
      | undefined;

    expect(lastArg).not.toHaveProperty('genre_ids');
  });

  it('при выборе другого жанра отправляет новый genre_id и не шлёт массив', async () => {
    const user = userEvent.setup();

    render(
      <MemoryRouter>
        <Books />
      </MemoryRouter>
    );

    await screen.findByText('Атлас');

    const genreSelect = await screen.findByRole('combobox', { name: 'Жанр' });
    await user.selectOptions(genreSelect, '10');
    await user.click(screen.getByRole('button', { name: 'Найти' }));

    await user.selectOptions(genreSelect, '20');
    await user.click(screen.getByRole('button', { name: 'Найти' }));

    await waitFor(() => {
      expect(getBooksPage).toHaveBeenLastCalledWith(
        expect.objectContaining({
          genre_id: 20,
        })
      );
    });

    const calls = vi.mocked(getBooksPage).mock.calls;
    const lastArg = calls[calls.length - 1]?.[0] as
      | Record<string, unknown>
      | undefined;

    expect(lastArg).not.toHaveProperty('genre_ids');
  });
});