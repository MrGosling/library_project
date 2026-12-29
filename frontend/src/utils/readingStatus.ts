import type { ReadingStatus } from '../types.js';

export const STATUS_LABELS: Record<ReadingStatus, string> = {
  want: 'Хочу прочитать',
  reading: 'Читаю',
  read: 'Прочитано',
  abandoned: 'Брошено',
};

/**
 * Разрешённые переходы статуса чтения.
 * Зеркало ALLOWED_TRANSITIONS из backend/services/reading_status.py:
 * при изменении правил на backend обновить и здесь.
 */
export const ALLOWED_TRANSITIONS: Record<ReadingStatus, ReadingStatus[]> = {
  want: ['reading', 'read', 'abandoned'],
  reading: ['read', 'abandoned'],
  read: ['reading'],
  abandoned: ['reading', 'want'],
};
