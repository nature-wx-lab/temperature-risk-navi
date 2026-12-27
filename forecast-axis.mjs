// Keep the seasonal calendar's indices, then place next year's forecast after December 31.
export function forecastChartPoints(days, rows, reportDate, today) {
  const indices = new Map(days.map((day, index) => [day.key, index]));
  const reportYear = Number((reportDate || rows[0]?.date)?.slice(0, 4));
  const points = [];
  for (const row of rows) {
    if (typeof row.date !== "string" || row.date < today || !Number.isFinite(row.value)) continue;
    const yearOffset = Number(row.date.slice(0, 4)) - reportYear;
    const dayIndex = indices.get(row.date.slice(5, 10));
    if ((yearOffset !== 0 && yearOffset !== 1) || dayIndex === undefined) continue;
    points.push({ ...row, index: dayIndex + yearOffset * days.length });
  }
  return points.sort((a, b) => a.index - b.index);
}
