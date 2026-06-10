import { NavLink } from "react-router-dom";
import {
  MessageSquare,
  FileText,
  BarChart3,
  Settings,
  Cpu,
} from "lucide-react";

const links = [
  { to: "/", icon: MessageSquare, label: "Query" },
  { to: "/documents", icon: FileText, label: "Documents" },
  { to: "/metrics", icon: BarChart3, label: "Metrics" },
  { to: "/admin", icon: Settings, label: "Admin" },
];

export default function Sidebar() {
  return (
    <aside className="w-64 bg-gray-900 text-white flex flex-col">
      {/* Logo */}
      <div className="p-4 border-b border-gray-700 flex items-center gap-2">
        <Cpu className="w-6 h-6 text-primary-400" />
        <span className="font-bold text-lg">RAG + LLMOps</span>
      </div>

      {/* Navigation */}
      <nav className="flex-1 p-4 space-y-1">
        {links.map(({ to, icon: Icon, label }) => (
          <NavLink
            key={to}
            to={to}
            className={({ isActive }) =>
              `flex items-center gap-3 px-3 py-2 rounded-lg transition-colors ${
                isActive
                  ? "bg-primary-600 text-white"
                  : "text-gray-300 hover:bg-gray-800 hover:text-white"
              }`
            }
          >
            <Icon className="w-5 h-5" />
            <span>{label}</span>
          </NavLink>
        ))}
      </nav>

      {/* Footer */}
      <div className="p-4 border-t border-gray-700 text-xs text-gray-500">
        Production RAG System v0.1
      </div>
    </aside>
  );
}
