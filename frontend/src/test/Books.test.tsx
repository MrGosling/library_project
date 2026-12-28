import { act, render, screen, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter } from 'react-router-dom';
import { beforeEach, expect, test, vi } from 'vitest';

import { AuthContext } from '../context/AuthContext';
import { makeUser } from './authFixture';
import { NotificationProvider } from '../context/NotificationContext';
import Books from '../pages/Books';
import { getBooksPage } from '../services/books';
import { getAuthors, getCategories, getGenres } from '../services/catalog';
import type { Book, Page, BookListParams } from '../types';

vi.mock('../services/books');
vi.mock('../services/catalog');

const mockedGetBooks = vi.mocked(getBooksPage);
const mockedGetAuthors = vi.mocked(getAuthors);
const mockedGetCategories = vi.mocked(getCategories);
const mockedGetGenres = vi.mocked(getGenres);

function renderBooks(isAuthenticated = false) {
    render(
        <MemoryRouter>
            <AuthContext.Provider
                value={{
                    token: isAuthenticated ? 'jwt' : null,
                    user: isAuthenticated ? makeUser('admin') : null,
                    isLoading: false,
                    isAuthenticated,
                    login: vi.fn(),
                    register: vi.fn(),
                    logout: vi.fn(),
                }}
            >
                <NotificationProvider>
                    <Books />
                </NotificationProvider>
            </AuthContext.Provider>
        </MemoryRouter>
    );
}

function makePage(items: Book[]): Page<Book> {
    return {
        items,
        total: items.length,
        page: 1,
        per_page: 12,
        total_pages: items.length ? 1 : 0,
    };
}

beforeEach(() => {
    mockedGetBooks.mockResolvedValue(makePage([]));
    mockedGetAuthors.mockResolvedValue([]);
    mockedGetCategories.mockResolvedValue([]);
    mockedGetGenres.mockResolvedValue([]);
});

test('после сброса запоздавший ответ поиска не меняет каталог', async () => {
    const user = userEvent.setup();
    let finishSearch:
        | ((value: Page<Book>) => void)
        | undefined;

    const search = new Promise<Page<Book>>((resolve) => {
        finishSearch = resolve;
    });

    mockedGetBooks.mockImplementation(
        (params?: BookListParams) =>
            params?.search
                ? search
                : Promise.resolve(
                    makePage([
                        {
                            id: 1,
                            title: 'Атлас',
                            pub_year: 2020,
                            author_id: 1,
                        },
                    ])
                )
    );

    renderBooks();

    await screen.findByText('Атлас');
    await user.type(screen.getByPlaceholderText(/Поиск по названию/), 'море');
    await user.click(screen.getByRole('button', { name: 'Найти' }));

    expect(mockedGetBooks).toHaveBeenLastCalledWith(
        expect.objectContaining({ search: 'море' })
    );

    await user.click(screen.getByRole('button', { name: 'Сбросить' }));
    await screen.findByText('Атлас');

    await act(async () => {
        finishSearch?.(makePage([]));
    });

    expect(screen.getByText('Атлас')).toBeInTheDocument();
});

test('ошибка загрузки жанров видна рядом с недоступным фильтром', async () => {
    mockedGetGenres.mockRejectedValueOnce(new Error('Network error'));
    renderBooks();

    expect(await screen.findByRole('alert')).toHaveTextContent(
        'Не удалось загрузить жанры'
    );
    expect(screen.getByRole('combobox', { name: 'Жанр' })).toBeDisabled();
    expect(screen.getByRole('button', { name: 'Найти' })).toBeEnabled();
});

test('таблица каталога сортируется по году издания и показывает действия', async () => {
    const user = userEvent.setup();
    const books = [
        { id: 1, title: 'Война и мир', pub_year: 1869, author_id: 1 },
        { id: 2, title: 'Анна Каренина', pub_year: 1878, author_id: 1 },
        { id: 3, title: 'Преступление и наказание', pub_year: 1866, author_id: 2 },
    ];
    mockedGetAuthors.mockResolvedValue([
        { id: 1, full_name: 'Толстой' },
        { id: 2, full_name: 'Достоевский' },
    ]);
    mockedGetBooks.mockResolvedValue(makePage(books));
    renderBooks(true);

    await screen.findByText('Война и мир');
    await user.click(screen.getByRole('button', { name: 'Таблица' }));

    mockedGetBooks.mockResolvedValue(makePage([books[2], books[0], books[1]]));
    await user.click(screen.getByRole('button', { name: 'Год издания ↕' }));

    const table = await screen.findByRole('table');
    expect(mockedGetBooks).toHaveBeenLastCalledWith(
        expect.objectContaining({ page: 1, sort_by: 'pub_year', sort_order: 'asc' })
    );
    expect(within(table).getByRole('columnheader', { name: 'Год издания ↑' }))
        .toHaveAttribute('aria-sort', 'ascending');
    const rows = within(table).getAllByRole('row').slice(1);
    expect(rows.map((row) => within(row).getAllByRole('cell')[0].textContent))
        .toEqual(['3', '1', '2']);
    expect(rows[0]).toHaveTextContent('Достоевский');
    expect(within(rows[0]).getByRole('link', { name: 'Редактировать' }))
        .toHaveAttribute('href', '/books/3/edit');
    expect(within(rows[0]).getByRole('button', { name: 'Удалить' })).toBeEnabled();

    mockedGetBooks.mockResolvedValue(makePage([books[1], books[0], books[2]]));
    await user.click(within(table).getByRole('button', { name: 'Год издания ↑' }));

    expect(mockedGetBooks).toHaveBeenLastCalledWith(
        expect.objectContaining({ page: 1, sort_by: 'pub_year', sort_order: 'desc' })
    );
    const descending = await screen.findByRole('columnheader', { name: 'Год издания ↓' });
    expect(descending).toHaveAttribute('aria-sort', 'descending');
});
