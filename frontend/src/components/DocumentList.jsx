import { Trash2, FileText } from "lucide-react";
import { useFetch, useMutation } from "../hooks/useApi";
import toast from "react-hot-toast";

export default function DocumentList({ refreshKey }) {
  const { data, loading, refetch } = useFetch("/api/documents", {
    deps: [refreshKey],
  });
  const { mutate } = useMutation("delete");

  const handleDelete = async (id, filename) => {
    if (!confirm(`Delete "${filename}"?`)) return;
    try {
      await mutate(`/api/documents/${id}`);
      toast.success(`Deleted: ${filename}`);
      refetch();
    } catch (err) {
      toast.error(err.message);
    }
  };

  if (loading) {
    return <p className="text-gray-500 text-sm">Loading documents...</p>;
  }

  const documents = data?.documents || [];

  if (documents.length === 0) {
    return (
      <div className="text-center py-8 text-gray-400">
        <FileText className="w-12 h-12 mx-auto mb-2" />
        <p>No documents uploaded yet</p>
      </div>
    );
  }

  return (
    <div className="overflow-x-auto">
      <table className="w-full text-sm">
        <thead>
          <tr className="border-b text-left text-gray-500">
            <th className="pb-2 font-medium">Filename</th>
            <th className="pb-2 font-medium">Chunks</th>
            <th className="pb-2 font-medium">Size</th>
            <th className="pb-2 font-medium">Status</th>
            <th className="pb-2 font-medium">Uploaded</th>
            <th className="pb-2"></th>
          </tr>
        </thead>
        <tbody className="divide-y">
          {documents.map((doc) => (
            <tr key={doc.id} className="hover:bg-gray-50">
              <td className="py-3 font-medium text-gray-800">{doc.filename}</td>
              <td className="py-3 text-gray-600">{doc.chunk_count}</td>
              <td className="py-3 text-gray-600">{formatSize(doc.file_size)}</td>
              <td className="py-3">
                <StatusBadge status={doc.status} />
              </td>
              <td className="py-3 text-gray-500">
                {new Date(doc.created_at).toLocaleDateString()}
              </td>
              <td className="py-3">
                <button
                  onClick={() => handleDelete(doc.id, doc.filename)}
                  className="text-red-400 hover:text-red-600 transition-colors"
                >
                  <Trash2 className="w-4 h-4" />
                </button>
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

function StatusBadge({ status }) {
  const styles = {
    ready: "bg-green-100 text-green-700",
    processing: "bg-yellow-100 text-yellow-700",
    error: "bg-red-100 text-red-700",
  };

  return (
    <span className={`px-2 py-0.5 rounded-full text-xs font-medium ${styles[status] || styles.ready}`}>
      {status}
    </span>
  );
}

function formatSize(bytes) {
  if (!bytes) return "—";
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
}
