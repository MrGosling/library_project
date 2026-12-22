import api from '../api.js';
import type { Author, AuthorCreate, Category, Genre, ListParams, Page } from '../types.js';

export async function getAuthors(params: ListParams = {}): Promise<Author[]> {
  const { data } = await api.get<Author[]>('/authors', { params });
  return data;
}

export async function getAuthorsPage(params: ListParams = {}): Promise<Page<Author>> {
  const { data } = await api.get<Page<Author>>('/authors', { params });
  return data;
}

export async function getAuthor(id: number): Promise<Author> {
  const { data } = await api.get<Author>(`/authors/${id}`);
  return data;
}

export async function createAuthor(payload: AuthorCreate): Promise<Author> {
  const { data } = await api.post<Author>('/authors', payload);
  return data;
}

export async function getCategories(): Promise<Category[]> {
  const { data } = await api.get<Category[]>('/categories/');
  return data;
}

export async function getGenres(): Promise<Genre[]> {
  const { data } = await api.get<Genre[]>('/genres/');
  return data;
}
