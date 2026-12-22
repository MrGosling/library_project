import { useEffect, useMemo, useState } from 'react';
import type { ChangeEvent, FormEvent } from 'react';

import BookCard from '../components/BookCard';
import FiltersPanel, { type ActiveFilterChip } from '../components/FiltersPanel';
import Loader from '../components/Loader';
import Message from '../components/Message';
import { useAuth } from '../context/AuthContext';
import { useDebouncedValue } from '../hooks/useDebouncedValue';
import { useUrlFilters } from '../hooks/useUrlFilters';
import { getAuthors, getCategories, getGenres } from '../services/catalog';
import { createBook, getBooks } from '../services/books';
import { getErrorMessage } from '../utils/error';
import type { Author, Book, Category, Genre, ListParams } from '../types';

interface Filters {
  search: string;
  title: string;
  author_id: string;
  category_id: string;
  pub_year_from: string;
  pub_year_to: string;
  genre_ids: string[];
  sort_by: string;
  sort_order: string;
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
  pub_year_from: '',
  pub_year_to: '',
  genre_ids: [],
  sort_by: 'id',
  sort_order: 'asc',
};

function Books() {
  const { isAuthenticated } = useAuth();
  const { filters, patchFilters, resetFilters } = useUrlFilters(DEFAULT_FILTERS);
  const debouncedSearch = useDebouncedValue(filters.search, 500);
  const [searchImmediately, setSearchImmediately] = useState(false);

  const [books, setBooks] = useState<Book[]>([]);
  const [authors, setAuthors] = useState<Author[]>([]);
  const [categories, setCategories] = useState<Category[]>([]);
  const [genres, setGenres] = useState<Genre[] | null>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [shareMessage, setShareMessage] = useState('');
  const [page, setPage] = useState(0);
  const [refreshVersion, setRefreshVersion] = useState(0);

  const authorsById = useMemo(() => {
    const map: Record<number, string> = {};
    authors.forEach((author) => {
      map[author.id] = author.full_name;
    });
    return map;
  }, [authors]);

  const requestParams = useMemo(() => {
    const params: ListParams = {
      limit: PAGE_SIZE,
      offset: page * PAGE_SIZE,
      sort_by: filters.sort_by,
      sort_order: filters.sort_order,
    };
    const search = (searchImmediately ? filters.search : debouncedSearch).trim();

    if (search) params.search = search;
    if (filters.title) params.title = filters.title;
    if (filters.author_id) params.author_id = Number(filters.author_id);
    if (filters.category_id) params.category_id = Number(filters.category_id);
    if (filters.pub_year_from) params.pub_year_from = Number(filters.pub_year_from);
    if (filters.pub_year_to) params.pub_year_to = Number(filters.pub_year_to);
    if (filters.genre_ids.length > 0) {
      params.genre_ids = filters.genre_ids.map(Number);
    }

    return params;
  }, [page, filters, debouncedSearch, searchImmediately]);

  const requestKey = JSON.stringify(requestParams);

  useEffect(() => {
    let active = true;
    const params = JSON.parse(requestKey) as ListParams;

    if (
      params.pub_year_from !== undefined &&
      params.pub_year_to !== undefined &&
      Number(params.pub_year_from) > Number(params.pub_year_to)
    ) {
      setError('Начальный год не может быть больше конечного');
      setBooks([]);
      setLoading(false);
      return () => {
        active = false;
      };
    }

    setLoading(true);
    setError('');

    getBooks(params)
      .then((data) => {
        if (active) setBooks(data);
      })
      .catch((err: unknown) => {
        if (active) setError(getErrorMessage(err, 'Не удалось загрузить книги'));
      })
      .finally(() => {
        if (active) setLoading(false);
      });

    return () => {
      active = false;
    };
  }, [requestKey, refreshVersion]);

  useEffect(() => {
    let active = true;

    getAuthors({ limit: 100 })
      .then((data) => {
        if (active) setAuthors(data);
      })
      .catch(() => {
        if (active) setAuthors([]);
      });

    getCategories()
      .then((data) => {
        if (active) setCategories(data);
      })
      .catch(() => {
        if (active) setCategories([]);
      });

    getGenres()
      .then((data) => {
        if (active) setGenres(data);
      })
      .catch(() => {
        if (active) setGenres(null);
      });

    return () => {
      active = false;
    };
  }, []);

  const handleFieldChange = (name: string, value: string) => {
    patchFilters({ [name]: value } as Partial<Filters>);
    setPage(0);
    setError('');
    setSearchImmediately(false);
  };

  const handleSearchChange = (value: string) => {
    setSearchImmediately(false);
    patchFilters({ search: value });
    setPage(0);
  };

  const handleCheckboxChange = (_name: string, value: string, checked: boolean) => {
    const next = checked
      ? Array.from(new Set([...filters.genre_ids, value]))
      : filters.genre_ids.filter((genreId) => genreId !== value);

    patchFilters({ genre_ids: next });
    setPage(0);
  };

  const handleApply = () => {
    setSearchImmediately(true);
    setPage(0);
  };

  const handleReset = () => {
    resetFilters();
    setSearchImmediately(false);
    setPage(0);
    setError('');
    setShareMessage('');
  };

  const handleShare = async () => {
    try {
      await navigator.clipboard.writeText(window.location.href);
      setShareMessage('Ссылка с фильтрами скопирована.');
    } catch {
      setShareMessage('Не удалось скопировать ссылку. Скопируйте адрес из строки браузера.');
    }
  };

  const removeChip = (id: string) => {
    if (id.startsWith('genre_ids:')) {
      const genreId = id.slice('genre_ids:'.length);
      patchFilters({
        genre_ids: filters.genre_ids.filter((value) => value !== genreId),
      });
    } else if (
      id === 'search' ||
      id === 'title' ||
      id === 'author_id' ||
      id === 'category_id' ||
      id === 'pub_year_from' ||
      id === 'pub_year_to'
    ) {
      patchFilters({ [id]: '' } as Partial<Filters>);
      setSearchImmediately(false);
    }

    setPage(0);
  };

  const chips: ActiveFilterChip[] = [];
  if (filters.search) chips.push({ id: 'search', label: 'Поиск: ' + filters.search });
  if (filters.title) chips.push({ id: 'title', label: 'Название: ' + filters.title });

  const selectedAuthor = authors.find((author) => String(author.id) === filters.author_id);
  if (selectedAuthor) {
    chips.push({ id: 'author_id', label: 'Автор: ' + selectedAuthor.full_name });
  }

  const selectedCategory = categories.find((category) => String(category.id) === filters.category_id);
  if (selectedCategory) {
    chips.push({ id: 'category_id', label: 'Категория: ' + selectedCategory.name });
  }

  if (filters.pub_year_from) {
    chips.push({ id: 'pub_year_from', label: 'Год от: ' + filters.pub_year_from });
  }
  if (filters.pub_year_to) {
    chips.push({ id: 'pub_year_to', label: 'Год до: ' + filters.pub_year_to });
  }

  filters.genre_ids.forEach((genreId) => {
    const genre = genres?.find((item) => String(item.id) === genreId);
    chips.push({
      id: 'genre_ids:' + genreId,
      label: 'Жанр: ' + (genre?.name ?? genreId),
    });
  });

  return (
    <div className="books-page">
      <div className="page-head">
        <h1>Каталог книг</h1>
      </div>

      <FiltersPanel
        title="Фильтры книг"
        searchValue={filters.search}
        searchPlaceholder="Поиск по названию или описанию..."
        textFilters={[
          {
            name: 'title',
            label: 'Точное название',
            value: filters.title,
            placeholder: 'Название книги',
          },
        ]}
        selects={[
          {
            name: 'author_id',
            label: 'Автор',
            value: filters.author_id,
            options: [
              { value: '', label: 'Все авторы' },
              ...authors.map((author) => ({
                value: String(author.id),
                label: author.full_name,
              })),
            ],
          },
          {
            name: 'category_id',
            label: 'Категория',
            value: filters.category_id,
            options: [
              { value: '', label: 'Все категории' },
              ...categories.map((category) => ({
                value: String(category.id),
                label: category.name,
              })),
            ],
          },
          {
            name: 'sort_by',
            label: 'Сортировать по',
            value: filters.sort_by,
            options: [
              { value: 'id', label: 'ID' },
              { value: 'title', label: 'Название' },
              { value: 'pub_year', label: 'Год издания' },
              { value: 'author_id', label: 'Автор' },
            ],
          },
          {
            name: 'sort_order',
            label: 'Порядок',
            value: filters.sort_order,
            options: [
              { value: 'asc', label: 'По возрастанию' },
              { value: 'desc', label: 'По убыванию' },
            ],
          },
        ]}
        numericRanges={[
          {
            fromName: 'pub_year_from',
            toName: 'pub_year_to',
            label: 'Год издания',
            fromValue: filters.pub_year_from,
            toValue: filters.pub_year_to,
            fromPlaceholder: 'От года',
            toPlaceholder: 'До года',
          },
        ]}
        checkboxGroups={[
          {
            name: 'genre_ids',
            label: 'Жанры',
            values: filters.genre_ids,
            options: (genres ?? []).map((genre) => ({
              value: String(genre.id),
              label: genre.name,
            })),
            disabled: genres === null,
          },
        ]}
        chips={chips}
        shareMessage={shareMessage}
        onSearchChange={handleSearchChange}
        onFieldChange={handleFieldChange}
        onCheckboxChange={handleCheckboxChange}
        onRemoveChip={removeChip}
        onApply={handleApply}
        onReset={handleReset}
        onShare={handleShare}
      />

      {genres === null && (
        <Message type="error">
          Не удалось загрузить жанры. Фильтр жанров недоступен.
        </Message>
      )}
      <Message type="error">{error}</Message>

      {isAuthenticated && (
        <AddBookForm
          authors={authors}
          onCreated={() => setRefreshVersion((version) => version + 1)}
        />
      )}

      {loading ? (
        <Loader />
      ) : books.length === 0 ? (
        <p className="empty">Книги не найдены.</p>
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
        <button
          type="button"
          className="btn btn--ghost"
          disabled={page === 0 || loading}
          onClick={() => setPage((prev) => Math.max(0, prev - 1))}
        >
          ← Назад
        </button>
        <span>Страница {page + 1}</span>
        <button
          type="button"
          className="btn btn--ghost"
          disabled={books.length < PAGE_SIZE || loading}
          onClick={() => setPage((prev) => prev + 1)}
        >
          Вперёд →
        </button>
      </div>
    </div>
  );
}

function AddBookForm({ authors, onCreated }: AddBookFormProps) {
  const [open, setOpen] = useState(false);
  const [form, setForm] = useState({
    title: '',
    pub_year: '',
    author_id: '',
    description: '',
  });
  const [error, setError] = useState('');
  const [success, setSuccess] = useState('');
  const [saving, setSaving] = useState(false);

  const handleChange = (
    event: ChangeEvent<HTMLInputElement | HTMLSelectElement | HTMLTextAreaElement>
  ) => {
    const { name, value } = event.target;
    setForm((prev) => ({ ...prev, [name]: value }));
  };

  const handleSubmit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    setError('');
    setSuccess('');
    setSaving(true);
    try {
      await createBook({
        title: form.title,
        pub_year: Number(form.pub_year),
        author_id: Number(form.author_id),
        description: form.description || null,
      });
      setSuccess('Книга добавлена.');
      setForm({ title: '', pub_year: '', author_id: '', description: '' });
      onCreated();
    } catch (err) {
      setError(getErrorMessage(err, 'Не удалось добавить книгу'));
    } finally {
      setSaving(false);
    }
  };

  return (
    <div className="card add-book">
      <button
        type="button"
        className="add-book__toggle"
        onClick={() => setOpen((prev) => !prev)}
      >
        {open ? '− Скрыть форму' : '+ Добавить книгу'}
      </button>
      {open && (
        <form className="form" onSubmit={handleSubmit}>
          <Message type="error">{error}</Message>
          <Message type="success">{success}</Message>
          <div className="form__row">
            <label className="form__field">
              <span>Название</span>
              <input
                name="title"
                value={form.title}
                onChange={handleChange}
                required
              />
            </label>
            <label className="form__field">
              <span>Год издания</span>
              <input
                name="pub_year"
                type="number"
                value={form.pub_year}
                onChange={handleChange}
                required
              />
            </label>
          </div>
          <label className="form__field">
            <span>Автор</span>
            <select
              name="author_id"
              value={form.author_id}
              onChange={handleChange}
              required
            >
              <option value="">Выберите автора</option>
              {authors.map((author) => (
                <option key={author.id} value={author.id}>
                  {author.full_name}
                </option>
              ))}
            </select>
          </label>
          <label className="form__field">
            <span>Описание</span>
            <textarea
              name="description"
              rows={3}
              value={form.description}
              onChange={handleChange}
            />
          </label>
          <button type="submit" className="btn btn--primary" disabled={saving}>
            {saving ? 'Сохранение...' : 'Сохранить'}
          </button>
        </form>
      )}
    </div>
  );
}

export default Books;
