import axios, { AxiosError, InternalAxiosRequestConfig } from 'axios';
import Cookies from 'js-cookie';
import type {
  AuthResponse, User, Patient, Appointment, Prescription,
  Medicine, Notification, AccessLogEntry, ChatResponse, DashboardStats,
} from '@/types';

const API_BASE = process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000';
const AUTH_BASE = process.env.NEXT_PUBLIC_AUTH_URL || 'http://localhost:8001';

const api = axios.create({ baseURL: API_BASE, timeout: 60000 });
const authApi = axios.create({ baseURL: AUTH_BASE, timeout: 15000 });

api.interceptors.request.use((config: InternalAxiosRequestConfig) => {
  const token = Cookies.get('access_token');
  if (token && config.headers) {
    config.headers.Authorization = `Bearer ${token}`;
  }
  return config;
});

api.interceptors.response.use(
  (res) => res,
  async (error: AxiosError) => {
    if (error.response?.status === 401) {
      const refreshToken = Cookies.get('refresh_token');
      if (refreshToken) {
        try {
          const { data } = await axios.post(`${AUTH_BASE}/api/v1/auth/refresh`, {
            refresh_token: refreshToken,
          });
          Cookies.set('access_token', data.access_token, { expires: 15 / 1440 });
          Cookies.set('refresh_token', data.refresh_token, { expires: 7 });
          if (error.config?.headers) {
            error.config.headers.Authorization = `Bearer ${data.access_token}`;
          }
          return api.request(error.config!);
        } catch {
          Cookies.remove('access_token');
          Cookies.remove('refresh_token');
          Cookies.remove('user');
          window.location.href = '/login';
        }
      } else {
        window.location.href = '/login';
      }
    }
    return Promise.reject(error);
  }
);

// Auth
export const auth = {
  login: async (email: string, password: string, tenantId: string): Promise<AuthResponse> => {
    const { data } = await authApi.post('/api/v1/auth/login', {
      email, password, tenant_id: tenantId,
    });
    return data;
  },
  verifyMfa: async (userId: string, code: string): Promise<AuthResponse> => {
    const { data } = await authApi.post('/api/v1/auth/mfa/verify', {
      user_id: userId, code,
    });
    return data;
  },
  logout: () => {
    Cookies.remove('access_token');
    Cookies.remove('refresh_token');
    Cookies.remove('user');
  },
};

// Patients
export const patients = {
  list: async (search?: string) => {
    const params = search ? { search } : {};
    const { data } = await api.get('/api/v1/patients/', { params });
    return data as Patient[];
  },
  get: async (id: string) => {
    const { data } = await api.get(`/api/v1/patients/${id}`);
    return data as Patient;
  },
  create: async (patient: Partial<Patient>) => {
    const { data } = await api.post('/api/v1/patients/', patient);
    return data;
  },
  update: async (id: string, patient: Partial<Patient>) => {
    const { data } = await api.put(`/api/v1/patients/${id}`, patient);
    return data;
  },
};

// Appointments
export const appointments = {
  list: async (params?: Record<string, string>) => {
    const { data } = await api.get('/api/v1/appointments/', { params });
    return data as Appointment[];
  },
  get: async (id: string) => {
    const { data } = await api.get(`/api/v1/appointments/${id}`);
    return data as Appointment;
  },
  create: async (appt: Partial<Appointment>) => {
    const { data } = await api.post('/api/v1/appointments/', appt);
    return data;
  },
  update: async (id: string, appt: Partial<Appointment>) => {
    const { data } = await api.put(`/api/v1/appointments/${id}`, appt);
    return data;
  },
};

// Prescriptions
export const prescriptions = {
  list: async (params?: Record<string, string>) => {
    const { data } = await api.get('/api/v1/prescriptions/', { params });
    return data as Prescription[];
  },
  create: async (rx: Partial<Prescription>) => {
    const { data } = await api.post('/api/v1/prescriptions/', rx);
    return data;
  },
};

// Medicines
export const medicines = {
  list: async (search?: string) => {
    const params = search ? { search } : {};
    const { data } = await api.get('/api/v1/medicines/', { params });
    return data as Medicine[];
  },
  create: async (med: Partial<Medicine>) => {
    const { data } = await api.post('/api/v1/medicines/', med);
    return data;
  },
  update: async (id: string, med: Partial<Medicine>) => {
    const { data } = await api.put(`/api/v1/medicines/${id}`, med);
    return data;
  },
};

// Notifications
export const notifications = {
  list: async () => {
    const { data } = await api.get('/api/v1/notifications/');
    return data as Notification[];
  },
  markRead: async (id: string) => {
    await api.put(`/api/v1/notifications/${id}/read`);
  },
};

// Access Log
export const accessLog = {
  list: async (params?: Record<string, string>) => {
    const { data } = await api.get('/api/v1/access-log/', { params });
    return data as AccessLogEntry[];
  },
};

// AI Chat
export const aiChat = {
  send: async (message: string, sessionType: string = 'patient_chatbot') => {
    const { data } = await api.post('/api/v1/ai/chat', {
      message, session_type: sessionType,
    });
    return data as ChatResponse;
  },
};

// Dashboard Stats
export const dashboard = {
  stats: async () => {
    const { data } = await api.get('/api/v1/dashboard/stats');
    return data as DashboardStats;
  },
};

export default api;
