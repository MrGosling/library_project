import { beforeEach, expect, test, vi } from 'vitest';
import { render, screen, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter } from 'react-router-dom';

import Favorites from '../pages/Favorites';
import { getBook } from '../services/books';
import {
  changeFavoriteStatus,
  downloadInvoice,
  getFavoriteHistory,
  getFavorites,
} from '../services/favorites';
import type { Favorite, ReadingHistoryEntry } from '../types';

vi.mock('../services/books');
vi.mock('../services/favorites');

const READ: Favorite = { id: 7, user_id: 1, book_id: 1, is_read: true, status: 'read' };
const WANT: Favorite = { id: 8, user_id: 1, book_id: 2, is_read: false, status: 'want' };

const HISTORY: ReadingHistoryEntry[] = [
  {
    id: 31, favorite_id: 7, user_id: 1, book_id: 1,
    from_status: 'want', to_status: 'read', changed_at: '2026-03-15T10:00:00Z',
  },
  {
    id: 32, favorite_id: 7, user_id: 1, book_id: 1,
    from_status: 'read', to_status: 'reading', changed_at: '2026-04-01T10:00:00Z',
  },
  {
    id: 33, favorite_id: 7, user_id: 1, book_id: 1,
    from_status: 'reading', to_status: 'read', changed_at: '2026-05-20T10:00:00Z',
  },
];

beforeEach(() => {
  vi.resetAllMocks();
  vi.mocked(getFavorites).mockResolvedValue([READ, WANT]);
  vi.mocked(getBook).mockImplementation(async (id) => ({
    id: Number(id),
    title: id === 1 ? '1984' : 'Мастер и Маргарита',
    pub_year: 1949,
    author_id: 1,
  }));
  vi.mocked(getFavoriteHistory).mockResolvedValue(HISTORY);
});

function renderPage() {
  render(
    <MemoryRouter>
      <Favorites />
    </MemoryRouter>
  );
}

async function row(title: string) {
  const link = await screen.findByRole('link', { name: title });
  return within(link.closest('li') as HTMLElement);
}

async function openStatusMenu(scope: ReturnType<typeof within>) {
  await userEvent.click(scope.getByRole('button', { name: 'Изменить статус' }));
  return scope.getByRole('listbox', { name: 'Изменить статус' });
}

function optionLabels(list: HTMLElement): string[] {
  return within(list)
    .getAllByRole('option')
    .map((option) => option.textContent ?? '');
}

test('список статуса содержит только разрешённые переходы', async () => {
  renderPage();

  const read = await row('1984');
  const want = await row('Мастер и Маргарита');

  expect(read.getByText('Прочитано')).toBeInTheDocument();
  expect(optionLabels(await openStatusMenu(read))).toEqual(['Читаю']);
  expect(optionLabels(await openStatusMenu(want))).toEqual([
    'Читаю',
    'Прочитано',
    'Брошено',
  ]);
});

test('смена статуса вызывает сервис и обновляет бейдж', async () => {
  vi.mocked(changeFavoriteStatus).mockResolvedValue({ ...WANT, status: 'reading' });
  renderPage();

  const want = await row('Мастер и Маргарита');
  const list = await openStatusMenu(want);
  await userEvent.click(within(list).getByRole('option', { name: 'Читаю' }));

  expect(changeFavoriteStatus).toHaveBeenCalledWith(8, 'reading');
  expect(await want.findByText('Читаю', { selector: '.badge' })).toBeInTheDocument();
});

test('история раскрывается и показывает PDF только у событий «прочитано»', async () => {
  renderPage();

  const read = await row('1984');
  await userEvent.click(read.getByRole('button', { name: 'История' }));

  expect(getFavoriteHistory).toHaveBeenCalledWith(7);
  expect(await read.findByText(/15\.03\.2026/)).toBeInTheDocument();
  expect(read.getByText(/01\.04\.2026/)).toBeInTheDocument();
  expect(
    read.getAllByRole('button', { name: 'Скачать запись дневника (PDF)' })
  ).toHaveLength(2);
});

test('кнопка PDF передаёт номер записи истории', async () => {
  vi.mocked(downloadInvoice).mockResolvedValue();
  renderPage();

  const read = await row('1984');
  await userEvent.click(read.getByRole('button', { name: 'История' }));
  const buttons = await read.findAllByRole('button', {
    name: 'Скачать запись дневника (PDF)',
  });
  await userEvent.click(buttons[1]);

  expect(downloadInvoice).toHaveBeenCalledWith(33);
});

test('после смены статуса открытая история перезагружается', async () => {
  vi.mocked(changeFavoriteStatus).mockResolvedValue({ ...READ, status: 'reading', is_read: false });
  renderPage();

  const read = await row('1984');
  await userEvent.click(read.getByRole('button', { name: 'История' }));
  await read.findByText(/15\.03\.2026/);
  const list = await openStatusMenu(read);
  await userEvent.click(within(list).getByRole('option', { name: 'Читаю' }));

  expect(getFavoriteHistory).toHaveBeenCalledTimes(2);
});

test('кнопка «История» показывает состояние раскрытия', async () => {
  renderPage();

  const read = await row('1984');
  const toggle = read.getByRole('button', { name: 'История' });
  expect(toggle).toHaveAttribute('aria-expanded', 'false');

  await userEvent.click(toggle);
  expect(toggle).toHaveAttribute('aria-expanded', 'true');
  expect(toggle).toHaveClass('history-toggle--open');

  await userEvent.click(toggle);
  expect(toggle).toHaveAttribute('aria-expanded', 'false');
  expect(read.queryByText(/15\.03\.2026/)).toBeNull();
});

test('меню статуса управляется с клавиатуры и закрывается по Escape', async () => {
  vi.mocked(changeFavoriteStatus).mockResolvedValue({ ...WANT, status: 'read', is_read: true });
  renderPage();

  const want = await row('Мастер и Маргарита');
  const button = want.getByRole('button', { name: 'Изменить статус' });
  button.focus();

  await userEvent.keyboard('{ArrowDown}');
  expect(want.getByRole('listbox')).toBeInTheDocument();
  await userEvent.keyboard('{Escape}');
  expect(want.queryByRole('listbox')).toBeNull();
  expect(button).toHaveFocus();

  await userEvent.keyboard('{ArrowDown}{ArrowDown}{Enter}');
  expect(changeFavoriteStatus).toHaveBeenCalledWith(8, 'read');
  expect(want.queryByRole('listbox')).toBeNull();
});

test('меню статуса закрывается по клику вне него', async () => {
  renderPage();

  const want = await row('Мастер и Маргарита');
  await openStatusMenu(want);
  await userEvent.click(document.body);

  expect(want.queryByRole('listbox')).toBeNull();
  expect(changeFavoriteStatus).not.toHaveBeenCalled();
});
