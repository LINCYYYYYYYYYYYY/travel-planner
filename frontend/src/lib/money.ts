/** Indian digit grouping: 1234567 -> "₹12,34,567". */
export function inr(value: number): string {
  const s = Math.round(Math.abs(value)).toString();
  const tail = s.slice(-3);
  let head = s.slice(0, -3);
  const groups: string[] = [];
  while (head.length > 2) {
    groups.unshift(head.slice(-2));
    head = head.slice(0, -2);
  }
  if (head) groups.unshift(head);
  return `${value < 0 ? "-" : ""}₹${[...groups, tail].join(",")}`;
}

export const inrRange = (lo: number, hi: number): string =>
  lo === hi ? inr(lo) : `${inr(lo)} to ${inr(hi)}`;

export function hoursLabel(h: number): string {
  const whole = Math.floor(h);
  const mins = Math.round((h - whole) * 60);
  return mins === 0 ? `${whole} h` : `${whole} h ${mins} m`;
}

/** Midpoint of the cost range, used for the running total. */
export const mid = (lo: number, hi: number): number => Math.round((lo + hi) / 2);
