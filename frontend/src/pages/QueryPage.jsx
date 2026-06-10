import { useState } from "react";
import QueryInput from "../components/QueryInput";
import QueryResult from "../components/QueryResult";
import { MessageSquare } from "lucide-react";

export default function QueryPage() {
  const [result, setResult] = useState(null);
  const [history, setHistory] = useState([]);

  const handleResult = (res) => {
    setResult(res);
    setHistory((prev) => [res, ...prev].slice(0, 10));
  };

  return (
    <div className="max-w-4xl mx-auto">
      <h1 className="text-2xl font-bold text-gray-800 mb-6 flex items-center gap-2">
        <MessageSquare className="w-6 h-6 text-primary-600" />
        Ask Your Documents
      </h1>

      <QueryInput onResult={handleResult} />
      <QueryResult result={result} />

      {/* History */}
      {history.length > 1 && (
        <div className="mt-8">
          <h2 className="text-sm font-medium text-gray-500 mb-3">
            Recent Questions
          </h2>
          <div className="space-y-2">
            {history.slice(1).map((item, i) => (
              <button
                key={i}
                onClick={() => setResult(item)}
                className="block w-full text-left p-3 bg-white rounded-lg border hover:border-primary-300 transition-colors"
              >
                <p className="text-sm text-gray-700 truncate">
                  Q: {item.sources?.[0]?.metadata?.question || "Previous query"}
                </p>
                <p className="text-xs text-gray-400 mt-1">
                  {item.model} • {item.latency_ms}ms
                </p>
              </button>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}
