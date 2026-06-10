import { useFetch } from "../hooks/useApi";

export default function TraceTable() {
  const { data, loading } = useFetch("/api/metrics/traces?limit=20");

  if (loading) {
    return <div className="animate-pulse h-48 bg-gray-100 rounded-lg" />;
  }

  const traces = data?.traces || [];

  if (traces.length === 0) {
    return <p className="text-gray-400 text-sm text-center py-4">No traces yet</p>;
  }

  return (
    <div className="overflow-x-auto">
      <table className="w-full text-sm">
        <thead>
          <tr className="border-b text-left text-gray-500">
            <th className="pb-2 font-medium">Question</th>
            <th className="pb-2 font-medium">Model</th>
            <th className="pb-2 font-medium">Latency</th>
            <th className="pb-2 font-medium">Tokens</th>
            <th className="pb-2 font-medium">Cost</th>
            <th className="pb-2 font-medium">Cache</th>
            <th className="pb-2 font-medium">Time</th>
          </tr>
        </thead>
        <tbody className="divide-y">
          {traces.map((trace) => (
            <tr key={trace.id} className="hover:bg-gray-50">
              <td className="py-2 max-w-[200px] truncate text-gray-800">
                {trace.question}
              </td>
              <td className="py-2 text-gray-600">{trace.model}</td>
              <td className="py-2 text-gray-600">{trace.latency_ms}ms</td>
              <td className="py-2 text-gray-600">
                {(trace.tokens_in || 0) + (trace.tokens_out || 0)}
              </td>
              <td className="py-2 text-gray-600">
                ${trace.cost_usd?.toFixed(5) || "0"}
              </td>
              <td className="py-2">
                {trace.cache_hit ? (
                  <span className="text-green-600 font-medium">Hit</span>
                ) : (
                  <span className="text-gray-400">Miss</span>
                )}
              </td>
              <td className="py-2 text-gray-400 text-xs">
                {new Date(trace.created_at).toLocaleTimeString()}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
