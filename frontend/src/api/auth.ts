import api from "./axios";

import type {
  UserCreate,
  UserLogin,
  UserResponse,
  TokenResponse,
} from "../types/auth";

// Register a new user
export const registerUser = async (
  userData: UserCreate
): Promise<UserResponse> => {
  const response = await api.post<UserResponse>(
    "/auth/register",
    userData
  );

  return response.data;
};

// Authenticate user
export const loginUser = async (
  credentials: UserLogin
): Promise<TokenResponse> => {
  const response = await api.post<TokenResponse>(
    "/auth/login",
    credentials
  );

  return response.data;
};

// Retrieve authenticated user
export const getCurrentUser = async (): Promise<UserResponse> => {
  const response = await api.get<UserResponse>("/auth/me");

  return response.data;
};