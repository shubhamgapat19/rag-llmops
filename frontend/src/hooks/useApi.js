import { useState, useEffect, useCallback } from "react";
import api from "../api/client";

/**
 * Generic hook for GET requests with loading/error state.
 */
export function useFetch(url, options = {}) {
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  const { enabled = true, deps = [] } = options;

  const fetchData = useCallback(async () => {
    if (!enabled) return;
    setLoading(true);
    setError(null);
    try {
      const result = await api.get(url);
      setData(result);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }, [url, enabled]);

  useEffect(() => {
    fetchData();
  }, [fetchData, ...deps]);

  return { data, loading, error, refetch: fetchData };
}

/**
 * Hook for POST/PUT/DELETE mutations with loading state.
 */
export function useMutation(method = "post") {
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);

  const mutate = useCallback(
    async (url, data, config) => {
      setLoading(true);
      setError(null);
      try {
        const result = await api[method](url, data, config);
        return result;
      } catch (err) {
        setError(err.message);
        throw err;
      } finally {
        setLoading(false);
      }
    },
    [method]
  );

  return { mutate, loading, error };
}
