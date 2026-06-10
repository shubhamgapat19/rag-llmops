import { Activity, Clock, DollarSign, Zap } from "lucide-react";
import { useFetch } from "../hooks/useApi";

export default function MetricsCards() {
  const { data, loading } = useFetch("/api/metrics/overview");

  if (loading || !data) {
    return (
      <div className="grid grid-cols-1 md:grid-cols-4 gap-4">
        {[...Array(4)].map((_, i) => (
          <div key={i} className="bg-white rounded-lg border p-4 animate-pulse h-24" />
        ))}
      </div>
    );
  }

  const cards = [
    {
      label: "Total Requests",
      value: data.total_requests?.toLocaleString() || "0",
      icon: Activity,
      color: "text-blue-600 bg-blue-50",
    },
    {
      label: "Avg Latency",
      value: `${data.avg_latency_ms?.toFixed(0) || 0}ms`,
      icon: Clock,
      color: "text-orange-600 bg-orange-50",
    },
    {
      label: "Cache Hit Rate",
      value: `${((data.cache_hit_rate || 0) * 100).toFixed(1)}%`,
      icon: Zap,
      color: "text-green-600 bg-green-50",
    },
    {
      label: "Total Cost",
      value: `$${data.total_cost_usd?.toFixed(4) || "0.00"}`,
      icon: DollarSign,
      color: "text-purple-600 bg-purple-50",
    },
  ];

  return (
    <div className="grid grid-cols-1 md:grid-cols-4 gap-4">
      {cards.map(({ label, value, icon: Icon, color }) => (
        <div key={label} className="bg-white rounded-lg border p-4 shadow-sm">
          <div className="flex items-center gap-3">
            <div className={`p-2 rounded-lg ${color}`}>
              <Icon className="w-5 h-5" />
            </div>
            <div>
              <p className="text-xs text-gray-500">{label}</p>
              <p className="text-xl font-semibold text-gray-800">{value}</p>
            </div>
          </div>
        </div>
      ))}
    </div>
  );
}
