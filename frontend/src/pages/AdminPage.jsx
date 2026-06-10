import { Settings } from "lucide-react";
import ModelStatus from "../components/ModelStatus";
import PromptManager from "../components/PromptManager";

export default function AdminPage() {
  return (
    <div className="space-y-6">
      <h1 className="text-2xl font-bold text-gray-800 flex items-center gap-2">
        <Settings className="w-6 h-6 text-primary-600" />
        Admin Panel
      </h1>

      {/* Model Health */}
      <div className="bg-white rounded-lg border p-6 shadow-sm">
        <h2 className="text-lg font-semibold text-gray-800 mb-4">
          Model Status
        </h2>
        <ModelStatus />
      </div>

      {/* Prompt Management */}
      <div className="bg-white rounded-lg border p-6 shadow-sm">
        <PromptManager />
      </div>
    </div>
  );
}
