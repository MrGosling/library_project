import api from '../api.js';
import type {
  Favorite,
  FavoriteCreate,
  ReadingHistoryEntry,
  ReadingStatus,
} from '../types.js';

export async function getFavorites(): Promise<Favorite[]> {
  const { data } = await api.get<Favorite[]>('/favorites/');
  return data;
}

export async function addFavorite(payload: FavoriteCreate): Promise<Favorite> {
  const { data } = await api.post<Favorite>('/favorites/', payload);
  return data;
}

export async function removeFavorite(id: number): Promise<void> {
  await api.delete(`/favorites/${id}`);
}

export async function changeFavoriteStatus(
  id: number,
  status: ReadingStatus
): Promise<Favorite> {
  const { data } = await api.patch<Favorite>(`/favorites/${id}/status`, {
    status,
  });
  return data;
}

export async function getFavoriteHistory(
  id: number
): Promise<ReadingHistoryEntry[]> {
  const { data } = await api.get<ReadingHistoryEntry[]>(
    `/favorites/${id}/history`
  );
  return data;
}

/**
 * Скачивает запись читательского дневника (PDF) по номеру записи истории.
 * Через axios, а не ссылку: нужен заголовок Authorization.
 */
export async function downloadInvoice(historyId: number): Promise<void> {
  let blob: Blob;
  try {
    const response = await api.get<Blob>(
      `/reports/documents/invoice/${historyId}/pdf`,
      { responseType: 'blob' }
    );
    blob = response.data;
  } catch (err) {
    // При responseType=blob тело ошибки тоже Blob: достаём JSON с detail.
    const data = (err as { response?: { data?: unknown } }).response?.data;
    if (data instanceof Blob) {
      try {
        (err as { response: { data: unknown } }).response.data = JSON.parse(
          await data.text()
        );
      } catch {
        /* тело не JSON — оставляем как есть */
      }
    }
    throw err;
  }
  const url = URL.createObjectURL(blob);
  const link = document.createElement('a');
  link.href = url;
  link.download = `invoice_${historyId}.pdf`;
  document.body.appendChild(link);
  link.click();
  link.remove();
  URL.revokeObjectURL(url);
}
