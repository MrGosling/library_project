import { afterEach, expect, test } from 'vitest';
import { AxiosError } from 'axios';
import api, { TOKEN_KEY } from '../api';

afterEach(() => localStorage.removeItem(TOKEN_KEY));

test('Axios отправляет Bearer JWT и удаляет токен при 401', async () => {
  localStorage.setItem(TOKEN_KEY, 'jwt');

  await expect(api.get('/auth/me', {
    adapter: async (config) => {
      expect(config.headers.Authorization).toBe('Bearer jwt');
      throw new AxiosError('Unauthorized', 'ERR_BAD_REQUEST', config, undefined, {
        data: {}, status: 401, statusText: 'Unauthorized', headers: {}, config,
      });
    },
  })).rejects.toThrow('Unauthorized');

  expect(localStorage.getItem(TOKEN_KEY)).toBeNull();
});

test('запоздалый 401 старого токена не удаляет новую сессию', async () => {
  localStorage.setItem(TOKEN_KEY, 'old');
  await expect(api.get('/auth/me', {
    adapter: async (config) => {
      expect(config.headers.Authorization).toBe('Bearer old');
      localStorage.setItem(TOKEN_KEY, 'new');
      throw new AxiosError('Unauthorized', 'ERR_BAD_REQUEST', config, undefined, {
        data: {}, status: 401, statusText: 'Unauthorized', headers: {}, config,
      });
    },
  })).rejects.toThrow('Unauthorized');
  expect(localStorage.getItem(TOKEN_KEY)).toBe('new');
});
