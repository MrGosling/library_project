import { useCallback, useEffect, useState } from 'react';
import { Link } from 'react-router-dom';

import Loader from '../components/Loader.js';
import Message from '../components/Message.js';
import StatusMenu from '../components/StatusMenu.js';
import { getBook } from '../services/books.js';
import {
  changeFavoriteStatus,
  downloadInvoice,
  getFavoriteHistory,
  getFavorites,
  removeFavorite,
} from '../services/favorites.js';
import { getErrorMessage } from '../utils/error.js';
import { ALLOWED_TRANSITIONS, STATUS_LABELS } from '../utils/readingStatus.js';
import type {
  Book,
  Favorite,
  ReadingHistoryEntry,
  ReadingStatus,
} from '../types.js';

type FavoriteItem = Favorite & { book: Book | null };

function formatDate(value: string): string {
  return new Date(value).toLocaleDateString('ru-RU');
}

function Favorites() {
  const [items, setItems] = useState<FavoriteItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  // История загружается только для раскрытых записей.
  const [history, setHistory] = useState<Record<number, ReadingHistoryEntry[]>>(
    {}
  );
  const [openHistory, setOpenHistory] = useState<Set<number>>(new Set());
  const [downloadingId, setDownloadingId] = useState<number | null>(null);

  const load = useCallback(async () => {
    setLoading(true);
    setError('');
    try {
      const favorites = await getFavorites();
      const withBooks = await Promise.all(
        favorites.map(async (fav) => {
          try {
            const book = await getBook(fav.book_id);
            return { ...fav, book };
          } catch {
            return { ...fav, book: null };
          }
        })
      );
      setItems(withBooks);
    } catch (err) {
      setError(getErrorMessage(err, 'Не удалось загрузить избранное'));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    load();
  }, [load]);

  const loadHistory = async (favoriteId: number) => {
    try {
      const entries = await getFavoriteHistory(favoriteId);
      setHistory((prev) => ({ ...prev, [favoriteId]: entries }));
    } catch (err) {
      setError(getErrorMessage(err, 'Не удалось загрузить историю'));
    }
  };

  const handleToggleHistory = async (favoriteId: number) => {
    const next = new Set(openHistory);
    if (next.has(favoriteId)) {
      next.delete(favoriteId);
      setOpenHistory(next);
      return;
    }
    next.add(favoriteId);
    setOpenHistory(next);
    await loadHistory(favoriteId);
  };

  const handleStatusChange = async (item: FavoriteItem, status: ReadingStatus) => {
    setError('');
    try {
      const updated = await changeFavoriteStatus(item.id, status);
      setItems((prev) =>
        prev.map((fav) => (fav.id === item.id ? { ...fav, ...updated } : fav))
      );
      if (openHistory.has(item.id)) {
        await loadHistory(item.id);
      }
    } catch (err) {
      // 422 — недопустимый переход, 409 — запись изменена другим запросом.
      setError(getErrorMessage(err, 'Не удалось изменить статус'));
    }
  };

  const handleRemove = async (id: number) => {
    try {
      await removeFavorite(id);
      setItems((prev) => prev.filter((item) => item.id !== id));
    } catch (err) {
      setError(getErrorMessage(err, 'Не удалось удалить из избранного'));
    }
  };

  const handleDownload = async (historyId: number) => {
    setError('');
    setDownloadingId(historyId);
    try {
      await downloadInvoice(historyId);
    } catch (err) {
      setError(getErrorMessage(err, 'Не удалось скачать запись дневника'));
    } finally {
      setDownloadingId(null);
    }
  };

  if (loading) return <Loader />;

  return (
    <div className="favorites-page">
      <div className="page-head">
        <h1>Избранное</h1>
      </div>
      <Message type="error">{error}</Message>
      {items.length === 0 ? (
        <p className="empty">
          В избранном пока ничего нет.{' '}
          <Link to="/books">Перейти в каталог</Link>
        </p>
      ) : (
        <ul className="favorites__list">
          {items.map((item) => {
            const isOpen = openHistory.has(item.id);
            const entries = history[item.id];
            return (
              <li key={item.id} className="card favorite-row">
                <div className="favorite-row__main">
                  <div>
                    <h3>
                      {item.book ? (
                        <Link to={`/books/${item.book.id}`}>
                          {item.book.title}
                        </Link>
                      ) : (
                        `Книга #${item.book_id}`
                      )}
                    </h3>
                    <span
                      className={`badge ${
                        item.status === 'read' ? 'badge--read' : ''
                      }`}
                    >
                      {STATUS_LABELS[item.status]}
                    </span>
                  </div>
                  <div className="favorite-row__actions">
                    <StatusMenu
                      options={ALLOWED_TRANSITIONS[item.status]}
                      onSelect={(status) => handleStatusChange(item, status)}
                    />
                    <button
                      type="button"
                      className={`btn btn--ghost history-toggle${
                        isOpen ? ' history-toggle--open' : ''
                      }`}
                      aria-expanded={isOpen}
                      aria-controls={`history-${item.id}`}
                      onClick={() => handleToggleHistory(item.id)}
                    >
                      История
                      <span className="history-toggle__icon" aria-hidden="true" />
                    </button>
                    <button
                      type="button"
                      className="btn btn--danger"
                      onClick={() => handleRemove(item.id)}
                    >
                      Удалить
                    </button>
                  </div>
                </div>
                {isOpen && (
                  <div className="favorite-history" id={`history-${item.id}`}>
                    {!entries ? (
                      <p className="favorite-history__empty">Загрузка…</p>
                    ) : entries.length === 0 ? (
                      <p className="favorite-history__empty">
                        История пока пуста
                      </p>
                    ) : (
                      <ul className="favorite-history__list">
                        {entries.map((entry) => (
                          <li
                            key={entry.id}
                            className="favorite-history__item"
                          >
                            <span>
                              {formatDate(entry.changed_at)}:{' '}
                              {STATUS_LABELS[entry.from_status]} →{' '}
                              {STATUS_LABELS[entry.to_status]}
                            </span>
                            {entry.to_status === 'read' && (
                              <button
                                type="button"
                                className="btn"
                                disabled={downloadingId === entry.id}
                                onClick={() => handleDownload(entry.id)}
                              >
                                {downloadingId === entry.id
                                  ? 'Формирование…'
                                  : 'Скачать запись дневника (PDF)'}
                              </button>
                            )}
                          </li>
                        ))}
                      </ul>
                    )}
                  </div>
                )}
              </li>
            );
          })}
        </ul>
      )}
    </div>
  );
}

export default Favorites;
