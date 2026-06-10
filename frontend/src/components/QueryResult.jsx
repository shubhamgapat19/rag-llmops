import { Clock, Cpu, Database, Zap } from "lucide-react";

export default function QueryResult({ result }) {
  if (!result) return null;

  return (
    <div className="mt-6 space-y-4">
      {/* Answer */}
      <div className="bg-white rounded-lg border p-6 shadow-sm">
        <h3 className="text-sm font-medium text-gray-500 mb-2">Answer</h3>
        <p className="text-gray-800 whitespace-pre-wrap leading-relaxed">
          {result.answer}
        </p>
      </div>

      {/* Metadata badges */}
      <div className="flex flex-wrap gap-3">
        <Badge icon={Cpu} label="Model" value={result.model} />
        <Badge
          icon={Clock}
          label="Latency"
          value={`${result.latency_ms}ms`}
        />
        <Badge
          icon={Zap}
          label="Cached"
          value={result.cached ? "Yes" : "No"}
          color={result.cached ? "green" : "gray"}
        />
        <Badge icon={Database} label="Sources" value={result.sources?.length || 0} />
      </div>

      {/* Sources */}
      {result.sources?.length > 0 && (
        <div className="bg-white rounded-lg border p-4 shadow-sm">
          <h3 className="text-sm font-medium text-gray-500 mb-3">
            Retrieved Sources
          </h3>
          <div className="space-y-3">
            {result.sources.map((source, i) => (
              <div key={i} className="p-3 bg-gray-50 rounded border-l-4 border-primary-400">
                <p className="text-sm text-gray-700 line-clamp-3">
                  {source.text}
                </p>
                <p className="text-xs text-gray-400 mt-1">
                  Score: {source.score?.toFixed(3)} | Doc: {source.document_id?.slice(0, 8)}...
                </p>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}

function Badge({ icon: Icon, label, value, color = "blue" }) {
  const colorMap = {
    blue: "bg-blue-50 text-blue-700",
    green: "bg-green-50 text-green-700",
    gray: "bg-gray-100 text-gray-600",
  };

  return (
    <span className={`inline-flex items-center gap-1.5 px-3 py-1.5 rounded-full text-xs font-medium ${colorMap[color]}`}>
      <Icon className="w-3.5 h-3.5" />
      {label}: {value}
    </span>
  );
}
