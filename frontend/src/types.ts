export type PageId =
  | "overview"
  | "driver-standings"
  | "constructor-standings"
  | "drivers"
  | "teams"
  | "circuits"
  | "calendar"
  | "results"
  | "paddock"
  | "what-if"
  | "comparison"
  | "analytics"
  | "data-management";

export type PageDefinition = {
  id: PageId;
  label: string;
  description: string;
};

export type AppRoute = {
  page: PageId;
  story?: string;
  driverNumber?: number;
  comparison?: { left: string; right: string; circuit: string; view?: string; detail?: string };
  teamId?: string;
  season?: string;
  round?: number;
  circuitId?: number;
  showHistory?: boolean;
  invalidPath?: string;
};
