import { useEffect, useMemo, useState } from 'react';

import BookCard from '../components/BookCard.jsx';
import Loader from '../components/Loader.jsx';
import Message from '../components/Message.jsx';
import { useAuth } from '../context/AuthContext.jsx';
import { getAuthors, getCategories, getGenres } from '../services/catalog.js';
import { createBook, getBooks } from '../services/books.js';
import { getErrorMessage } from '../utils/error.js';

const PAGE_SIZE = 12;
// Начальное состояние фильтров
const DEFAULT_FILTERS = {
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
}

function Books() {
    const { isAuthenticated } = useAuth();

    const [books, setBooks] = useState([]);
    const [authors, setAuthors] = useState([]);
    const [categories, setCategories] = useState([]);
    const [loading, setLoading] = useState(true);
    const [error, setError] = useState('');

    // Фильтры.
    const [genres, setGenres] = useState([]);

    // `filters` - значения, которые пользователь вводит в форму
    const [filters, setFilters] = useState({
        ...DEFAULT_FILTERS,
    });
    // `appliedFilters` - значения, которые отправляются на сервер после нажатия кнопки `Найти`
    const [appliedFilters, setAppliedFilters] = useState({
        ...DEFAULT_FILTERS,
    });
    const [page, setPage] = useState(0);

    const [refreshVersion, setRefreshVersion] = useState(0);

    const authorsById = useMemo(() => {
        const map = {};
        authors.forEach((author) => {
            map[author.id] = author.full_name;
        });
        return map;
    }, [authors]);

    useEffect(() => {
        let active = true;
        setLoading(true);
        setError('');

        const params = { limit: PAGE_SIZE, offset: page * PAGE_SIZE };
        Object.entries(appliedFilters).forEach(([key, value]) => {
            if (value !== '') params[key] = value;
        });

        getBooks(params)
            .then((data) => {
                if (active) setBooks(data);
            })
            .catch((err) => {
                if (active) setError(getErrorMessage(err, 'Не удалось загрузить книги'));
            })
            .finally(() => {
                if (active) setLoading(false);
            });

        return () => { active = false; };
    }, [appliedFilters, page, refreshVersion]);

    useEffect(() => {
        getAuthors({ limit: 100 })
            .then(setAuthors)
            .catch(() => setAuthors([]));

        getCategories()
            .then(setCategories)
            .catch(() => setCategories([]));

        getGenres()
            .then(setGenres)
            .catch(() => setGenres(null));
    }, []);

    const handleFilterChange = (event) => {
        const { name, value } = event.target;

        setFilters((prev) => ({
            ...prev,
            [name]: value,
        }));
    };

    const handleFilterSubmit = (event) => {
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

        setPage(0);
        setAppliedFilters({ ...filters });
    };

    const resetFilters = () => {
        setFilters({ ...DEFAULT_FILTERS });
        setAppliedFilters({ ...DEFAULT_FILTERS });
        setPage(0);
    };


    return (
        <div className="books-page">
            <div className="page-head">
                <h1>Каталог книг</h1>
            </div>

            <form className="filters card" onSubmit={handleFilterSubmit}>
                <input
                    className="filters__search"
                    name="search"
                    placeholder="Поиск по названию или описанию..."
                    value={filters.search}
                    onChange={handleFilterChange}
                />

                <input
                    name="title"
                    placeholder="Точное название"
                    value={filters.title}
                    onChange={handleFilterChange}
                />

                <select
                    name="author_id"
                    value={filters.author_id}
                    onChange={handleFilterChange}
                >
                    <option value="">Все авторы</option>
                    {authors.map((author) => (
                        <option key={author.id} value={author.id}>
                            {author.full_name}
                        </option>
                    ))}
                </select>

                <select
                    name="category_id"
                    value={filters.category_id}
                    onChange={handleFilterChange}
                >
                    <option value="">Все категории</option>
                    {categories.map((category) => (
                        <option key={category.id} value={category.id}>
                            {category.name}
                        </option>
                    ))}
                </select>

                <select
                    name="genre_id"
                    aria-label="Жанр"
                    aria-describedby={genres === null ? 'genre-error' : undefined}
                    disabled={genres === null}
                    value={filters.genre_id}
                    onChange={handleFilterChange}
                >
                    <option value="">Все жанры</option>
                    {genres?.map((genre) => (
                        <option key={genre.id} value={genre.id}>
                            {genre.name}
                        </option>
                    ))}
                </select>

                {genres === null && (
                    <span id="genre-error" role="alert">Не удалось загрузить жанры.</span>
                )}

                <input
                    type="number"
                    name="pub_year"
                    placeholder="Точный год"
                    aria-label="Точный год издания"
                    value={filters.pub_year}
                    onChange={handleFilterChange}
                />

                <input
                    type="number"
                    name="pub_year_from"
                    placeholder="Год от"
                    aria-label="Начальный год издания"
                    value={filters.pub_year_from}
                    onChange={handleFilterChange}
                />

                <input
                    type="number"
                    name="pub_year_to"
                    placeholder="Год до"
                    aria-label="Конечный год издания"
                    value={filters.pub_year_to}
                    onChange={handleFilterChange}
                />

                <select
                    name="sort_by"
                    aria-label="Поле сортировки"
                    value={filters.sort_by}
                    onChange={handleFilterChange}
                >
                    <option value="id">По ID</option>
                    <option value="title">По названию</option>
                    <option value="pub_year">По году издания</option>
                </select>

                <select
                    name="sort_order"
                    aria-label="Порядок сортировки"
                    value={filters.sort_order}
                    onChange={handleFilterChange}
                >
                    <option value="asc">По возрастанию</option>
                    <option value="desc">По убыванию</option>
                </select>

                <button type="submit" className="btn btn--primary">
                    Найти
                </button>

                <button
                    type="button"
                    className="btn btn--ghost"
                    onClick={resetFilters}
                >
                    Сбросить
                </button>
            </form>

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

function AddBookForm({ authors, onCreated }) {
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

    const handleChange = (event) => {
        const { name, value } = event.target;
        setForm((prev) => ({ ...prev, [name]: value }));
    };

    const handleSubmit = async (event) => {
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
                    <button
                        type="submit"
                        className="btn btn--primary"
                        disabled={saving}
                    >
                        {saving ? 'Сохранение...' : 'Сохранить'}
                    </button>
                </form>
            )}
        </div>
    );
}

export default Books;
