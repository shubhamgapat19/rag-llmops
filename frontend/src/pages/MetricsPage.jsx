import { BarChart3 } from "lucide-react";
import MetricsCards from "../components/MetricsCards";
import TraceTable from "../components/TraceTable";
import CostChart from "../components/CostChart";

export default function MetricsPage() {
  return (
    <div className="space-y-6">
      <h1 className="text-2xl font-bold text-gray-800 flex items-center gap-2">
        <BarChart3 className="w-6 h-6 text-primary-600" />
        Metrics & Observability
      </h1>

      {/* Overview Cards */}
      <MetricsCards />

      {/* Cost Chart */}
      <div className="bg-white rounded-lg border p-6 shadow-sm">
        <h2 className="text-lg font-semibold text-gray-800 mb-4">
          Daily Cost (Last 7 Days)
        </h2>
        <CostChart />
      </div>

      {/* Trace Table */}
      <div className="bg-white rounded-lg border p-6 shadow-sm">
        <h2 className="text-lg font-semibold text-gray-800 mb-4">
          Recent Traces
        </h2>
        <TraceTable />
      </div>
    </div>
  );
}
