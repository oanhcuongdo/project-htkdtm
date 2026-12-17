import axios from 'axios';

const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || '';

export const apiClient = axios.create({
  baseURL: API_BASE_URL,
  timeout: 15000,
  headers: {
    'Content-Type': 'application/json',
  },
});

apiClient.interceptors.request.use((config) => {
  const token = localStorage.getItem('smartrent_token');
  if (token) {
    config.headers.Authorization = `Bearer ${token}`;
  }
  return config;
});

apiClient.interceptors.response.use(
  (response) => response,
  (error) => {
    const status = error?.response?.status;
    const url = error?.config?.url || '';
    const isAuthEndpoint = url.includes('/api/auth/login') || url.includes('/api/auth/register');
    if (status === 401 && !isAuthEndpoint && localStorage.getItem('smartrent_token')) {
      localStorage.removeItem('smartrent_token');
      localStorage.removeItem('smartrent_user');
      window.dispatchEvent(new CustomEvent('smartrent:auth-expired'));
    }
    return Promise.reject(error);
  },
);
