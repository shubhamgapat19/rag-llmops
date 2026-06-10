import { BrowserRouter, Routes, Route } from "react-router-dom";
import Layout from "./components/Layout";
import QueryPage from "./pages/QueryPage";
import DocumentsPage from "./pages/DocumentsPage";
import MetricsPage from "./pages/MetricsPage";
import AdminPage from "./pages/AdminPage";

export default function App() {
  return (
    <BrowserRouter>
      <Routes>
        <Route element={<Layout />}>
          <Route path="/" element={<QueryPage />} />
          <Route path="/documents" element={<DocumentsPage />} />
          <Route path="/metrics" element={<MetricsPage />} />
          <Route path="/admin" element={<AdminPage />} />
        </Route>
      </Routes>
    </BrowserRouter>
  );
}
