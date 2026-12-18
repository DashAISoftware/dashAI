import { useState, useEffect } from "react";
import { getComponents as getComponentsRequest } from "../api/component";
import { useSnackbar } from "notistack";
import { useTranslation } from "react-i18next";

export default function useOptimizersByTask({ taskName }) {
  const [compatibleModels, setCompatibleOptimizers] = useState([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);

  const { enqueueSnackbar } = useSnackbar();
  const { t } = useTranslation(["models"]);

  const getCompatibleOptimizers = async () => {
    setLoading(true);
    try {
      const optimizers = await getComponentsRequest({
        selectTypes: ["Optimizer"],
        relatedComponent: taskName,
      });
      setCompatibleOptimizers(optimizers);
      setError(null);
    } catch (error) {
      enqueueSnackbar(t("models:error.fetchingCompatibleOptimizers"));
      if (error.response) {
        console.error("Response error:", error.message);
      } else if (error.request) {
        console.error("Request error", error.request);
      } else {
        console.error("Unknown Error", error.message);
      }
      setError(error);
    } finally {
      setLoading(false);
    }
  };

  // in mount, fetches the compatible models with the previously selected task
  useEffect(() => {
    getCompatibleOptimizers();
  }, []);

  return { compatibleModels, loading, error };
}
