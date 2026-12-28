import type { User, UserRole } from '../types';

export function makeUser(role: UserRole = 'reader'): User {
  return {
    id: 1,
    username: role,
    email: role + '@example.com',
    first_name: null,
    last_name: null,
    is_active: true,
    is_superuser: role === 'admin',
    role,
    created_at: '2026-01-01T00:00:00Z',
    last_login: null,
  };
}
