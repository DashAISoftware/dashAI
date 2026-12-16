import { useState, useCallback } from "react";
import {
  Dialog,
  DialogContent,
  DialogActions,
  Box,
  Typography,
} from "@mui/material";
import ConverterHistoryList from "../converter/ConverterHistoryList";
import DeleteConfirmationModal from "../../threeSectionLayout/DeleteConfirmationModal";
import ItemsToDeleteList from "../converter/ItemsToDeleteList";
import { deleteConverterById } from "../../../api/converter";
import {
  getConvertersByNotebookId,
  getExplorersByNotebookId,
} from "../../../api/notebook";
import { useExplorersAndConverters } from "../context/ExplorersAndConvertersContext";
import { useTranslation } from "react-i18next";
import DialogHeader from "../../shared/DialogHeader";
import DashButton from "../../shared/DashButton";
import { dialogSurfaceSx } from "../../../styles/surfaces";
import useComponentDisplayNames from "../../../hooks/useComponentDisplayNames";

export function NotebookHistoryModal({
  open,
  onClose,
  notebook,
  converters,
  documentMode = false,
}) {
  const { explorersAndConverters, setExplorersAndConverters } =
    useExplorersAndConverters();
  const [openDeleteConverterConfirmation, setOpenDeleteConverterConfirmation] =
    useState(false);
  const [converterToDelete, setConverterToDelete] = useState(null);
  const [deleteModalContent, setDeleteModalContent] = useState("");
  const [itemsToDelete, setItemsToDelete] = useState([]);
  const { t } = useTranslation(["datasets", "common"]);
  const displayName = useComponentDisplayNames(
    converters.map((converter) => converter.converter),
  );

  const fetchExplorersAndConverters = useCallback(async () => {
    try {
      const [explorersData, convertersData] = await Promise.all([
        getExplorersByNotebookId(notebook.id),
        getConvertersByNotebookId(notebook.id),
      ]);
      const explorersWithType = explorersData.map((item) => ({
        ...item,
        type: "explorer",
      }));
      const convertersWithType = convertersData.map((item) => ({
        ...item,
        type: "converter",
      }));
      const merged = [...explorersWithType, ...convertersWithType].sort(
        (a, b) => new Date(a.created) - new Date(b.created),
      );
      setExplorersAndConverters(merged);
    } catch (error) {
      console.error("Failed to fetch explorers and converters:", error);
    }
  }, [notebook.id, setExplorersAndConverters]);

  const getItemsToDelete = useCallback(
    (converterToDelete) => {
      const converterIndex = explorersAndConverters.findIndex(
        (item) => item.id === converterToDelete.id && item.type === "converter",
      );

      if (converterIndex === -1) return [];

      return explorersAndConverters.slice(converterIndex);
    },
    [explorersAndConverters],
  );

  const handleConverterDeleteClick = useCallback(
    (converter) => {
      setConverterToDelete(converter);

      const items = getItemsToDelete(converter);
      setItemsToDelete(items);

      setDeleteModalContent(
        t("datasets:label.deleteConverterConfirmation", {
          converter: displayName(converter?.converter),
        }),
      );
      setOpenDeleteConverterConfirmation(true);
    },
    [getItemsToDelete, displayName, t],
  );

  const handleConfirmConverterDelete = useCallback(async () => {
    if (converterToDelete && notebook) {
      try {
        await deleteConverterById(converterToDelete.id);

        await fetchExplorersAndConverters();

        setOpenDeleteConverterConfirmation(false);
        setConverterToDelete(null);
        setDeleteModalContent("");
        setItemsToDelete([]);
      } catch (error) {
        console.error("Failed to delete converter:", error);
      }
    }
  }, [converterToDelete, notebook, fetchExplorersAndConverters]);

  const handleCancelDelete = useCallback(() => {
    setOpenDeleteConverterConfirmation(false);
    setConverterToDelete(null);
    setDeleteModalContent("");
    setItemsToDelete([]);
  }, []);

  if (!notebook) return null;

  return (
    <>
      <Dialog
        open={open}
        onClose={onClose}
        maxWidth="sm"
        fullWidth
        slotProps={{ paper: { sx: dialogSurfaceSx } }}
      >
        <DialogHeader
          title={t("datasets:label.notebookHistory", {
            notebook: notebook.name,
          })}
          onClose={onClose}
        />
        <DialogContent>
          <Box sx={{ mt: 2 }}>
            {converters.length === 0 ? (
              <Typography
                variant="body2"
                color="text.secondary"
                textAlign="center"
                sx={{ py: 8 }}
              >
                {t("datasets:label.noTransformationsAppliedYet")}
              </Typography>
            ) : (
              <ConverterHistoryList
                converters={converters}
                onConverterDelete={handleConverterDeleteClick}
                showDeleteButtons={true}
                documentMode={documentMode}
              />
            )}
          </Box>
        </DialogContent>
        <DialogActions sx={{ px: 6, pb: 5 }}>
          <DashButton onClick={onClose}>{t("common:close")}</DashButton>
        </DialogActions>
      </Dialog>

      <DeleteConfirmationModal
        open={openDeleteConverterConfirmation}
        onClose={handleCancelDelete}
        onConfirm={handleConfirmConverterDelete}
        content={
          <Box>
            <Typography variant="body1">{deleteModalContent}</Typography>
            <ItemsToDeleteList items={itemsToDelete} />
          </Box>
        }
      />
    </>
  );
}
