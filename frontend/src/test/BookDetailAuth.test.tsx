import { expect, test, vi } from 'vitest';
import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter, Route, Routes } from 'react-router-dom';

import { AuthContext } from '../context/AuthContext';
import { NotificationProvider } from '../context/NotificationContext';
import BookDetail from '../pages/BookDetail';
import { getBook } from '../services/books';
import { getAuthor } from '../services/catalog';
import { addFavorite } from '../services/favorites';
import { createReview, getReviews } from '../services/reviews';
import { makeUser } from './authFixture';

vi.mock('../services/books');
vi.mock('../services/catalog');
vi.mock('../services/favorites');
vi.mock('../services/reviews');

test('читатель отправляет отзывы и избранное без user_id и не видит админ-действия', async () => {
  vi.mocked(getBook).mockResolvedValue({ id: 1, title: 'Атлас', pub_year: 2020, author_id: 1 });
  vi.mocked(getAuthor).mockResolvedValue({ id: 1, full_name: 'Автор' });
  vi.mocked(getReviews).mockResolvedValue([]);
  vi.mocked(addFavorite).mockResolvedValue({ id: 1, user_id: 1, book_id: 1, is_read: false, status: 'want' });
  vi.mocked(createReview).mockResolvedValue({ id: 1, user_id: 1, book_id: 1, rating: 5, text: null });

  render(
    <MemoryRouter initialEntries={['/books/1']}>
      <AuthContext.Provider value={{
        token: 'jwt', user: makeUser(), isAuthenticated: true, isLoading: false,
        login: vi.fn(), register: vi.fn(), logout: vi.fn(),
      }}>
        <NotificationProvider>
          <Routes><Route path="/books/:id" element={<BookDetail />} /></Routes>
        </NotificationProvider>
      </AuthContext.Provider>
    </MemoryRouter>
  );

  await screen.findByRole('heading', { name: 'Атлас' });
  expect(screen.queryByRole('link', { name: 'Редактировать' })).not.toBeInTheDocument();
  expect(screen.queryByRole('button', { name: 'Удалить' })).not.toBeInTheDocument();

  await userEvent.click(screen.getByRole('button', { name: /В избранное/ }));
  expect(addFavorite).toHaveBeenCalledWith({ book_id: 1, is_read: false });
  await userEvent.click(screen.getByRole('button', { name: 'Отправить' }));
  expect(createReview).toHaveBeenCalledWith({ book_id: 1, rating: 5, text: null });
});
