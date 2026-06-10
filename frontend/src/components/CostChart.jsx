import {
  BarChart,
  Bar,
  XAxis,
  YAxis,
  Tooltip,
  ResponsiveContainer,
  CartesianGrid,
} from "recharts";
import { useFetch } from "../hooks/useApi";

export default function CostChart() {
  const { data, loading } = useFetch("/api/metrics/cost?days=7");

  if (loading) {
    return <div className="animate-pulse h-64 bg-gray-100 rounded-lg" />;
  }

  const costs = data?.daily_costs || [];

  if (costs.length === 0) {
    return <p className="text-gray-400 text-sm text-center py-4">No cost data yet</p>;
  }

  const chartData = costs.map((c) => ({
    date: c.date,
    cost: c.total_cost_usd,
    requests: c.request_count,
  }));

  return (
    <div className="h-64">
      <ResponsiveContainer width="100%" height="100%">
        <BarChart data={chartData}>
          <CartesianGrid strokeDasharray="3 3" stroke="#f0f0f0" />
          <XAxis dataKey="date" fontSize={12} />
          <YAxis fontSize={12} tickFormatter={(v) => `$${v.toFixed(3)}`} />
          <Tooltip
            formatter={(value, name) =>
              name === "cost" ? `$${value.toFixed(5)}` : value
            }
          />
          <Bar dataKey="cost" fill="#8b5cf6" radius={[4, 4, 0, 0]} />
        </BarChart>
      </ResponsiveContainer>
    </div>
  );
}
