import { apiClient } from "@/api/client";
import type { LoginPayload, RegisterPayload, TokenResponse, User } from "@/types/auth";

export async function registerRequest(payload: RegisterPayload): Promise<TokenResponse> {
  const { data } = await apiClient.post<TokenResponse>("/auth/register", payload);
  return data;
}

export async function loginRequest(payload: LoginPayload): Promise<TokenResponse> {
  const { data } = await apiClient.post<TokenResponse>("/auth/login", payload);
  return data;
}

export async function getMeRequest(): Promise<User> {
  const { data } = await apiClient.get<User>("/auth/me");
  return data;
}
