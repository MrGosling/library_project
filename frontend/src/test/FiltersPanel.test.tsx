import { fireEvent, render, screen } from '@testing-library/react';
import { expect, test, vi } from 'vitest';

import FiltersPanel from '../components/FiltersPanel';

test('позволяет выбрать несколько жанров и убрать активный фильтр chip-кнопкой', () => {
  const onCheckboxChange = vi.fn();
  const onRemoveChip = vi.fn();

  render(
    <FiltersPanel
      title="Фильтры книг"
      searchValue=""
      searchPlaceholder="Поиск"
      checkboxGroups={[
        {
          name: 'genre_ids',
          label: 'Жанры',
          values: ['1'],
          options: [
            { value: '1', label: 'Фантастика' },
            { value: '2', label: 'Детектив' },
          ],
        },
      ]}
      chips={[{ id: 'search', label: 'Поиск: роман' }]}
      onSearchChange={vi.fn()}
      onFieldChange={vi.fn()}
      onCheckboxChange={onCheckboxChange}
      onRemoveChip={onRemoveChip}
      onApply={vi.fn()}
      onReset={vi.fn()}
      onShare={vi.fn()}
    />
  );

  expect(screen.getByRole('checkbox', { name: 'Фантастика' })).toBeChecked();
  fireEvent.click(screen.getByRole('checkbox', { name: 'Детектив' }));
  expect(onCheckboxChange).toHaveBeenCalledWith('genre_ids', '2', true);

  fireEvent.click(
    screen.getByRole('button', { name: 'Убрать фильтр: Поиск: роман' })
  );
  expect(onRemoveChip).toHaveBeenCalledWith('search');
});
