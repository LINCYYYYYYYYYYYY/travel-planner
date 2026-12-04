import { z } from "zod";
import { errorMessage } from "./errors";

export const locationSchema = z.object({
  name: z.string(),
  state: z.string(),
  latitude: z.number(),
  longitude: z.number(),
});
export const transportOptionSchema = z.object({
  id: z.string(),
  mode: z.enum(["flight", "train", "bus", "cab", "bike"]),
  label: z.string(),
  hours: z.number(),
  per_person_min: z.number(),
  per_person_max: z.number(),
  total_min: z.number(),
  total_max: z.number(),
  note: z.string(),
});
export const tierSchema = z.enum(["budget", "comfort", "premium"]);
export const interestSchema = z.enum(["heritage", "nature", "spiritual", "adventure", "family"]);
export const staySchema = z.object({
  id: z.string(),
  name: z.string(),
  kind: z.string(),
  tier: tierSchema,
  stars: z.number().nullable(),
  per_night_min: z.number(),
  per_night_max: z.number(),
  total_min: z.number(),
  total_max: z.number(),
  rooms: z.number(),
  latitude: z.number(),
  longitude: z.number(),
  maps_url: z.string(),
  website: z.string().nullable(),
});
export const sightSchema = z.object({
  id: z.string(),
  name: z.string(),
  category: z.string(),
  summary: z.string(),
  image: z.string().nullable(),
  image_credit_name: z.string().nullable().default(null),
  image_credit_url: z.string().nullable().default(null),
  latitude: z.number(),
  longitude: z.number(),
  maps_url: z.string(),
});
const transportResponse = z.object({
  distance_km: z.number(),
  road_distance: z.boolean(),
  ai_priced: z.boolean().default(false),
  options: z.array(transportOptionSchema),
});
const staysResponse = z.object({ stays: z.array(staySchema), ai_priced: z.boolean().default(false) });
const placesResponse = z.object({
  places: z.array(sightSchema),
  weather: z.array(
    z.object({ date: z.string(), max_c: z.number(), min_c: z.number(), rain_chance: z.number().nullable() }),
  ),
});
const finalizeResponse = z.object({
  costs: z.array(z.object({ label: z.string(), min: z.number(), max: z.number() })),
  total_min: z.number(),
  total_max: z.number(),
  budget: z.number(),
  verdict: z.enum(["within", "tight", "over"]),
  days: z.array(z.object({ day: z.number(), places: z.array(sightSchema) })),
});

export const briefSchema = z.object({
  overview: z.string(),
  best_time: z.string(),
  getting_around: z.string(),
  food: z.array(z.string()),
  tips: z.array(z.string()),
  source: z.enum(["gemini", "none"]),
});
const heroSchema = z.object({ url: z.string().nullable(), credit_name: z.string(), credit_url: z.string() });

export type Brief = z.infer<typeof briefSchema>;
export type Hero = z.infer<typeof heroSchema>;
export type StaysResult = z.infer<typeof staysResponse>;
export type Location = z.infer<typeof locationSchema>;
export type TransportOption = z.infer<typeof transportOptionSchema>;
export type Tier = z.infer<typeof tierSchema>;
export type Interest = z.infer<typeof interestSchema>;
export type Stay = z.infer<typeof staySchema>;
export type Sight = z.infer<typeof sightSchema>;
export type TransportResult = z.infer<typeof transportResponse>;
export type PlacesResult = z.infer<typeof placesResponse>;
export type Finalized = z.infer<typeof finalizeResponse>;

export interface PlanRequest {
  origin: Location;
  destination: Location;
  days: number;
  travelers: number;
  budget: number;
  tier: Tier;
  transport: TransportOption | null;
  stay: Stay | null;
  places: Sight[];
  brief?: Brief | null;
}

async function post(path: string, body: unknown): Promise<Response> {
  const res = await fetch(`/api/plan${path}`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  if (!res.ok) throw new Error(errorMessage(await res.json().catch(() => null)));
  return res;
}

async function postJson<T>(schema: z.ZodType<T>, path: string, body: unknown): Promise<T> {
  return schema.parse(await (await post(path, body)).json());
}

export async function suggestPlaces(q: string): Promise<Location[]> {
  const res = await fetch(`/api/plan/suggest?q=${encodeURIComponent(q)}`);
  if (!res.ok) throw new Error(errorMessage(await res.json().catch(() => null)));
  return z.array(locationSchema).parse(await res.json());
}

export const fetchTransport = (origin: Location, destination: Location, travelers: number) =>
  postJson(transportResponse, "/transport", { origin, destination, travelers });

export const fetchStays = (destination: Location, nights: number, travelers: number) =>
  postJson(staysResponse, "/stays", { destination, nights, travelers });

export const fetchPlaces = (destination: Location, interests: Interest[]) =>
  postJson(placesResponse, "/places", { destination, interests });

export const fetchBrief = (trip: Omit<PlanRequest, "transport" | "stay" | "places" | "brief">, interests: Interest[], placeNames: string[]) =>
  postJson(briefSchema, "/brief", { ...trip, interests, place_names: placeNames });

export async function fetchHero(q: string): Promise<Hero> {
  const res = await fetch(`/api/plan/hero?q=${encodeURIComponent(q)}`);
  if (!res.ok) throw new Error(errorMessage(await res.json().catch(() => null)));
  return heroSchema.parse(await res.json());
}

export const fetchFinal = (plan: PlanRequest) => postJson(finalizeResponse, "/finalize", plan);

export async function downloadPdf(plan: PlanRequest): Promise<void> {
  const blob = await (await post("/pdf", plan)).blob();
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = `trip-${plan.destination.name.toLowerCase().replace(/[^a-z0-9]+/g, "-")}.pdf`;
  a.click();
  URL.revokeObjectURL(url);
}
