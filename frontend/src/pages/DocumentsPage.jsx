import { useState } from "react";
import { FileText } from "lucide-react";
import FileUpload from "../components/FileUpload";
import DocumentList from "../components/DocumentList";

export default function DocumentsPage() {
  const [refreshKey, setRefreshKey] = useState(0);

  return (
    <div className="max-w-4xl mx-auto">
      <h1 className="text-2xl font-bold text-gray-800 mb-6 flex items-center gap-2">
        <FileText className="w-6 h-6 text-primary-600" />
        Documents
      </h1>

      <FileUpload onSuccess={() => setRefreshKey((k) => k + 1)} />

      <div className="mt-8 bg-white rounded-lg border p-6 shadow-sm">
        <DocumentList refreshKey={refreshKey} />
      </div>
    </div>
  );
}
