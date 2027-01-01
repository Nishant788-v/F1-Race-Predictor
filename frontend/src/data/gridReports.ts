// Match the event and driver explicitly. A numeric grid value alone cannot establish a pit-lane start.
const reports = new Map([
  ["2026/6/bortoleto", "antonelli-secures-brilliant-victory-in-chaotic-monaco-grand-prix-amid-multiple-shock-retirements.27e644586K83z0NZd6efsz"],
  ["2026/9/alonso", "what-the-teams-said-race-day-in-great-britain-2026.5jSmNfGQuYUf6SCtU5iJnR"],
  ["2026/21/lawson", "2026-las-vegas-grand-prix-race-report-and-highlights-verstappen-wins-exhilarating-las-vegas-grand-prix-from-norris-and-piastri.2eeBWqekZdir9mdDVK9YVX"],
]);

export function pitLaneReport(season: string, round: number, driverId: string) {
  const slug = reports.get([season, round, driverId].join("/"));
  return slug && "https://www.formula1.com/en/latest/article/" + slug;
}
