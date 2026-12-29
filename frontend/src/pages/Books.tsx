import { useEffect, useMemo, useState } from 'react';
import type { ChangeEvent, FormEvent } from 'react';
import { Link, useSearchParams } from 'react-router-dom';
import BookForm from '../components/BookForm';
import Button from '../components/ui/Button';
import Table from '../components/ui/Table';
import BookCard from '../components/BookCard';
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
import { getAuthors, getCategories, getGenres } from '../services/catalog';
import { getBooksPage, deleteBook } from '../services/books';
import { getErrorMessage } from '../utils/error';
import type {
  Author,
  Book,
  Category,
  Genre,
  BookListParams,
  SortOrder,
  Page,
} from '../types';

interface Filters {
  search: string;
  title: string;
  author_id: string;
  category_id: string;
  genre_id: string;
  pub_year: string;
  pub_year_from: string;
  pub_year_to: string;
  sort_by: NonNullable<BookListParams['sort_by']>;
  sort_order: SortOrder;
}

interface AddBookFormProps {
  authors: Author[];
  onCreated: () => void;
}

const PAGE_SIZE = 12;

const DEFAULT_FILTERS: Filters = {
  search: '',
  title: '',
  author_id: '',
  category_id: '',
  genre_id: '',
  pub_year: '',
  pub_year_from: '',
  pub_year_to: '',
  sort_by: 'id',
  sort_order: 'asc',
};

function parseFiltersFromParams(params: URLSearchParams): Filters {
  const sortByRaw = params.get('sort_by');
  const sort_order: SortOrder =
    params.get('sort_order') === 'desc' ? 'desc' : 'asc';
  const sort_by: Filters['sort_by'] =
    sortByRaw === 'title' || sortByRaw === 'pub_year' ? sortByRaw : 'id';

  return {
    search: params.get('search') ?? '',
    title: params.get('title') ?? '',
    author_id: params.get('author_id') ?? '',
    category_id: params.get('category_id') ?? '',
    genre_id: params.get('genre_id') ?? '',
    pub_year: params.get('pub_year') ?? '',
    pub_year_from: params.get('pub_year_from') ?? '',
    pub_year_to: params.get('pub_year_to') ?? '',
    sort_by,
    sort_order,
  };
}

function Books() {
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

  const [tableView, setTableView] = useState(false);
  const [books, setBooks] = useState<Book[]>([]);
  const [authors, setAuthors] = useState<Author[]>([]);
  const [categories, setCategories] = useState<Category[]>([]);
  const [genres, setGenres] = useState<Genre[] | null>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [page, setPage] = useState(1);
  const [totalPages, setTotalPages] = useState(1);
  const [total, setTotal] = useState(0);
  const [deletingId, setDeletingId] = useState<number | null>(null);
  const [refreshVersion, setRefreshVersion] = useState(0);

  const debouncedSearch = useDebounce(searchInput, 500);

  const authorsById = useMemo(() => {
    const map: Record<number, string> = {};
    authors.forEach((author) => {
      map[author.id] = author.full_name;
    });
    return map;
  }, [authors]);

  const updateParams = (patch: Partial<Filters>) => {
    const next: Filters = { ...appliedFilters, ...patch };
    const params = new URLSearchParams();

    if (next.search) params.set('search', next.search);
    if (next.title) params.set('title', next.title);
    if (next.author_id) params.set('author_id', next.author_id);
    if (next.category_id) params.set('category_id', next.category_id);
    if (next.genre_id) params.set('genre_id', next.genre_id);
    if (next.pub_year) params.set('pub_year', next.pub_year);
    if (next.pub_year_from) params.set('pub_year_from', next.pub_year_from);
    if (next.pub_year_to) params.set('pub_year_to', next.pub_year_to);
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

    const params: BookListParams = {
      page,
      per_page: PAGE_SIZE,
      sort_by: appliedFilters.sort_by,
      sort_order: appliedFilters.sort_order,
      search: appliedFilters.search.trim() || undefined,
      title: appliedFilters.title.trim() || undefined,
      author_id: appliedFilters.author_id
        ? Number(appliedFilters.author_id)
        : undefined,
      category_id: appliedFilters.category_id
        ? Number(appliedFilters.category_id)
        : undefined,
      genre_id: appliedFilters.genre_id
        ? Number(appliedFilters.genre_id)
        : undefined,
      pub_year: appliedFilters.pub_year
        ? Number(appliedFilters.pub_year)
        : undefined,
      pub_year_from: appliedFilters.pub_year_from
        ? Number(appliedFilters.pub_year_from)
        : undefined,
      pub_year_to: appliedFilters.pub_year_to
        ? Number(appliedFilters.pub_year_to)
        : undefined,
    };

    getBooksPage(params)
      .then((data: Page<Book>) => {
        if (!active) return;
        if (page > Math.max(1, data.total_pages)) {
          setPage(Math.max(1, data.total_pages));
          return;
        }
        setBooks(data.items);
        setTotalPages(data.total_pages);
        setTotal(data.total);
      })
      .catch((err) => {
        if (!active) return;
        setBooks([]);
        setTotal(0);
        setTotalPages(0);
        const message = getErrorMessage(err, 'Не удалось загрузить книги');
        setError(message);
        notify(message, 'error');
      })
      .finally(() => {
        if (active) setLoading(false);
      });

    return () => {
      active = false;
    };
  }, [appliedFilters, page, refreshVersion, notify]);

  useEffect(() => {
    getAuthors({ limit: 100 }).then(setAuthors).catch(() => setAuthors([]));
    getCategories().then(setCategories).catch(() => setCategories([]));
    getGenres().then(setGenres).catch(() => setGenres(null));
  }, []);

  const handleFilterSubmit = (event: FormEvent) => {
    event.preventDefault();
    const { pub_year_from, pub_year_to } = filters;
    if (
      pub_year_from !== '' &&
      pub_year_to !== '' &&
      Number(pub_year_from) > Number(pub_year_to)
    ) {
      setError('Начальный год не может быть больше конечного');
      return;
    }
    setPage(1);
    updateParams({
      search: searchInput.trim(),
      title: filters.title,
      author_id: filters.author_id,
      category_id: filters.category_id,
      genre_id: filters.genre_id,
      pub_year: filters.pub_year,
      pub_year_from: filters.pub_year_from,
      pub_year_to: filters.pub_year_to,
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
        label: `Автор: ${author?.full_name || appliedFilters.author_id}`,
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

    if (appliedFilters.genre_id) {
      const genre = genres?.find(
        (g) => String(g.id) === appliedFilters.genre_id
      );
      result.push({
        key: `genre-${appliedFilters.genre_id}`,
        label: `Жанр: ${genre?.name || appliedFilters.genre_id}`,
        onRemove: () => updateParams({ genre_id: '' }),
      });
    }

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
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [appliedFilters, authors, categories, genres]);

  const handleSort = (key: keyof Book) => {
    if (key !== 'id' && key !== 'title' && key !== 'pub_year') {
      return;
    }
    const order: SortOrder =
      appliedFilters.sort_by === key && appliedFilters.sort_order === 'asc'
        ? 'desc'
        : 'asc';
    updateParams({ sort_by: key, sort_order: order });
  };

  const handleDelete = async (book: Book) => {
    const confirmed = window.confirm(
      `Вы действительно хотите удалить книгу «${book.title}»?`
    );
    if (!confirmed) return;

    setDeletingId(book.id);
    setError('');

    try {
      await deleteBook(book.id);
      notify(`Книга «${book.title}» успешно удалена`, 'success');
      if (books.length === 1 && page > 1) {
        setPage((prev) => prev - 1);
      } else {
        setRefreshVersion((prev) => prev + 1);
      }
    } catch (err) {
      notify(getErrorMessage(err, 'Не удалось удалить книгу'), 'error');
    } finally {
      setDeletingId(null);
    }
  };

  return (
    <div className="page">
      <h1>Книги</h1>

      <Button onClick={() => setTableView((prev) => !prev)}>
        {tableView ? 'Карточки' : 'Таблица'}
      </Button>

      <FiltersPanel onSubmit={handleFilterSubmit} onReset={resetFilters}>
        <input
          type="text"
          placeholder="Поиск по названию..."
          value={searchInput}
          onChange={(e) => setSearchInput(e.target.value)}
        />

        <input
          type="text"
          placeholder="Название"
          value={filters.title}
          onChange={(e: ChangeEvent<HTMLInputElement>) =>
            setFilters((prev) => ({ ...prev, title: e.target.value }))
          }
        />

        <select
          value={filters.author_id}
          onChange={(e: ChangeEvent<HTMLSelectElement>) =>
            setFilters((prev) => ({ ...prev, author_id: e.target.value }))
          }
        >
          <option value="">Все авторы</option>
          {authors.map((author) => (
            <option key={author.id} value={String(author.id)}>
              {author.full_name}
            </option>
          ))}
        </select>

        <select
          value={filters.category_id}
          onChange={(e: ChangeEvent<HTMLSelectElement>) =>
            setFilters((prev) => ({ ...prev, category_id: e.target.value }))
          }
        >
          <option value="">Все категории</option>
          {categories.map((category) => (
            <option key={category.id} value={String(category.id)}>
              {category.name}
            </option>
          ))}
        </select>

        <select
          aria-label="Жанр"
          disabled={genres === null}
          value={filters.genre_id}
          onChange={(e: ChangeEvent<HTMLSelectElement>) =>
            setFilters((prev) => ({ ...prev, genre_id: e.target.value }))
          }
        >
          <option value="">Все жанры</option>
          {(genres ?? []).map((genre) => (
            <option key={genre.id} value={String(genre.id)}>
              {genre.name}
            </option>
          ))}
        </select>

        {genres === null && (
          <div role="alert" className="message message--error">
            Не удалось загрузить жанры
          </div>
        )}

        <input
          type="number"
          placeholder="Год от"
          value={filters.pub_year_from}
          onChange={(e: ChangeEvent<HTMLInputElement>) =>
            setFilters((prev) => ({ ...prev, pub_year_from: e.target.value }))
          }
        />

        <input
          type="number"
          placeholder="Год до"
          value={filters.pub_year_to}
          onChange={(e: ChangeEvent<HTMLInputElement>) =>
            setFilters((prev) => ({ ...prev, pub_year_to: e.target.value }))
          }
        />

        <select
          value={filters.sort_by}
          onChange={(e: ChangeEvent<HTMLSelectElement>) =>
            setFilters((prev) => ({
              ...prev,
              sort_by: e.target.value as Filters['sort_by'],
            }))
          }
        >
          <option value="id">По ID</option>
          <option value="title">По названию</option>
          <option value="pub_year">По году издания</option>
        </select>

        <select
          value={filters.sort_order}
          onChange={(e: ChangeEvent<HTMLSelectElement>) =>
            setFilters((prev) => ({
              ...prev,
              sort_order: e.target.value as SortOrder,
            }))
          }
        >
          <option value="asc">По возрастанию</option>
          <option value="desc">По убыванию</option>
        </select>
      </FiltersPanel>

      <ActiveFiltersChips chips={chips} />

      {error && <Message type="error">{error}</Message>}

      {isAdmin && (
        <AddBookForm
          authors={authors}
          onCreated={() => setRefreshVersion((version) => version + 1)}
        />
      )}

      {!loading && !error && <p>Найдено книг: {total}</p>}

      {loading ? (
        <Loader />
      ) : books.length === 0 ? (
        <p>Книги не найдены.</p>
      ) : tableView ? (
        <Table
          data={books}
          rowKey={(book) => book.id}
          sortBy={appliedFilters.sort_by}
          sortOrder={appliedFilters.sort_order}
          onSort={handleSort}
          columns={[
            { key: 'id', title: 'ID', sortable: true },
            {
              key: 'title',
              title: 'Название',
              sortable: true,
              render: (book) => <Link to={`/books/${book.id}`}>{book.title}</Link>,
            },
            { key: 'pub_year', title: 'Год издания', sortable: true },
            {
              key: 'author_id',
              title: 'Автор',
              render: (book) =>
                authorsById[book.author_id] || `Автор #${book.author_id}`,
            },
          ]}
          renderActions={
            isAdmin
              ? (book) => (
                  <>
                    <Link to={`/books/${book.id}/edit`}>Редактировать</Link>
                    <Button
                      onClick={() => handleDelete(book)}
                      disabled={deletingId === book.id}
                    >
                      {deletingId === book.id ? 'Удаление...' : 'Удалить'}
                    </Button>
                  </>
                )
              : undefined
          }
        />
      ) : (
        <div className="grid">
          {books.map((book) => (
            <BookCard
              key={book.id}
              book={book}
              authorName={authorsById[book.author_id]}
            />
          ))}
        </div>
      )}

      <div className="pagination">
        <Button
          disabled={page <= 1}
          onClick={() => setPage((prev) => prev - 1)}
        >
          ← Назад
        </Button>
        <span>
          Страница {page} из {Math.max(1, totalPages)}
        </span>
        <Button
          disabled={page >= totalPages || loading || deletingId !== null}
          onClick={() => setPage((prev) => prev + 1)}
        >
          Вперёд →
        </Button>
      </div>
    </div>
  );
}

function AddBookForm({ authors, onCreated }: AddBookFormProps) {
  const [open, setOpen] = useState(false);

  return (
    <div className="add-book">
      <button
        type="button"
        className="add-book__toggle"
        onClick={() => setOpen((prev) => !prev)}
      >
        {open ? '− Скрыть форму' : '+ Добавить книгу'}
      </button>{' '}
      <Link to="/books/new">Открыть отдельную форму</Link>
      {open && (
        <BookForm
          authors={authors}
          onSaved={() => {
            setOpen(false);
            onCreated();
          }}
        />
      )}
    </div>
  );
}

export default Books;