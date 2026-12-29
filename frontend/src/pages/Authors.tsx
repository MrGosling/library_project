import { useEffect, useMemo, useState } from 'react';
import type { FormEvent } from 'react';
import { Link, useSearchParams } from 'react-router-dom';
import Table from '../components/ui/Table';
import Button from '../components/ui/Button';
import Loader from '../components/Loader';
import Message from '../components/Message';
import { FiltersPanel } from '../components/FiltersPanel';
import {
  ActiveFiltersChips,
  type FilterChip,
} from '../components/ActiveFiltersChips';
import { useDebounce } from '../hooks/useDebounce';
import { useAuth } from '../context/AuthContext';
import { useNotification } from '../context/NotificationContext';
import { getAuthorsPage, deleteAuthor } from '../services/catalog';
import { getErrorMessage } from '../utils/error';
import type { Author, AuthorListParams, Page, SortOrder } from '../types';

const PAGE_SIZE = 10;

interface Filters {
  search: string;
  birth_year_from: string;
  birth_year_to: string;
  sort_by: NonNullable<AuthorListParams['sort_by']>;
  sort_order: SortOrder;
}

const DEFAULT_FILTERS: Filters = {
  search: '',
  birth_year_from: '',
  birth_year_to: '',
  sort_by: 'full_name',
  sort_order: 'asc',
};

function parseFiltersFromParams(params: URLSearchParams): Filters {
  const sortByRaw = params.get('sort_by');
  const sort_by: Filters['sort_by'] =
    sortByRaw === 'birth_year' || sortByRaw === 'id'
      ? sortByRaw
      : 'full_name';

  return {
    search: params.get('search') ?? '',
    birth_year_from: params.get('birth_year_from') ?? '',
    birth_year_to: params.get('birth_year_to') ?? '',
    sort_by,
    sort_order: params.get('sort_order') === 'desc' ? 'desc' : 'asc',
  };
}

function Authors() {
  const { user } = useAuth();
  const isAdmin = user?.role === 'admin';
  const { notify } = useNotification();
  const [searchParams, setSearchParams] = useSearchParams();

  const appliedFilters = useMemo(
    () => parseFiltersFromParams(searchParams),
    [searchParams]
  );

  const [filters, setFilters] = useState<Filters>(() =>
    parseFiltersFromParams(searchParams)
  );
  const [searchInput, setSearchInput] = useState(appliedFilters.search);

  const [data, setData] = useState<Page<Author> | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [page, setPage] = useState(1);
  const [deletingId, setDeletingId] = useState<number | null>(null);
  const [refreshVersion, setRefreshVersion] = useState(0);

  const debouncedSearch = useDebounce(searchInput, 500);

  const updateParams = (patch: Partial<Filters>) => {
    const next: Filters = { ...appliedFilters, ...patch };
    const params = new URLSearchParams();

    if (next.search) params.set('search', next.search);
    if (next.birth_year_from) params.set('birth_year_from', next.birth_year_from);
    if (next.birth_year_to) params.set('birth_year_to', next.birth_year_to);
    params.set('sort_by', next.sort_by);
    params.set('sort_order', next.sort_order);

    setSearchParams(params, { replace: true });
    setPage(1);
  };

  useEffect(() => {
    if (debouncedSearch !== appliedFilters.search) {
      updateParams({
        ...filters,
        search: debouncedSearch,
      });
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [debouncedSearch]);

  useEffect(() => {
    setFilters(appliedFilters);
    setSearchInput(appliedFilters.search);
  }, [appliedFilters]);

  useEffect(() => {
    let active = true;
    setLoading(true);
    setError('');

    const params: AuthorListParams = {
      page,
      per_page: PAGE_SIZE,
      sort_by: appliedFilters.sort_by,
      sort_order: appliedFilters.sort_order,
      search: appliedFilters.search.trim() || undefined,
      birth_year_from: appliedFilters.birth_year_from
        ? Number(appliedFilters.birth_year_from)
        : undefined,
      birth_year_to: appliedFilters.birth_year_to
        ? Number(appliedFilters.birth_year_to)
        : undefined,
    };

    getAuthorsPage(params)
      .then((result) => {
        if (!active) return;
        if (page > Math.max(1, result.total_pages)) {
          setPage(Math.max(1, result.total_pages));
          return;
        }
        setData(result);
      })
      .catch((err) => {
        if (!active) return;
        setData(null);
        const message = getErrorMessage(err, 'Не удалось загрузить авторов');
        setError(message);
        notify(message, 'error');
      })
      .finally(() => {
        if (active) setLoading(false);
      });

    return () => {
      active = false;
    };
  }, [page, appliedFilters, refreshVersion, notify]);

  const handleFilterSubmit = (event: FormEvent) => {
    event.preventDefault();
    const { birth_year_from, birth_year_to } = filters;
    if (
      birth_year_from &&
      birth_year_to &&
      Number(birth_year_from) > Number(birth_year_to)
    ) {
      setError('Начальный год не может быть больше конечного');
      return;
    }
    setError('');
    setPage(1);
    updateParams({
      search: searchInput.trim(),
      birth_year_from: filters.birth_year_from,
      birth_year_to: filters.birth_year_to,
      sort_by: filters.sort_by,
      sort_order: filters.sort_order,
    });
  };

  const resetFilters = () => {
    setSearchParams(new URLSearchParams(), { replace: true });
    setFilters(DEFAULT_FILTERS);
    setSearchInput('');
    setPage(1);
    setError('');
  };

  const chips: FilterChip[] = useMemo(() => {
    const result: FilterChip[] = [];

    if (appliedFilters.search) {
      result.push({
        key: 'search',
        label: `Поиск: ${appliedFilters.search}`,
        onRemove: () => {
          setSearchInput('');
          updateParams({ search: '' });
        },
      });
    }

    if (appliedFilters.birth_year_from || appliedFilters.birth_year_to) {
      result.push({
        key: 'years',
        label: `Год рождения: ${appliedFilters.birth_year_from || '…'} — ${
          appliedFilters.birth_year_to || '…'
        }`,
        onRemove: () =>
          updateParams({ birth_year_from: '', birth_year_to: '' }),
      });
    }

    return result;
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [appliedFilters]);

  const handleSort = (key: keyof Author) => {
    if (key !== 'id' && key !== 'full_name' && key !== 'birth_year') {
      return;
    }
    const order: SortOrder =
      appliedFilters.sort_by === key && appliedFilters.sort_order === 'asc'
        ? 'desc'
        : 'asc';
    updateParams({ sort_by: key, sort_order: order });
  };

  const handleDelete = async (author: Author) => {
    const confirmed = window.confirm(
      `Вы действительно хотите удалить автора «${author.full_name}»?`
    );
    if (!confirmed) return;

    setDeletingId(author.id);
    setError('');

    try {
      await deleteAuthor(author.id);
      notify(`Автор «${author.full_name}» успешно удалён`, 'success');
      if (data?.items.length === 1 && page > 1) {
        setPage((prev) => prev - 1);
      } else {
        setRefreshVersion((prev) => prev + 1);
      }
    } catch (err) {
      notify(getErrorMessage(err, 'Не удалось удалить автора'), 'error');
    } finally {
      setDeletingId(null);
    }
  };

  return (
    <div className="page">
      <h1>Авторы</h1>

      {isAdmin && <Link to="/authors/new">+ Добавить автора</Link>}

      <FiltersPanel onSubmit={handleFilterSubmit} onReset={resetFilters}>
        <input
          type="text"
          placeholder="Поиск по авторам..."
          value={searchInput}
          onChange={(e) => setSearchInput(e.target.value)}
        />

        <select
          value={filters.sort_by}
          onChange={(e) =>
            updateParams({
              sort_by: e.target.value as Filters['sort_by'],
            })
          }
        >
          <option value="full_name">По имени</option>
          <option value="birth_year">По году рождения</option>
          <option value="id">По ID</option>
        </select>

        <select
          value={filters.sort_order}
          onChange={(e) =>
            updateParams({ sort_order: e.target.value as SortOrder })
          }
        >
          <option value="asc">По возрастанию</option>
          <option value="desc">По убыванию</option>
        </select>

        <input
          type="number"
          placeholder="Год рождения от"
          value={filters.birth_year_from}
          onChange={(e) =>
            setFilters((prev) => ({
              ...prev,
              birth_year_from: e.target.value,
            }))
          }
        />

        <input
          type="number"
          placeholder="Год рождения до"
          value={filters.birth_year_to}
          onChange={(e) =>
            setFilters((prev) => ({
              ...prev,
              birth_year_to: e.target.value,
            }))
          }
        />
      </FiltersPanel>

      <ActiveFiltersChips chips={chips} />

      {error && <Message type="error">{error}</Message>}

      {loading ? (
        <Loader />
      ) : data ? (
        <>
          <p>Найдено авторов: {data.total}</p>

          {data.items.length === 0 ? (
            <p>Авторы не найдены.</p>
          ) : (
            <Table
              data={data.items}
              rowKey={(author) => author.id}
              sortBy={appliedFilters.sort_by}
              sortOrder={appliedFilters.sort_order}
              onSort={handleSort}
              columns={[
                { key: 'id', title: 'ID', sortable: true },
                { key: 'full_name', title: 'ФИО', sortable: true },
                {
                  key: 'birth_year',
                  title: 'Год рождения',
                  sortable: true,
                  render: (author) => author.birth_year ?? '—',
                },
                {
                  key: 'bio',
                  title: 'Биография',
                  render: (author) =>
                    author.bio
                      ? author.bio.length > 100
                        ? `${author.bio.slice(0, 100)}...`
                        : author.bio
                      : '—',
                },
              ]}
              renderActions={
                isAdmin
                  ? (author) => (
                      <>
                        <Link to={`/authors/${author.id}/edit`}>
                          Редактировать
                        </Link>
                        <Button
                          onClick={() => handleDelete(author)}
                          disabled={deletingId === author.id}
                        >
                          {deletingId === author.id
                            ? 'Удаление...'
                            : 'Удалить'}
                        </Button>
                      </>
                    )
                  : undefined
              }
            />
          )}
        </>
      ) : null}

      {data && (
        <div className="pagination">
          <Button
            disabled={page <= 1}
            onClick={() => setPage((prev) => prev - 1)}
          >
            ← Назад
          </Button>
          <span>
            Страница {page} из {Math.max(1, data.total_pages)}
          </span>
          <Button
            disabled={page >= data.total_pages || deletingId !== null}
            onClick={() => setPage((prev) => prev + 1)}
          >
            Вперёд →
          </Button>
        </div>
      )}
    </div>
  );
}

export default Authors;