// Keep the seasonal calendar's indices, then place next year's forecast after December 31.
export function forecastChartPoints(days, rows, today) {
  const indices = new Map(days.map((day, index) => [day.key, index]));
  const available = rows
    .filter((row) => typeof row.date === "string" && row.date >= today && Number.isFinite(row.value))
    .sort((a, b) => a.date.localeCompare(b.date));
  const startYear = Number(available[0]?.date.slice(0, 4));
  const points = [];
  for (const row of available) {
    const yearOffset = Number(row.date.slice(0, 4)) - startYear;
    const dayIndex = indices.get(row.date.slice(5, 10));
    if ((yearOffset !== 0 && yearOffset !== 1) || dayIndex === undefined) continue;
    points.push({ ...row, index: dayIndex + yearOffset * days.length });
  }
  return points;
}
