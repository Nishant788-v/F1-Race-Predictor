export type PageId =
  | "overview"
  | "driver-standings"
  | "constructor-standings"
  | "drivers"
  | "teams"
  | "circuits"
  | "calendar"
  | "results"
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
  driverNumber?: number;
  teamId?: string;
  season?: string;
  round?: number;
  circuitId?: number;
  showHistory?: boolean;
  invalidPath?: string;
};
