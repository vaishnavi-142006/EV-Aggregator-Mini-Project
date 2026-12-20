import { api } from './api';

export const authApi = {
  me: () => api.get('/auth/me').then((r) => r.data.data),
  login: (payload: { email: string; password: string }) =>
    api.post('/auth/login', payload).then((r) => r.data.data),
  demoLogin: (role: 'ev_user' | 'charging_host' | 'admin') =>
    api.post('/auth/demo-login', { role }).then((r) => r.data.data),
  registerUser: (payload: Record<string, unknown>) =>
    api.post('/auth/register', payload).then((r) => r.data.data),
  registerHost: (payload: Record<string, unknown>) =>
    api.post('/auth/register-host', payload).then((r) => r.data.data),
  logout: () => api.post('/auth/logout').then((r) => r.data),
  updateProfile: (payload: Record<string, unknown>) =>
    api.patch('/auth/me', payload).then((r) => r.data.data),
  changePassword: (payload: Record<string, unknown>) =>
    api.post('/auth/change-password', payload).then((r) => r.data),
  forgotPassword: (email: string) => api.post('/auth/forgot-password', { email }).then((r) => r.data),
  resetPassword: (payload: Record<string, unknown>) =>
    api.post('/auth/reset-password', payload).then((r) => r.data),
  verifyEmail: (token: string) => api.post('/auth/verify-email', { token }).then((r) => r.data),
  deactivate: () => api.post('/auth/deactivate').then((r) => r.data),
};

export const dashboardApi = {
  user: () => api.get('/dashboards/user').then((r) => r.data.data),
  host: () => api.get('/dashboards/host').then((r) => r.data.data),
};

export const vehicleApi = {
  list: () => api.get('/vehicles').then((r) => r.data.data),
  create: (payload: Record<string, unknown>) => api.post('/vehicles', payload).then((r) => r.data.data),
  update: (id: number, payload: Record<string, unknown>) =>
    api.patch(`/vehicles/${id}`, payload).then((r) => r.data.data),
  remove: (id: number) => api.delete(`/vehicles/${id}`).then((r) => r.data),
};

export const stationApi = {
  publicStats: () => api.get('/stations/public-stats').then((r) => r.data.data),
  discover: (params: Record<string, unknown>) => api.get('/stations', { params }).then((r) => r.data.data),
  detail: (id: number, params?: Record<string, unknown>) =>
    api.get(`/stations/${id}`, { params }).then((r) => r.data.data),
  hostMine: () => api.get('/stations/host/mine').then((r) => r.data.data),
  create: (payload: Record<string, unknown>) => api.post('/stations', payload).then((r) => r.data.data),
  update: (id: number, payload: Record<string, unknown>) =>
    api.patch(`/stations/${id}`, payload).then((r) => r.data.data),
  remove: (id: number) => api.delete(`/stations/${id}`).then((r) => r.data),
  saveSchedule: (id: number, rules: unknown[]) =>
    api.put(`/stations/${id}/schedule`, rules).then((r) => r.data.data),
};

export const bookingApi = {
  slots: (stationId: number, slotDate: string, connectorId?: number, duration = 60) =>
    api
      .get(`/bookings/stations/${stationId}/slots`, {
        params: { slot_date: slotDate, connector_id: connectorId, duration },
      })
      .then((r) => r.data.data),
  create: (payload: Record<string, unknown>) => api.post('/bookings', payload).then((r) => r.data.data),
  mine: (statusFilter?: string) =>
    api.get('/bookings/mine', { params: { status_filter: statusFilter } }).then((r) => r.data.data),
  hostList: (statusFilter?: string) =>
    api.get('/bookings/host', { params: { status_filter: statusFilter } }).then((r) => r.data.data),
  accept: (id: number, remarks?: string) =>
    api.post(`/bookings/${id}/accept`, { remarks }).then((r) => r.data.data),
  reject: (id: number, remarks?: string) =>
    api.post(`/bookings/${id}/reject`, { remarks }).then((r) => r.data.data),
  cancel: (id: number, remarks?: string) =>
    api.post(`/bookings/${id}/cancel`, { remarks }).then((r) => r.data.data),
};

export const calculatorApi = {
  estimate: (payload: Record<string, unknown>) =>
    api.post('/calculator/estimate', payload).then((r) => r.data.data),
};

export const sessionApi = {
  mine: () => api.get('/sessions/mine').then((r) => r.data.data),
  hostList: () => api.get('/sessions/host').then((r) => r.data.data),
  start: (bookingId: number) =>
    api.post('/sessions/start', { booking_id: bookingId }).then((r) => r.data.data),
  get: (id: number) => api.get(`/sessions/${id}`).then((r) => r.data.data),
  fastForward: (id: number, minutes: number) =>
    api.post(`/sessions/${id}/fast-forward`, { minutes }).then((r) => r.data.data),
  stop: (id: number) => api.post(`/sessions/${id}/stop`).then((r) => r.data.data),
};

export const paymentApi = {
  pay: (payload: Record<string, unknown>) => api.post('/payments', payload).then((r) => r.data.data),
  mine: () => api.get('/payments/mine').then((r) => r.data.data),
  hostList: () => api.get('/payments/host').then((r) => r.data.data),
  receiptUrl: (id: number) => `/api/v1/payments/${id}/receipt.pdf`,
};

export const earningsApi = {
  summary: (period: string) => api.get('/earnings/summary', { params: { period } }).then((r) => r.data.data),
  csvUrl: () => '/api/v1/earnings/export/csv',
  pdfUrl: () => '/api/v1/earnings/export/pdf',
};

export const hostApi = {
  profile: () => api.get('/hosts/me').then((r) => r.data.data),
  updateProfile: (payload: Record<string, unknown>) =>
    api.patch('/hosts/me', payload).then((r) => r.data.data),
  verifications: () => api.get('/hosts/verification').then((r) => r.data.data),
  submitVerification: (payload: Record<string, unknown>) =>
    api.post('/hosts/verification', payload).then((r) => r.data.data),
  uploadDocument: (verificationId: number, formData: FormData) =>
    api
      .post(`/hosts/verification/${verificationId}/documents`, formData, {
        headers: { 'Content-Type': 'multipart/form-data' },
      })
      .then((r) => r.data.data),
};

export const reviewApi = {
  stationReviews: (stationId: number) => api.get(`/reviews/station/${stationId}`).then((r) => r.data.data),
  stationSummary: (stationId: number) =>
    api.get(`/reviews/station/${stationId}/summary`).then((r) => r.data.data),
  mine: () => api.get('/reviews/mine').then((r) => r.data.data),
  submit: (payload: { booking_id: number; rating: number; comment?: string }) =>
    api.post('/reviews', payload).then((r) => r.data.data),
  report: (reviewId: number, reason: string) =>
    api.post(`/reviews/${reviewId}/report`, { reason }).then((r) => r.data),
};

export const favoriteApi = {
  list: () => api.get('/favorites').then((r) => r.data.data),
  toggle: (stationId: number) => api.post(`/favorites/${stationId}/toggle`).then((r) => r.data.data),
};

export const notificationApi = {
  list: () => api.get('/notifications').then((r) => r.data.data),
  markRead: (id: number) => api.post(`/notifications/${id}/read`).then((r) => r.data),
  markAllRead: () => api.post('/notifications/read-all').then((r) => r.data),
  clear: () => api.delete('/notifications/clear').then((r) => r.data),
  getPrefs: () => api.get('/notifications/preferences').then((r) => r.data.data),
  updatePrefs: (payload: Record<string, boolean>) =>
    api.patch('/notifications/preferences', payload).then((r) => r.data.data),
};

export const recommendationApi = {
  get: (params: Record<string, unknown>) => api.get('/recommendations', { params }).then((r) => r.data.data),
};

export const pricingApi = {
  hostOverview: () => api.get('/pricing/host/overview').then((r) => r.data.data),
  updateSettings: (stationId: number, payload: Record<string, unknown>) =>
    api.patch(`/pricing/stations/${stationId}/settings`, payload).then((r) => r.data.data),
  applyPrice: (stationId: number, payload: { new_price_per_kwh: number; reason: string }) =>
    api.post(`/pricing/stations/${stationId}/apply`, payload).then((r) => r.data.data),
};

export const mlApi = {
  forecast: (params: Record<string, unknown>) =>
    api.get('/ml/demand-forecast', { params }).then((r) => r.data.data),
  retrain: () => api.post('/ml/retrain').then((r) => r.data.data),
};

export const energyApi = {
  user: (period: string) => api.get('/energy/user', { params: { period } }).then((r) => r.data.data),
  host: (period: string) => api.get('/energy/host', { params: { period } }).then((r) => r.data.data),
};

export const assistantApi = {
  suggestions: () => api.get('/assistant/suggestions').then((r) => r.data.data),
  history: (conversationId?: number) =>
    api.get('/assistant/history', { params: { conversation_id: conversationId } }).then((r) => r.data.data),
  chat: (payload: {
    lat?: number;
    lon?: number;
    message: string;
    language: 'en' | 'kn' | 'hi';
    conversation_id?: number | null;
  }) => api.post('/assistant/chat', payload).then((r) => r.data.data),
  clear: () => api.delete('/assistant/history').then((r) => r.data),
};

export const supportApi = {
  list: () => api.get('/support/tickets').then((r) => r.data.data),
  create: (payload: { subject: string; category: string; description: string }) =>
    api.post('/support/tickets', payload).then((r) => r.data.data),
};

export const adminApi = {
  dashboard: () => api.get('/admin/dashboard').then((r) => r.data.data),
  users: (role?: string) => api.get('/admin/users', { params: { role } }).then((r) => r.data.data),
  suspendUser: (id: number, suspended: boolean, reason?: string) =>
    api.post(`/admin/users/${id}/suspend`, { suspended, reason }).then((r) => r.data),
  verifications: (statusFilter?: string) =>
    api.get('/admin/verifications', { params: { status_filter: statusFilter } }).then((r) => r.data.data),
  decideVerification: (
    id: number,
    decision: string,
    remarks?: string,
    evidence?: { identity_document_id: number; charger_photo_id: number },
  ) =>
    api.post(`/admin/verifications/${id}/decision`, { decision, remarks, ...evidence }).then((r) => r.data),
  stations: () => api.get('/admin/stations').then((r) => r.data.data),
  toggleStation: (id: number) => api.post(`/admin/stations/${id}/toggle-active`).then((r) => r.data),
  bookings: () => api.get('/admin/bookings').then((r) => r.data.data),
  payments: () => api.get('/admin/payments').then((r) => r.data.data),
  refund: (paymentId: number, reason: string) =>
    api.post(`/admin/payments/${paymentId}/refund`, { reason }).then((r) => r.data.data),
  reviews: () => api.get('/admin/reviews').then((r) => r.data.data),
  moderateReview: (id: number, is_hidden: boolean, moderation_note?: string) =>
    api.post(`/admin/reviews/${id}/moderate`, { is_hidden, moderation_note }).then((r) => r.data),
  tickets: () => api.get('/admin/tickets').then((r) => r.data.data),
  updateTicket: (id: number, status: string, admin_response?: string) =>
    api.patch(`/admin/tickets/${id}`, { status, admin_response }).then((r) => r.data),
  auditLogs: () => api.get('/admin/audit-logs').then((r) => r.data.data),
  settings: () => api.get('/admin/settings').then((r) => r.data.data),
  saveSetting: (payload: { setting_key: string; setting_value: string; description?: string }) =>
    api.put('/admin/settings', payload).then((r) => r.data),
};
