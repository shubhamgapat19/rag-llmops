import { useFetch } from "../hooks/useApi";
import { CircleCheck, CircleX, Loader2 } from "lucide-react";

export default function ModelStatus() {
  const { data, loading } = useFetch("/api/admin/models/status");

  if (loading) {
    return <div className="animate-pulse h-32 bg-gray-100 rounded-lg" />;
  }

  const models = data?.models || [];

  return (
    <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
      {models.map((model) => (
        <div
          key={model.name}
          className="bg-white rounded-lg border p-4 shadow-sm"
        >
          <div className="flex items-center justify-between">
            <h4 className="font-medium text-gray-800">{model.name}</h4>
            <StatusIcon healthy={model.healthy} />
          </div>
          <p className="text-xs text-gray-500 mt-1">Priority: {model.priority}</p>
          {model.error && (
            <p className="text-xs text-red-500 mt-1 truncate">{model.error}</p>
          )}
        </div>
      ))}
    </div>
  );
}

function StatusIcon({ healthy }) {
  if (healthy === undefined) return <Loader2 className="w-5 h-5 text-gray-400 animate-spin" />;
  if (healthy) return <CircleCheck className="w-5 h-5 text-green-500" />;
  return <CircleX className="w-5 h-5 text-red-500" />;
}
