import axios from "axios";

const rawBaseUrl = import.meta.env.VITE_API_URL as string | undefined;
const PROD_BACKEND_URL = "https://uni-tt-backend.onrender.com/api";
const baseURL = rawBaseUrl
  ? rawBaseUrl.replace(/\/+$/, "")
  : import.meta.env.DEV
  ? "/api"
  : PROD_BACKEND_URL;

const api = axios.create({
  baseURL,
  timeout: 60000,
});

api.interceptors.request.use((config) => {
  const token = localStorage.getItem("tt_token");
  if (token) {
    config.headers.Authorization = `Bearer ${token}`;
  }
  return config;
});

api.interceptors.response.use(
  (res) => res,
  (err) => {
    if (err.response?.status === 401) {
      localStorage.removeItem("tt_token");
      localStorage.removeItem("tt_user");
    }
    return Promise.reject(err);
  }
);

export async function downloadFile(url: string, filename: string) {
  const res = await api.get(url, { responseType: "blob" });
  const blobUrl = window.URL.createObjectURL(new Blob([res.data]));
  const link = document.createElement("a");
  link.href = blobUrl;
  link.setAttribute("download", filename);
  document.body.appendChild(link);
  link.click();
  link.remove();
  window.URL.revokeObjectURL(blobUrl);
}

export default api;
