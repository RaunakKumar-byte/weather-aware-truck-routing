async function readJson(response) {
  try {
    return await response.json();
  } catch {
    return null;
  }
}

function describe(data, status) {
  if (data?.fields) {
    return Object.entries(data.fields)
      .map(([field, msgs]) => `${field}: ${[].concat(msgs).join(" ")}`)
      .join(" ");
  }
  return data?.error || `Request failed (${status}).`;
}

export async function searchPlaces(query, signal) {
  const res = await fetch(`/api/geocode?q=${encodeURIComponent(query)}`, { signal });
  const data = await readJson(res);
  if (!res.ok) throw new Error(describe(data, res.status));
  return data.results;
}

export async function analyzeTrip(payload, signal) {
  const res = await fetch("/api/analyze", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
    signal,
  });
  const data = await readJson(res);
  if (!res.ok) throw new Error(describe(data, res.status));
  return data;
}
