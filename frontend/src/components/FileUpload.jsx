import { useCallback } from "react";
import { useDropzone } from "react-dropzone";
import { Upload, Loader2 } from "lucide-react";
import { useMutation } from "../hooks/useApi";
import toast from "react-hot-toast";

export default function FileUpload({ onSuccess }) {
  const { mutate, loading } = useMutation("post");

  const onDrop = useCallback(
    async (acceptedFiles) => {
      for (const file of acceptedFiles) {
        const formData = new FormData();
        formData.append("file", file);

        try {
          const result = await mutate("/api/ingest", formData, {
            headers: { "Content-Type": "multipart/form-data" },
          });
          toast.success(`Uploaded: ${result.filename} (${result.chunk_count} chunks)`);
          onSuccess?.();
        } catch (err) {
          toast.error(`Failed: ${file.name} — ${err.message}`);
        }
      }
    },
    [mutate, onSuccess]
  );

  const { getRootProps, getInputProps, isDragActive } = useDropzone({
    onDrop,
    accept: {
      "application/pdf": [".pdf"],
      "text/plain": [".txt"],
      "text/markdown": [".md"],
      "application/vnd.openxmlformats-officedocument.wordprocessingml.document": [".docx"],
    },
    disabled: loading,
  });

  return (
    <div
      {...getRootProps()}
      className={`border-2 border-dashed rounded-lg p-8 text-center cursor-pointer transition-colors ${
        isDragActive
          ? "border-primary-500 bg-primary-50"
          : "border-gray-300 hover:border-primary-400 hover:bg-gray-50"
      } ${loading ? "opacity-50 cursor-not-allowed" : ""}`}
    >
      <input {...getInputProps()} />
      {loading ? (
        <Loader2 className="w-10 h-10 mx-auto text-primary-500 animate-spin" />
      ) : (
        <Upload className="w-10 h-10 mx-auto text-gray-400" />
      )}
      <p className="mt-3 text-sm text-gray-600">
        {isDragActive
          ? "Drop files here..."
          : "Drag & drop files here, or click to browse"}
      </p>
      <p className="mt-1 text-xs text-gray-400">
        Supports PDF, TXT, MD, DOCX
      </p>
    </div>
  );
}
