import api from '../api.js';
import type { Book, BookCreate, ListParams } from '../types.js';

function serializeListParams(params: Record<string, unknown>): string {
  const searchParams = new URLSearchParams();

  Object.entries(params).forEach(([key, value]) => {
    if (value === undefined || value === null || value === '') return;

    if (Array.isArray(value)) {
      value.forEach((item) => searchParams.append(key, String(item)));
      return;
    }

    searchParams.append(key, String(value));
  });

  return searchParams.toString();
}

export async function getBooks(params: ListParams = {}): Promise<Book[]> {
  const { data } = await api.get<Book[]>('/books', {
    params,
    paramsSerializer: { serialize: serializeListParams },
  });
  return data;
}

export async function getBook(id: number): Promise<Book> {
  const { data } = await api.get<Book>(`/books/${id}`);
  return data;
}

export async function createBook(payload: BookCreate): Promise<Book> {
  const { data } = await api.post<Book>('/books', payload);
  return data;
}

export async function deleteBook(id: number): Promise<void> {
  await api.delete(`/books/${id}`);
}
