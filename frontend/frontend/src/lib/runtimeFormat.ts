export const milliseconds = (value: number | null | undefined) =>
  value == null ? "—" : value.toFixed(4);
