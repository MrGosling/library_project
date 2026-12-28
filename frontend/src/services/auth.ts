import api from '../api.js';
import type {
    ChangePasswordPayload,
    LoginCredentials,
    RegisterPayload,
    AuthLoginResponse,
    TokenResponse,
    User,
} from '../types.js';

export async function register(
    payload: RegisterPayload
): Promise<User> {
    const { data } = await api.post<User>(
        '/auth/register',
        payload
    );

    return data;
}

export async function login(credentials: LoginCredentials): Promise<AuthLoginResponse> {
    const { data } = await api.post<AuthLoginResponse>('/auth/login', credentials);
    return data;
}

export async function changePassword(
    payload: ChangePasswordPayload
): Promise<User> {
    const { data } = await api.post<User>(
        '/users/change-password',
        payload
    );

    return data;
}

export async function getMe(): Promise<User> {
    const { data } = await api.get<User>('/auth/me');
    return data;
}

export async function refreshToken(token: string): Promise<TokenResponse> {
    const { data } = await api.post<TokenResponse>('/users/refresh-token', { token });
    return data;
}
