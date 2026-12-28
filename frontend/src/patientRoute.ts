export const patientCollection = "/api/patients/";

export function directoryUrl(query: string, page: number) {
  const params = new URLSearchParams({ page: String(page), limit: "10" });
  const term = query.trim();
  if (term) params.set("q", term);
  return patientCollection + (term ? "search" : "") + "?" + params;
}
