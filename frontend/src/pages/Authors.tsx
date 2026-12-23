import { FormEvent, useEffect, useMemo, useState } from 'react';
import { useSearchParams } from 'react-router-dom';
import Loader from '../components/Loader';
import { FiltersPanel } from '../components/FiltersPanel';
import { ActiveFiltersChips, FilterChip } from '../components/ActiveFiltersChips';
import { useDebounce } from '../hooks/useDebounce';

type SortOrder = 'asc' | 'desc';
type AuthorSortBy = 'id' | 'full_name' | 'birth_year';

interface AuthorFilters {
  search: string;
  birth_year_from: string;
  birth_year_to: string;
  sort_by: AuthorSortBy;
  sort_order: SortOrder;
}

const DEFAULT_FILTERS: AuthorFilters = {
  search: '',
  birth_year_from: '',
  birth_year_to: '',
  sort_by: 'id',
  sort_order: 'asc',
};

const envBase = ((import.meta as any).env?.VITE_API_URL as string) || '';
const cleanBase = envBase.replace(/\/+$/, '');

function getAuthHeaders(): Record<string, string> {
  const headers: Record<string, string> = {
    'Content-Type': 'application/json',
  };
  const token =
    localStorage.getItem('token') ||
    localStorage.getItem('access_token') ||
    localStorage.getItem('auth_token');
  if (token) {
    headers.Authorization = `Bearer ${token}`;
  }
  return headers;
}

function buildUrls(path: string, query?: Record<string, any>): string[] {
  const search = new URLSearchParams();
  if (query) {
    Object.entries(query).forEach(([key, value]) => {
      if (value !== undefined && value !== null && value !== '') {
        search.append(key, String(value));
      }
    });
  }
  const qs = search.toString() ? `?${search.toString()}` : '';
  const normalizedPath = path.startsWith('/') ? path : `/${path}`;
  const urls: string[] = [];

  if (cleanBase) {
    urls.push(`${cleanBase}${normalizedPath}${qs}`);
    if (!cleanBase.endsWith('/api')) {
      urls.push(`${cleanBase}/api${normalizedPath}${qs}`);
    }
  }
  urls.push(`${normalizedPath}${qs}`);
  urls.push(`/api${normalizedPath}${qs}`);
  urls.push(`http://localhost:8000${normalizedPath}${qs}`);
  urls.push(`http://localhost:8000/api${normalizedPath}${qs}`);

  return Array.from(new Set(urls));
}

async function requestGet<T>(path: string, query?: Record<string, any>): Promise<T> {
  const urls = buildUrls(path, query);
  let lastError: unknown = null;

  for (const url of urls) {
    try {
      const response = await fetch(url, {
        method: 'GET',
        headers: getAuthHeaders(),
      });
      if (response.ok) {
        return (await response.json()) as T;
      }
      lastError = new Error(`HTTP ${response.status}`);
    } catch (error) {
      lastError = error;
    }
  }
  throw lastError instanceof Error ? lastError : new Error('Request failed');
}

function normalizeAuthorsPage(
  data: any,
  perPage = 10
): { items: any[]; pages: number } {
  const items: any[] = Array.isArray(data)
    ? data
    : Array.isArray(data?.items)
    ? data.items
    : Array.isArray(data?.results)
    ? data.results
    : Array.isArray(data?.data)
    ? data.data
    : [];

  const total =
    typeof data?.total === 'number'
      ? data.total
      : typeof data?.count === 'number'
      ? data.count
      : items.length;

  const pages =
    typeof data?.pages === 'number'
      ? data.pages
      : typeof data?.total_pages === 'number'
      ? data.total_pages
      : Math.max(1, Math.ceil(total / perPage));

  return { items, pages };
}

function parseFiltersFromParams(params: URLSearchParams): AuthorFilters {
  const sortByRaw = params.get('sort_by');
  const sortOrderRaw = params.get('sort_order');

  const sort_by: AuthorSortBy =
    sortByRaw === 'full_name' || sortByRaw === 'birth_year'
      ? sortByRaw
      : 'id';

  const sort_order: SortOrder = sortOrderRaw === 'desc' ? 'desc' : 'asc';

  return {
    search: params.get('search') ?? '',
    birth_year_from: params.get('birth_year_from') ?? '',
    birth_year_to: params.get('birth_year_to') ?? '',
    sort_by,
    sort_order,
  };
}

export default function Authors() {
  const [searchParams, setSearchParams] = useSearchParams();

  const appliedFilters = useMemo(
    () => parseFiltersFromParams(searchParams),
    [searchParams]
  );

  const [formFilters, setFormFilters] = useState<AuthorFilters>(() =>
    parseFiltersFromParams(searchParams)
  );
  const [searchInput, setSearchInput] = useState(appliedFilters.search);

  const [authors, setAuthors] = useState<any[]>([]);
  const [page, setPage] = useState(1);
  const [totalPages, setTotalPages] = useState(1);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const PAGE_SIZE = 10;
  const debouncedSearch = useDebounce(searchInput, 500);

  const updateParams = (patch: Partial<AuthorFilters>) => {
    const next: AuthorFilters = { ...appliedFilters, ...patch };
    const params = new URLSearchParams();

    if (next.search) params.set('search', next.search);
    if (next.birth_year_from) {
      params.set('birth_year_from', next.birth_year_from);
    }
    if (next.birth_year_to) {
      params.set('birth_year_to', next.birth_year_to);
    }
    if (next.sort_by) params.set('sort_by', next.sort_by);
    if (next.sort_order) params.set('sort_order', next.sort_order);

    setSearchParams(params, { replace: true });
    setPage(1);
  };

  useEffect(() => {
    if (debouncedSearch !== appliedFilters.search) {
      updateParams({ search: debouncedSearch });
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [debouncedSearch]);

  useEffect(() => {
    setFormFilters(appliedFilters);
    setSearchInput(appliedFilters.search);
  }, [appliedFilters]);

  useEffect(() => {
    let cancelled = false;

    async function load() {
      setLoading(true);
      setError(null);

      try {
        const raw = await requestGet<any>('/authors', {
          page,
          per_page: PAGE_SIZE,
          size: PAGE_SIZE,
          search: appliedFilters.search || undefined,
          birth_year_from: appliedFilters.birth_year_from
            ? Number(appliedFilters.birth_year_from)
            : undefined,
          birth_year_to: appliedFilters.birth_year_to
            ? Number(appliedFilters.birth_year_to)
            : undefined,
          sort_by: appliedFilters.sort_by,
          sort_order: appliedFilters.sort_order,
        });

        if (cancelled) return;

        const normalized = normalizeAuthorsPage(raw, PAGE_SIZE);
        setAuthors(normalized.items);
        setTotalPages(normalized.pages);
      } catch {
        if (!cancelled) setError('Не удалось загрузить авторов');
      } finally {
        if (!cancelled) setLoading(false);
      }
    }

    load();

    return () => {
      cancelled = true;
    };
  }, [appliedFilters, page]);

  const handleSubmit = (_e: FormEvent<HTMLFormElement>) => {
    updateParams({
      birth_year_from: formFilters.birth_year_from,
      birth_year_to: formFilters.birth_year_to,
      sort_by: formFilters.sort_by,
      sort_order: formFilters.sort_order,
    });
  };

  const handleReset = () => {
    setSearchParams(new URLSearchParams(), { replace: true });
    setFormFilters(DEFAULT_FILTERS);
    setSearchInput('');
    setPage(1);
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

    if (
      appliedFilters.sort_by !== 'id' ||
      appliedFilters.sort_order !== 'asc'
    ) {
      result.push({
        key: 'sort',
        label: `Сортировка: ${appliedFilters.sort_by} (${appliedFilters.sort_order})`,
        onRemove: () => updateParams({ sort_by: 'id', sort_order: 'asc' }),
      });
    }

    return result;
  }, [appliedFilters]);

  const handleSort = (field: AuthorSortBy) => {
    const nextOrder: SortOrder =
      appliedFilters.sort_by === field && appliedFilters.sort_order === 'asc'
        ? 'desc'
        : 'asc';
    updateParams({ sort_by: field, sort_order: nextOrder });
  };

  return (
    <div className="page">
      <h1>Авторы</h1>

      <FiltersPanel onSubmit={handleSubmit} onReset={handleReset}>
        <input
          type="text"
          placeholder="Поиск по авторам..."
          value={searchInput}
          onChange={(e) => setSearchInput(e.target.value)}
        />

        <select
          value={formFilters.sort_by}
          onChange={(e) => {
            const sort_by = e.target.value as AuthorSortBy;
            setFormFilters((p) => ({ ...p, sort_by }));
            updateParams({ sort_by });
          }}
        >
          <option value="id">По умолчанию</option>
          <option value="full_name">По имени</option>
          <option value="birth_year">По году рождения</option>
        </select>

        <select
          value={formFilters.sort_order}
          onChange={(e) => {
            const sort_order = e.target.value as SortOrder;
            setFormFilters((p) => ({ ...p, sort_order }));
            updateParams({ sort_order });
          }}
        >
          <option value="asc">По возрастанию</option>
          <option value="desc">По убыванию</option>
        </select>

        <input
          type="number"
          placeholder="Год рождения от"
          value={formFilters.birth_year_from}
          onChange={(e) => {
            const birth_year_from = e.target.value;
            setFormFilters((p) => ({ ...p, birth_year_from }));
            updateParams({ birth_year_from });
          }}
        />

        <input
          type="number"
          placeholder="Год рождения до"
          value={formFilters.birth_year_to}
          onChange={(e) => {
            const birth_year_to = e.target.value;
            setFormFilters((p) => ({ ...p, birth_year_to }));
            updateParams({ birth_year_to });
          }}
        />
      </FiltersPanel>

      <ActiveFiltersChips chips={chips} />

      {loading && <Loader />}

      {!loading && error && <div className="error">{error}</div>}

      {!loading && !error && authors.length === 0 && (
        <div className="empty-state">Авторы не найдены</div>
      )}

      {!loading && !error && authors.length > 0 && (
        <table className="table">
          <thead>
            <tr>
              <th onClick={() => handleSort('full_name')}>Имя</th>
              <th onClick={() => handleSort('birth_year')}>Год рождения</th>
            </tr>
          </thead>
          <tbody>
            {authors.map((a) => (
              <tr key={a.id}>
                <td>{a.full_name || a.name || '—'}</td>
                <td>{a.birth_year ?? a.birth_date ?? '—'}</td>
              </tr>
            ))}
          </tbody>
        </table>
      )}

      {totalPages > 1 && (
        <div className="pagination">
          <button
            type="button"
            disabled={page <= 1}
            onClick={() => setPage((p) => Math.max(1, p - 1))}
          >
            Назад
          </button>
          <span>
            {page} / {totalPages}
          </span>
          <button
            type="button"
            disabled={page >= totalPages}
            onClick={() => setPage((p) => Math.min(totalPages, p + 1))}
          >
            Вперёд
          </button>
        </div>
      )}
    </div>
  );
}