const baseUrl = process.env.EXPO_PUBLIC_API_URL || "http://127.0.0.1:8080";

export class ApiError extends Error {
  status: number;
  code: string;

  constructor(status: number, code: string, message: string) {
    super(message);
    this.status = status;
    this.code = code;
  }
}

type Options = {
  method?: string;
  token?: string | null;
  body?: unknown;
  idempotencyKey?: string;
};

export async function request<T>(path: string, options: Options = {}): Promise<T> {
  const headers: Record<string, string> = { Accept: "application/json" };
  if (options.token) headers.Authorization = `Bearer ${options.token}`;
  if (options.body !== undefined) headers["Content-Type"] = "application/json";
  if (options.idempotencyKey) headers["Idempotency-Key"] = options.idempotencyKey;
  let response: Response;
  try {
    response = await fetch(`${baseUrl}${path}`, {
      method: options.method || "GET",
      headers,
      body: options.body !== undefined ? JSON.stringify(options.body) : undefined,
    });
  } catch {
    throw new ApiError(0, "NETWORK", "The banking API is not reachable. Start it with make dev.");
  }
  const payload = await response.json().catch(() => ({}));
  if (!response.ok) {
    const error = payload.error || {};
    throw new ApiError(response.status, error.code || "HTTP_ERROR", error.message || "Request failed");
  }
  return payload as T;
}

export function idempotencyKey(prefix: string): string {
  return `${prefix}.${Date.now()}.${Math.random().toString(16).slice(2, 10)}`;
}
