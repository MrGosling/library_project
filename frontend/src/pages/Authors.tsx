import { useEffect, useMemo, useState } from 'react';

import FiltersPanel, { type ActiveFilterChip } from '../components/FiltersPanel';
import Loader from '../components/Loader';
import Message from '../components/Message';
import { useDebouncedValue } from '../hooks/useDebouncedValue';
import { useUrlFilters } from '../hooks/useUrlFilters';
import { getBooks } from '../services/books';
import { getAuthorsPage } from '../services/catalog';
import { getErrorMessage } from '../utils/error';
import type { Author, Book, ListParams, Page } from '../types';

interface AuthorFilters {
  search: string;
  book_id: string;
  birth_year_from: string;
  birth_year_to: string;
  sort_by: string;
  sort_order: string;
}

const DEFAULT_FILTERS: AuthorFilters = {
  search: '',
  book_id: '',
  birth_year_from: '',
  birth_year_to: '',
  sort_by: 'full_name',
  sort_order: 'asc',
};

const PAGE_SIZE = 10;

const EMPTY_PAGE: Page<Author> = {
  items: [],
  total: 0,
  page: 1,
  per_page: PAGE_SIZE,
  total_pages: 0,
};

function Authors() {
  const { filters, patchFilters, resetFilters } = useUrlFilters(DEFAULT_FILTERS);
  const debouncedSearch = useDebouncedValue(filters.search, 500);
  const [searchImmediately, setSearchImmediately] = useState(false);
  const [authorsPage, setAuthorsPage] = useState<Page<Author>>(EMPTY_PAGE);
  const [books, setBooks] = useState<Book[]>([]);
  const [page, setPage] = useState(1);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [shareMessage, setShareMessage] = useState('');

  const requestParams = useMemo(() => {
    const params: ListParams = {
      page,
      per_page: PAGE_SIZE,
      sort_by: filters.sort_by,
      sort_order: filters.sort_order,
    };
    const search = (searchImmediately ? filters.search : debouncedSearch).trim();

    if (search) params.search = search;
    if (filters.book_id) params.book_id = Number(filters.book_id);
    if (filters.birth_year_from) {
      params.birth_year_from = Number(filters.birth_year_from);
    }
    if (filters.birth_year_to) {
      params.birth_year_to = Number(filters.birth_year_to);
    }

    return params;
  }, [page, filters, debouncedSearch, searchImmediately]);

  const requestKey = JSON.stringify(requestParams);

  useEffect(() => {
    let active = true;

    if (
      filters.birth_year_from &&
      filters.birth_year_to &&
      Number(filters.birth_year_from) > Number(filters.birth_year_to)
    ) {
      setError('Начальный год рождения не может быть больше конечного');
      setAuthorsPage(EMPTY_PAGE);
      setLoading(false);
      return () => {
        active = false;
      };
    }

    setLoading(true);
    setError('');

    getAuthorsPage(JSON.parse(requestKey) as ListParams)
      .then((data) => {
        if (active) setAuthorsPage(data);
      })
      .catch((err: unknown) => {
        if (active) {
          setError(getErrorMessage(err, 'Не удалось загрузить авторов'));
          setAuthorsPage(EMPTY_PAGE);
        }
      })
      .finally(() => {
        if (active) setLoading(false);
      });

    return () => {
      active = false;
    };
  }, [requestKey, filters.birth_year_from, filters.birth_year_to]);

  useEffect(() => {
    let active = true;

    getBooks({ limit: 100 })
      .then((data) => {
        if (active) setBooks(data);
      })
      .catch(() => {
        if (active) setBooks([]);
      });

    return () => {
      active = false;
    };
  }, []);

  const handleFieldChange = (name: string, value: string) => {
    patchFilters({ [name]: value } as Partial<AuthorFilters>);
    setPage(1);
    setError('');
  };

  const handleSearchChange = (value: string) => {
    setSearchImmediately(false);
    patchFilters({ search: value });
    setPage(1);
  };

  const handleApply = () => {
    setSearchImmediately(true);
    setPage(1);
  };

  const handleReset = () => {
    resetFilters();
    setSearchImmediately(false);
    setPage(1);
    setError('');
    setShareMessage('');
  };

  const handleShare = async () => {
    try {
      await navigator.clipboard.writeText(window.location.href);
      setShareMessage('Ссылка с фильтрами скопирована.');
    } catch {
      setShareMessage(
        'Не удалось скопировать ссылку. Скопируйте адрес из строки браузера.'
      );
    }
  };

  const removeChip = (id: string) => {
    if (
      id === 'search' ||
      id === 'book_id' ||
      id === 'birth_year_from' ||
      id === 'birth_year_to'
    ) {
      patchFilters({ [id]: '' } as Partial<AuthorFilters>);
      setSearchImmediately(false);
      setPage(1);
    }
  };

  const selectedBook = books.find(
    (book) => String(book.id) === filters.book_id
  );
  const chips: ActiveFilterChip[] = [];

  if (filters.search) {
    chips.push({ id: 'search', label: 'Поиск: ' + filters.search });
  }
  if (selectedBook) {
    chips.push({ id: 'book_id', label: 'Книга: ' + selectedBook.title });
  }
  if (filters.birth_year_from) {
    chips.push({
      id: 'birth_year_from',
      label: 'Год рождения от: ' + filters.birth_year_from,
    });
  }
  if (filters.birth_year_to) {
    chips.push({
      id: 'birth_year_to',
      label: 'Год рождения до: ' + filters.birth_year_to,
    });
  }

  const toggleSort = (field: 'full_name' | 'birth_year') => {
    const sortOrder =
      filters.sort_by === field && filters.sort_order === 'asc' ? 'desc' : 'asc';
    patchFilters({ sort_by: field, sort_order: sortOrder });
    setPage(1);
  };

  const sortIndicator = (field: string) =>
    filters.sort_by === field
      ? filters.sort_order === 'asc'
        ? ' ↑'
        : ' ↓'
      : '';

  return (
    <div className="authors-page">
      <div className="page-head">
        <h1>Авторы</h1>
      </div>

      <FiltersPanel
        title="Фильтры авторов"
        searchValue={filters.search}
        searchPlaceholder="Поиск по имени или биографии..."
        selects={[
          {
            name: 'book_id',
            label: 'Книга',
            value: filters.book_id,
            options: [
              { value: '', label: 'Все книги' },
              ...books.map((book) => ({
                value: String(book.id),
                label: book.title,
              })),
            ],
          },
        ]}
        numericRanges={[
          {
            fromName: 'birth_year_from',
            toName: 'birth_year_to',
            label: 'Год рождения',
            fromValue: filters.birth_year_from,
            toValue: filters.birth_year_to,
            fromPlaceholder: 'От года',
            toPlaceholder: 'До года',
          },
        ]}
        chips={chips}
        shareMessage={shareMessage}
        onSearchChange={handleSearchChange}
        onFieldChange={handleFieldChange}
        onCheckboxChange={() => undefined}
        onRemoveChip={removeChip}
        onApply={handleApply}
        onReset={handleReset}
        onShare={handleShare}
      />

      <Message type="error">{error}</Message>

      {loading ? (
        <Loader />
      ) : authorsPage.items.length === 0 ? (
        <p className="empty">Авторы не найдены.</p>
      ) : (
        <>
          <div className="table-wrap">
            <table className="catalog-table">
              <thead>
                <tr>
                  <th scope="col">
                    <button type="button" onClick={() => toggleSort('full_name')}>
                      Автор{sortIndicator('full_name')}
                    </button>
                  </th>
                  <th scope="col">
                    <button type="button" onClick={() => toggleSort('birth_year')}>
                      Год рождения{sortIndicator('birth_year')}
                    </button>
                  </th>
                  <th scope="col">Биография</th>
                </tr>
              </thead>
              <tbody>
                {authorsPage.items.map((author) => (
                  <tr key={author.id}>
                    <td>{author.full_name}</td>
                    <td>{author.birth_year ?? '—'}</td>
                    <td>{author.bio || '—'}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          <div className="pagination">
            <button
              type="button"
              className="btn btn--ghost"
              disabled={page <= 1 || loading}
              onClick={() => setPage((current) => Math.max(1, current - 1))}
            >
              ← Назад
            </button>
            <span>
              Страница {authorsPage.page} из {Math.max(authorsPage.total_pages, 1)}
              {' · '}Всего авторов: {authorsPage.total}
            </span>
            <button
              type="button"
              className="btn btn--ghost"
              disabled={page >= authorsPage.total_pages || loading}
              onClick={() => setPage((current) => current + 1)}
            >
              Вперёд →
            </button>
          </div>
        </>
      )}
    </div>
  );
}

export default Authors;
