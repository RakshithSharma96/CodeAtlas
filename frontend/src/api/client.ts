import axios, { AxiosError } from "axios";

const API_BASE_URL: string = import.meta.env.VITE_API_BASE_URL ?? "http://localhost:8000/api/v1";

const TOKEN_STORAGE_KEY = "aca_access_token";

export function getStoredToken(): string | null {
  return localStorage.getItem(TOKEN_STORAGE_KEY);
}

export function setStoredToken(token: string): void {
  localStorage.setItem(TOKEN_STORAGE_KEY, token);
}

export function clearStoredToken(): void {
  localStorage.removeItem(TOKEN_STORAGE_KEY);
}

export class ApiError extends Error {
  constructor(
    public status: number,
    message: string,
  ) {
    super(message);
    this.name = "ApiError";
  }
}

export const apiClient = axios.create({
  baseURL: API_BASE_URL,
  headers: {
    "Content-Type": "application/json",
  },
});


apiClient.interceptors.request.use((config) => {
  const token = getStoredToken();
  if (token) {
    config.headers.Authorization = `Bearer ${token}`;
  }
  return config;
});


apiClient.interceptors.response.use(
  (response) => response,
  (error: AxiosError<{ detail?: any }>) => {
    if (error.response) {
      let detail =
        error.response.data?.detail ?? `Request failed with status ${error.response.status}`;
      
      if (Array.isArray(detail)) {
        detail = detail.map((d) => d?.msg || JSON.stringify(d)).join(", ");
      } else if (typeof detail === "object" && detail !== null) {
        detail = JSON.stringify(detail);
      }

      return Promise.reject(new ApiError(error.response.status, String(detail)));
    }
    if (error.request) {
      return Promise.reject(
        new ApiError(0, "Could not reach the server. Check your connection and try again."),
      );
    }
    return Promise.reject(new ApiError(0, error.message));
  },
);
