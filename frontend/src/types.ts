/** Типы данных API библиотеки. Поля соответствуют backend/schemas/*.py. */
export interface Book {
  id: number;
  title: string;
  pub_year: number;
  author_id: number;
  description?: string | null;
}

export interface BookCreate {
  title: string;
  pub_year: number;
  author_id: number;
  description?: string | null;
}

export interface Author {
  id: number;
  full_name: string;
  birth_year?: number | null;
  bio?: string | null;
  created_at?: string;
  updated_at?: string;
}

export interface Page<T> {
  items: T[];
  total: number;
  page: number;
  per_page: number;
  total_pages: number;
}

export interface Category {
  id: number;
  name: string;
  description?: string | null;
}

export interface Genre {
  id: number;
  name: string;
}

export interface Favorite {
  id: number;
  user_id: number;
  book_id: number;
  is_read: boolean;
}

export interface FavoriteCreate {
  user_id: number;
  book_id: number;
  is_read?: boolean;
}

export interface Review {
  id: number;
  rating: number;
  text: string | null;
  book_id: number;
  user_id: number;
}

export interface ReviewCreate {
  rating: number;
  text: string | null;
  book_id: number;
  user_id: number;
}

export interface LoginCredentials {
  username: string;
  password: string;
}

export interface TokenResponse {
  access_token: string;
  token_type: string;
}

export interface RegisterPayload {
  username: string;
  email: string;
  first_name: string | null;
  last_name: string | null;
  password: string;
}

export interface ChangePasswordPayload {
  username: string;
  old_password: string;
  new_password: string;
}

export interface ListParams {
  [key: string]:
    | string
    | number
    | boolean
    | string[]
    | number[]
    | undefined;
}

export interface AuthorCreate {
  full_name: string;
  birth_year?: number | null;
  bio?: string | null;
}
