import { z } from "zod";

export const stopSchema = z.object({
  id: z.number(),
  day: z.number(),
  position: z.number(),
  name: z.string(),
  latitude: z.number(),
  longitude: z.number(),
  note: z.string(),
});
export const expenseSchema = z.object({
  id: z.number(),
  amount: z.number(),
  category: z.string(),
  spent_on: z.string(),
});
export const tripSummarySchema = z.object({
  id: z.number(),
  title: z.string(),
  destination: z.string(),
  start_date: z.string(),
  end_date: z.string(),
  budget: z.number(),
});
export const tripSchema = tripSummarySchema.extend({
  share_token: z.string().nullable(),
  stops: z.array(stopSchema),
  expenses: z.array(expenseSchema),
});
export const sharedTripSchema = tripSummarySchema
  .omit({ id: true, budget: true })
  .extend({ stops: z.array(stopSchema) });
export const tokenSchema = z.object({ access_token: z.string() });
export const shareSchema = z.object({ share_token: z.string() });
export const placesSchema = z.array(
  z.object({ name: z.string(), latitude: z.number(), longitude: z.number() }),
);
export const forecastSchema = z.array(
  z.object({
    date: z.string(),
    max_c: z.number(),
    min_c: z.number(),
    rain_chance: z.number().nullable(),
  }),
);

export type Stop = z.infer<typeof stopSchema>;
export type Trip = z.infer<typeof tripSchema>;
export type TripSummary = z.infer<typeof tripSummarySchema>;
export type Place = z.infer<typeof placesSchema>[number];
export type Forecast = z.infer<typeof forecastSchema>;

const TOKEN_KEY = "travel-token";
export const getToken = (): string | null => localStorage.getItem(TOKEN_KEY);
export const setToken = (token: string): void => localStorage.setItem(TOKEN_KEY, token);
export const clearToken = (): void => localStorage.removeItem(TOKEN_KEY);

const errorSchema = z.object({
  detail: z.union([z.string(), z.array(z.object({ msg: z.string() }))]),
});

export function errorMessage(body: unknown): string {
  const parsed = errorSchema.safeParse(body);
  if (!parsed.success) return "Something went wrong. Try again.";
  const { detail } = parsed.data;
  return typeof detail === "string" ? detail : detail.map((d) => d.msg).join(". ");
}

async function send(path: string, method: string, body?: unknown): Promise<unknown> {
  const token = getToken();
  const headers: Record<string, string> = {};
  if (token) headers.Authorization = `Bearer ${token}`;
  if (body !== undefined) headers["Content-Type"] = "application/json";
  const res = await fetch(`/api${path}`, {
    method,
    headers,
    body: body === undefined ? undefined : JSON.stringify(body),
  });
  const data: unknown = res.status === 204 ? null : await res.json().catch(() => null);
  if (!res.ok) {
    if (res.status === 401 && token) {
      clearToken();
      window.location.assign("/");
    }
    throw new Error(errorMessage(data));
  }
  return data;
}

export async function api<T>(
  schema: z.ZodType<T>,
  path: string,
  method = "GET",
  body?: unknown,
): Promise<T> {
  return schema.parse(await send(path, method, body));
}

export async function apiVoid(path: string, method: string): Promise<void> {
  await send(path, method);
}
