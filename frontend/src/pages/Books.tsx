import { FormEvent, useEffect, useMemo, useState } from 'react';
import { useSearchParams } from 'react-router-dom';
import Loader from '../components/Loader';
import { FiltersPanel } from '../components/FiltersPanel';
import { ActiveFiltersChips, FilterChip } from '../components/ActiveFiltersChips';
import { useDebounce } from '../hooks/useDebounce';
import { getBooksPage } from '../services/books';

type SortOrder = 'asc' | 'desc';
type BookSortBy = 'id' | 'title' | 'author_id' | 'category_id' | 'pub_year';

interface BookFilters {
  search: string;
  title: string;
  author_id: string;
  category_id: string;
  genre_ids: string[];
  pub_year_from: string;
  pub_year_to: string;
  sort_by: BookSortBy;
  sort_order: SortOrder;
}

const DEFAULT_FILTERS: BookFilters = {
  search: '',
  title: '',
  author_id: '',
  category_id: '',
  genre_ids: [],
  pub_year_from: '',
  pub_year_to: '',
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
        if (Array.isArray(value)) {
          value.forEach((v) => {
            if (v !== undefined && v !== null && v !== '') {
              search.append(key, String(v));
            }
          });
        } else {
          search.append(key, String(value));
        }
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

function extractItems(data: any): any[] {
  if (Array.isArray(data)) return data;
  if (Array.isArray(data?.items)) return data.items;
  if (Array.isArray(data?.results)) return data.results;
  if (Array.isArray(data?.data)) return data.data;
  return [];
}

async function fetchAuthors(): Promise<any[]> {
  const data = await requestGet<any>('/authors', { page: 1, per_page: 1000 });
  return extractItems(data);
}

async function fetchCategories(): Promise<any[]> {
  const data = await requestGet<any>('/categories');
  return extractItems(data);
}

async function fetchGenres(): Promise<any[]> {
  const data = await requestGet<any>('/genres');
  return extractItems(data);
}

function parseFiltersFromParams(params: URLSearchParams): BookFilters {
  const sortByRaw = params.get('sort_by');
  const sortOrderRaw = params.get('sort_order');

  const sort_by: BookSortBy =
    sortByRaw === 'title' ||
    sortByRaw === 'author_id' ||
    sortByRaw === 'category_id' ||
    sortByRaw === 'pub_year'
      ? sortByRaw
      : 'id';

  const sort_order: SortOrder = sortOrderRaw === 'desc' ? 'desc' : 'asc';

  return {
    search: params.get('search') ?? '',
    title: params.get('title') ?? '',
    author_id: params.get('author_id') ?? '',
    category_id: params.get('category_id') ?? '',
    genre_ids: params.getAll('genre_id'),
    pub_year_from: params.get('pub_year_from') ?? '',
    pub_year_to: params.get('pub_year_to') ?? '',
    sort_by,
    sort_order,
  };
}

export default function Books() {
  const [searchParams, setSearchParams] = useSearchParams();

  const appliedFilters = useMemo(
    () => parseFiltersFromParams(searchParams),
    [searchParams]
  );

  const [formFilters, setFormFilters] = useState<BookFilters>(() =>
    parseFiltersFromParams(searchParams)
  );
  const [searchInput, setSearchInput] = useState(appliedFilters.search);

  const [books, setBooks] = useState<any[]>([]);
  const [authors, setAuthors] = useState<any[]>([]);
  const [categories, setCategories] = useState<any[]>([]);
  const [genres, setGenres] = useState<any[]>([]);

  const [page, setPage] = useState(1);
  const [totalPages, setTotalPages] = useState(1);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const PAGE_SIZE = 10;
  const debouncedSearch = useDebounce(searchInput, 500);

  const updateParams = (patch: Partial<BookFilters>) => {
    const next: BookFilters = { ...appliedFilters, ...patch };
    const params = new URLSearchParams();

    if (next.search) params.set('search', next.search);
    if (next.title) params.set('title', next.title);
    if (next.author_id) params.set('author_id', next.author_id);
    if (next.category_id) params.set('category_id', next.category_id);
    next.genre_ids.forEach((id) => params.append('genre_id', id));
    if (next.pub_year_from) params.set('pub_year_from', next.pub_year_from);
    if (next.pub_year_to) params.set('pub_year_to', next.pub_year_to);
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

    Promise.all([
      fetchAuthors().catch(() => []),
      fetchCategories().catch(() => []),
      fetchGenres().catch(() => []),
    ]).then(([authorsData, categoriesData, genresData]) => {
      if (cancelled) return;
      setAuthors(authorsData || []);
      setCategories(categoriesData || []);
      setGenres(genresData || []);
    });

    return () => {
      cancelled = true;
    };
  }, []);

  useEffect(() => {
    let cancelled = false;

    async function load() {
      setLoading(true);
      setError(null);

      try {
        const raw: any = await getBooksPage({
          page,
          per_page: PAGE_SIZE,
          size: PAGE_SIZE,
          search: appliedFilters.search || undefined,
          title: appliedFilters.title || undefined,
          author_id: appliedFilters.author_id
            ? Number(appliedFilters.author_id)
            : undefined,
          category_id: appliedFilters.category_id
            ? Number(appliedFilters.category_id)
            : undefined,
          genre_id: appliedFilters.genre_ids.length
            ? appliedFilters.genre_ids.map((id) => Number(id))
            : undefined,
          pub_year_from: appliedFilters.pub_year_from
            ? Number(appliedFilters.pub_year_from)
            : undefined,
          pub_year_to: appliedFilters.pub_year_to
            ? Number(appliedFilters.pub_year_to)
            : undefined,
          sort_by: appliedFilters.sort_by,
          sort_order: appliedFilters.sort_order,
        } as any);

        if (cancelled) return;

        const items = extractItems(raw);
        const total =
          typeof raw?.total === 'number'
            ? raw.total
            : typeof raw?.count === 'number'
            ? raw.count
            : items.length;
        const pages =
          typeof raw?.pages === 'number'
            ? raw.pages
            : typeof raw?.total_pages === 'number'
            ? raw.total_pages
            : Math.max(1, Math.ceil(total / PAGE_SIZE));

        setBooks(items);
        setTotalPages(pages);
      } catch {
        if (!cancelled) setError('Не удалось загрузить книги');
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
      title: formFilters.title,
      author_id: formFilters.author_id,
      category_id: formFilters.category_id,
      genre_ids: formFilters.genre_ids,
      pub_year_from: formFilters.pub_year_from,
      pub_year_to: formFilters.pub_year_to,
    });
  };

  const handleReset = () => {
    setSearchParams(new URLSearchParams(), { replace: true });
    setFormFilters(DEFAULT_FILTERS);
    setSearchInput('');
    setPage(1);
  };

  const toggleGenre = (id: string) => {
    const exists = formFilters.genre_ids.includes(id);
    const genre_ids = exists
      ? formFilters.genre_ids.filter((g) => g !== id)
      : [...formFilters.genre_ids, id];

    setFormFilters((prev) => ({ ...prev, genre_ids }));
    updateParams({ genre_ids });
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

    if (appliedFilters.title) {
      result.push({
        key: 'title',
        label: `Название: ${appliedFilters.title}`,
        onRemove: () => updateParams({ title: '' }),
      });
    }

    if (appliedFilters.author_id) {
      const author = authors.find(
        (a) => String(a.id) === appliedFilters.author_id
      );
      result.push({
        key: 'author',
        label: `Автор: ${
          author?.full_name || author?.name || appliedFilters.author_id
        }`,
        onRemove: () => updateParams({ author_id: '' }),
      });
    }

    if (appliedFilters.category_id) {
      const category = categories.find(
        (c) => String(c.id) === appliedFilters.category_id
      );
      result.push({
        key: 'category',
        label: `Категория: ${category?.name || appliedFilters.category_id}`,
        onRemove: () => updateParams({ category_id: '' }),
      });
    }

    appliedFilters.genre_ids.forEach((id) => {
      const genre = genres.find((g) => String(g.id) === id);
      result.push({
        key: `genre-${id}`,
        label: `Жанр: ${genre?.name || id}`,
        onRemove: () =>
          updateParams({
            genre_ids: appliedFilters.genre_ids.filter((g) => g !== id),
          }),
      });
    });

    if (appliedFilters.pub_year_from || appliedFilters.pub_year_to) {
      result.push({
        key: 'years',
        label: `Год: ${appliedFilters.pub_year_from || '…'} — ${
          appliedFilters.pub_year_to || '…'
        }`,
        onRemove: () => updateParams({ pub_year_from: '', pub_year_to: '' }),
      });
    }

    return result;
  }, [appliedFilters, authors, categories, genres]);

  const handleSort = (field: BookSortBy) => {
    const nextOrder: SortOrder =
      appliedFilters.sort_by === field && appliedFilters.sort_order === 'asc'
        ? 'desc'
        : 'asc';
    updateParams({ sort_by: field, sort_order: nextOrder });
  };

  return (
    <div className="page">
      <h1>Книги</h1>

      <FiltersPanel onSubmit={handleSubmit} onReset={handleReset}>
        <input
          type="text"
          placeholder="Поиск по тексту..."
          value={searchInput}
          onChange={(e) => setSearchInput(e.target.value)}
        />

        <input
          type="text"
          placeholder="Название"
          value={formFilters.title}
          onChange={(e) =>
            setFormFilters((p) => ({ ...p, title: e.target.value }))
          }
        />

        <select
          value={formFilters.author_id}
          onChange={(e) => {
            const author_id = e.target.value;
            setFormFilters((p) => ({ ...p, author_id }));
            updateParams({ author_id });
          }}
        >
          <option value="">Все авторы</option>
          {authors.map((a) => (
            <option key={a.id} value={String(a.id)}>
              {a.full_name || a.name || `Автор #${a.id}`}
            </option>
          ))}
        </select>

        <select
          value={formFilters.category_id}
          onChange={(e) => {
            const category_id = e.target.value;
            setFormFilters((p) => ({ ...p, category_id }));
            updateParams({ category_id });
          }}
        >
          <option value="">Все категории</option>
          {categories.map((c) => (
            <option key={c.id} value={String(c.id)}>
              {c.name || `Категория #${c.id}`}
            </option>
          ))}
        </select>

        <div className="filters__genres">
          <span>Жанры:</span>
          {genres.map((g) => {
            const id = String(g.id);
            return (
              <label key={id}>
                <input
                  type="checkbox"
                  checked={formFilters.genre_ids.includes(id)}
                  onChange={() => toggleGenre(id)}
                />
                {g.name || `Жанр #${g.id}`}
              </label>
            );
          })}
        </div>

        <input
          type="number"
          placeholder="Год от"
          value={formFilters.pub_year_from}
          onChange={(e) => {
            const pub_year_from = e.target.value;
            setFormFilters((p) => ({ ...p, pub_year_from }));
            updateParams({ pub_year_from });
          }}
        />

        <input
          type="number"
          placeholder="Год до"
          value={formFilters.pub_year_to}
          onChange={(e) => {
            const pub_year_to = e.target.value;
            setFormFilters((p) => ({ ...p, pub_year_to }));
            updateParams({ pub_year_to });
          }}
        />
      </FiltersPanel>

      <ActiveFiltersChips chips={chips} />

      {loading && <Loader />}

      {!loading && error && <div className="error">{error}</div>}

      {!loading && !error && books.length === 0 && (
        <div className="empty-state">Книги не найдены</div>
      )}

      {!loading && !error && books.length > 0 && (
        <table className="table">
          <thead>
            <tr>
              <th onClick={() => handleSort('title')}>Название</th>
              <th onClick={() => handleSort('author_id')}>Автор</th>
              <th onClick={() => handleSort('category_id')}>Категория</th>
              <th onClick={() => handleSort('pub_year')}>Год</th>
            </tr>
          </thead>
          <tbody>
            {books.map((b) => (
              <tr key={b.id}>
                <td>{b.title}</td>
                <td>
                  {b.author?.full_name ||
                    b.author?.name ||
                    b.author_name ||
                    b.author_id ||
                    '—'}
                </td>
                <td>
                  {b.category?.name ||
                    b.category_name ||
                    b.category_id ||
                    '—'}
                </td>
                <td>{b.pub_year ?? b.publication_year ?? b.year ?? '—'}</td>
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