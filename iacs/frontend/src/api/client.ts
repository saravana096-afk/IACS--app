import axios from "axios";
import keycloak from "../auth/keycloak";

const client = axios.create({
  baseURL: import.meta.env.VITE_API_URL ?? "http://localhost:8000/api",
});

client.interceptors.request.use(async (config) => {
  try {
    await keycloak.updateToken(30);
    if (keycloak.token) {
      config.headers.Authorization = `Bearer ${keycloak.token}`;
    }
  } catch {
    // Token refresh failed — Keycloak will redirect to login
  }
  return config;
});

export default client;
