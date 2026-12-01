import type { ReactNode } from "react";

type MetricCardProps = {
  label: string;
  value: string | number;
  detail: string;
  icon: ReactNode;
  accent?: "red" | "neutral" | "green";
};

export function MetricCard({ label, value, detail, icon, accent = "neutral" }: MetricCardProps) {
  return (
    <article className={`metric-card metric-${accent}`}>
      <div className="metric-icon">{icon}</div>
      <p>{label}</p>
      <strong>{value}</strong>
      <span>{detail}</span>
    </article>
  );
}
