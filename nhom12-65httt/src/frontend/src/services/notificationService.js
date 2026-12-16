import { apiClient } from './apiClient';

export async function fetchSearchNotifications(sessionId) {
  const { data } = await apiClient.get('/api/notifications', { params: { session_id: sessionId } });
  return data;
}
