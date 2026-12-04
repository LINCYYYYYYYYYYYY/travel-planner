import { z } from "zod";

const errorSchema = z.object({
  detail: z.union([z.string(), z.array(z.object({ msg: z.string() }))]),
});

/** Turns a FastAPI error body into one readable sentence. */
export function errorMessage(body: unknown): string {
  const parsed = errorSchema.safeParse(body);
  if (!parsed.success) return "Something went wrong. Try again.";
  const { detail } = parsed.data;
  return typeof detail === "string" ? detail : detail.map((d) => d.msg).join(". ");
}
