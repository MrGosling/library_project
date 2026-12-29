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

export interface Category {
    id: number;
    name: string;
    description?: string | null;
}

export interface Genre {
    id: number;
    name: string;
}

export type ReadingStatus = 'want' | 'reading' | 'read' | 'abandoned';

export interface Favorite {
    id: number;
    user_id: number;
    book_id: number;
    is_read: boolean;
    status: ReadingStatus;
}

export interface ReadingHistoryEntry {
    id: number;
    favorite_id: number;
    user_id: number;
    book_id: number;
    from_status: ReadingStatus;
    to_status: ReadingStatus;
    changed_at: string;
}

export interface FavoriteCreate {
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
}

export interface LoginCredentials {
    email: string;
    password: string;
}

export interface TokenResponse {
    access_token: string;
    token_type: string;
}

export interface AuthLoginResponse extends TokenResponse {
    user: User;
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
    [key: string]: string | number | boolean | undefined;
}

export interface AuthorCreate {
    full_name: string;
    birth_year?: number | null;
    bio?: string | null;
}

// Пользователь
export type UserRole = 'reader' | 'admin';

export interface User {
    id: number;
    username: string;
    email: string;
    first_name: string | null;
    last_name: string | null;
    is_active: boolean;
    is_superuser: boolean;
    role: UserRole;
    created_at: string;
    last_login: string | null;
}

// Ответ API с пагинацией
export interface Page<T> {
    items: T[];
    total: number;
    page: number;
    per_page: number;
    total_pages: number;
}

// Направление сортировки
export type SortOrder = 'asc' | 'desc';

// Общие параметры списка
export interface PageParams {
    page?: number;
    per_page?: number;
    search?: string;
    sort_order?: SortOrder;
}

// Параметры запроса списка книг
export interface BookListParams extends PageParams {
    title?: string;
    author_id?: number;
    category_id?: number;
    genre_id?: number;
    pub_year?: number;
    pub_year_from?: number;
    pub_year_to?: number;
    sort_by?: 'id' | 'title' | 'pub_year';
}

// Параметры запроса списка авторов
export interface AuthorListParams extends PageParams {
    full_name?: string;
    birth_year?: number;
    birth_year_from?: number;
    birth_year_to?: number;
    book_id?: number;
    sort_by?: 'id' | 'full_name' | 'birth_year';
}
