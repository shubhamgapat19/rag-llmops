import { useState } from "react";
import { useFetch, useMutation } from "../hooks/useApi";
import { Plus, Check } from "lucide-react";
import toast from "react-hot-toast";

export default function PromptManager() {
  const { data, loading, refetch } = useFetch("/api/admin/prompts");
  const { mutate: createPrompt } = useMutation("post");
  const { mutate: activatePrompt } = useMutation("put");
  const [showForm, setShowForm] = useState(false);
  const [form, setForm] = useState({
    name: "default",
    template: "",
    description: "",
    weight: 100,
  });

  const handleCreate = async (e) => {
    e.preventDefault();
    try {
      await createPrompt("/api/admin/prompts", form);
      toast.success("Prompt created");
      setShowForm(false);
      setForm({ name: "default", template: "", description: "", weight: 100 });
      refetch();
    } catch (err) {
      toast.error(err.message);
    }
  };

  const handleActivate = async (id) => {
    try {
      await activatePrompt(`/api/admin/prompts/${id}/activate`);
      toast.success("Prompt activated");
      refetch();
    } catch (err) {
      toast.error(err.message);
    }
  };

  if (loading) return <div className="animate-pulse h-48 bg-gray-100 rounded-lg" />;

  const prompts = data?.prompts || [];

  return (
    <div className="space-y-4">
      <div className="flex items-center justify-between">
        <h3 className="text-lg font-semibold text-gray-800">Prompt Versions</h3>
        <button
          onClick={() => setShowForm(!showForm)}
          className="flex items-center gap-1 px-3 py-1.5 text-sm bg-primary-600 text-white rounded-lg hover:bg-primary-700 transition-colors"
        >
          <Plus className="w-4 h-4" />
          New Prompt
        </button>
      </div>

      {showForm && (
        <form onSubmit={handleCreate} className="bg-gray-50 rounded-lg p-4 space-y-3 border">
          <input
            value={form.name}
            onChange={(e) => setForm({ ...form, name: e.target.value })}
            placeholder="Prompt name"
            className="w-full px-3 py-2 border rounded-lg text-sm"
          />
          <textarea
            value={form.template}
            onChange={(e) => setForm({ ...form, template: e.target.value })}
            placeholder="Prompt template (use {context} and {question})"
            rows={4}
            className="w-full px-3 py-2 border rounded-lg text-sm font-mono"
          />
          <div className="flex gap-3">
            <input
              type="number"
              value={form.weight}
              onChange={(e) => setForm({ ...form, weight: Number(e.target.value) })}
              placeholder="Weight (1-100)"
              className="w-32 px-3 py-2 border rounded-lg text-sm"
            />
            <input
              value={form.description}
              onChange={(e) => setForm({ ...form, description: e.target.value })}
              placeholder="Description"
              className="flex-1 px-3 py-2 border rounded-lg text-sm"
            />
          </div>
          <button
            type="submit"
            className="px-4 py-2 bg-primary-600 text-white rounded-lg text-sm hover:bg-primary-700"
          >
            Create
          </button>
        </form>
      )}

      <div className="space-y-2">
        {prompts.map((p) => (
          <div
            key={p.id}
            className={`flex items-center justify-between p-3 rounded-lg border ${
              p.is_active ? "border-green-300 bg-green-50" : "bg-white"
            }`}
          >
            <div>
              <span className="font-medium text-gray-800">
                {p.name} <span className="text-gray-400">v{p.version}</span>
              </span>
              {p.description && (
                <p className="text-xs text-gray-500">{p.description}</p>
              )}
              <p className="text-xs text-gray-400">Weight: {p.weight}</p>
            </div>
            <div className="flex items-center gap-2">
              {p.is_active ? (
                <span className="flex items-center gap-1 text-xs text-green-600 font-medium">
                  <Check className="w-4 h-4" /> Active
                </span>
              ) : (
                <button
                  onClick={() => handleActivate(p.id)}
                  className="text-xs px-2 py-1 bg-gray-200 rounded hover:bg-gray-300 transition-colors"
                >
                  Activate
                </button>
              )}
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}
