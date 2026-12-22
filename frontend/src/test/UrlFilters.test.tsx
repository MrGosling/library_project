import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { MemoryRouter, useLocation } from 'react-router-dom';
import { expect, test } from 'vitest';

import { useUrlFilters } from '../hooks/useUrlFilters';

const DEFAULTS = {
  search: '',
  genre_ids: [] as string[],
  pub_year_from: '',
};

function FilterProbe() {
  const { filters, patchFilters } = useUrlFilters(DEFAULTS);
  const location = useLocation();

  return (
    <div>
      <span data-testid="search-value">{filters.search}</span>
      <span data-testid="genres-value">{filters.genre_ids.join(',')}</span>
      <span data-testid="query-value">{location.search}</span>
      <button
        type="button"
        onClick={() => patchFilters({ search: 'Толстой' })}
      >
        Установить поиск
      </button>
    </div>
  );
}

test('инициализирует фильтры из URL и сохраняет изменения в query-параметрах', async () => {
  render(
    <MemoryRouter
      initialEntries={[
        '/books?search=Роман&genre_ids=1&genre_ids=2&pub_year_from=1990',
      ]}
    >
      <FilterProbe />
    </MemoryRouter>
  );

  expect(screen.getByTestId('search-value')).toHaveTextContent('Роман');
  expect(screen.getByTestId('genres-value')).toHaveTextContent('1,2');

  fireEvent.click(screen.getByRole('button', { name: 'Установить поиск' }));

  await waitFor(() => {
    const query = new URLSearchParams(screen.getByTestId('query-value').textContent ?? '');
    expect(query.get('search')).toBe('Толстой');
    expect(query.getAll('genre_ids')).toEqual(['1', '2']);
    expect(query.get('pub_year_from')).toBe('1990');
  });
});
