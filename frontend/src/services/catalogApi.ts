export interface PageResult<T> {
  items: T[];
  total: number;
  page: number;
  per_page: number;
  pages: number;
}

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

function buildCandidateUrls(path: string, query?: Record<string, any>): string[] {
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
  const candidates: string[] = [];

  if (cleanBase) {
    candidates.push(`${cleanBase}${normalizedPath}${qs}`);
    if (!cleanBase.endsWith('/api')) {
      candidates.push(`${cleanBase}/api${normalizedPath}${qs}`);
    }
  }

  candidates.push(`${normalizedPath}${qs}`);
  candidates.push(`/api${normalizedPath}${qs}`);
  candidates.push(`http://localhost:8000${normalizedPath}${qs}`);
  candidates.push(`http://localhost:8000/api${normalizedPath}${qs}`);

  return Array.from(new Set(candidates));
}

async function requestGet<T>(
  path: string,
  query?: Record<string, any>
): Promise<T> {
  const urls = buildCandidateUrls(path, query);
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

      lastError = new Error(`HTTP ${response.status} for ${url}`);
    } catch (error) {
      lastError = error;
    }
  }

  throw lastError instanceof Error
    ? lastError
    : new Error(`Не удалось выполнить запрос ${path}`);
}

function normalizePage<T>(
  data: any,
  page = 1,
  perPage = 10
): PageResult<T> {
  if (Array.isArray(data)) {
    const total = data.length;
    return {
      items: data,
      total,
      page,
      per_page: perPage,
      pages: Math.max(1, Math.ceil(total / perPage)),
    };
  }

  const items: T[] = Array.isArray(data?.items)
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

  const resolvedPage =
    typeof data?.page === 'number' ? data.page : page;

  const resolvedPerPage =
    typeof data?.per_page === 'number'
      ? data.per_page
      : typeof data?.size === 'number'
      ? data.size
      : perPage;

  const pages =
    typeof data?.pages === 'number'
      ? data.pages
      : typeof data?.total_pages === 'number'
      ? data.total_pages
      : Math.max(1, Math.ceil(total / resolvedPerPage));

  return {
    items,
    total,
    page: resolvedPage,
    per_page: resolvedPerPage,
    pages,
  };
}

export async function getAuthors(query?: Record<string, any>): Promise<any[]> {
  const data = await requestGet<any>('/authors', query);
  const normalized = normalizePage<any>(data, 1, 1000);
  return normalized.items;
}

export async function getAuthorsPage(
  query?: Record<string, any>
): Promise<PageResult<any>> {
  const page = Number(query?.page ?? 1) || 1;
  const perPage = Number(query?.per_page ?? query?.size ?? 10) || 10;
  const data = await requestGet<any>('/authors', query);
  return normalizePage<any>(data, page, perPage);
}

export async function getCategories(): Promise<any[]> {
  const data = await requestGet<any>('/categories');
  const normalized = normalizePage<any>(data, 1, 1000);
  return normalized.items;
}

export async function getGenres(): Promise<any[]> {
  const data = await requestGet<any>('/genres');
  const normalized = normalizePage<any>(data, 1, 1000);
  return normalized.items;
}