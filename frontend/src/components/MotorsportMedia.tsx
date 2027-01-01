const teamColours: Record<string, string> = {
  Mercedes: "#27f4d2", Ferrari: "#e8002d", McLaren: "#ff8000", "Red Bull Racing": "#3671c6",
  "Red Bull": "#3671c6", "Racing Bulls": "#6692ff", "RB F1 Team": "#6692ff", Alpine: "#ff87bc", "Alpine F1 Team": "#ff87bc", "Haas F1 Team": "#b6babd", Audi: "#bb0a30",
  Williams: "#1868db", "Aston Martin": "#229971", Cadillac: "#b6a16b", "Cadillac F1 Team": "#b6a16b",
};

export function teamColour(team: string) {
  return teamColours[team] ?? "#6b7280";
}
