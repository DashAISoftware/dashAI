import { Autocomplete, Box, TextField, Typography } from "@mui/material";
import { useTranslation } from "react-i18next";
import DocumentSpecSheet from "../../documents/DocumentSpecSheet";
import { DOCUMENT_STATUS } from "../../../hooks/datasets/useDocuments";
import type { IDataDocument } from "../../../api/documents";

interface DocumentAutocompleteProps {
  documents: IDataDocument[];
  selectedDocument?: IDataDocument | null;
  setSelectedDocument: (document: IDataDocument | null) => void;
  showDetails?: boolean;
}

export default function DocumentAutocomplete({
  documents,
  selectedDocument = null,
  setSelectedDocument,
  showDetails = true,
}: DocumentAutocompleteProps) {
  const { t, i18n } = useTranslation(["datasets", "common"]);
  const number = (value?: number | null) =>
    (value ?? 0).toLocaleString(i18n.language);

  const describe = (option: IDataDocument) => {
    if (option.status === DOCUMENT_STATUS.ERROR)
      return t("datasets:document.statusError");
    if (option.status === DOCUMENT_STATUS.CANCELLED)
      return t("datasets:document.statusCancelled");
    if (option.status !== DOCUMENT_STATUS.FINISHED)
      return t("datasets:documentNotebook.documentNotReady");
    const counts = option.content_counts ?? {};
    return [
      option.file_type?.toUpperCase(),
      t("datasets:document.contentSummary", {
        text: number(counts.Text),
        image: number(counts.Image),
      }),
    ]
      .filter(Boolean)
      .join(", ");
  };

  return (
    <Box sx={{ width: "100%" }}>
      <Autocomplete
        options={documents}
        getOptionLabel={(option) => option.name}
        getOptionDisabled={(option) =>
          option.status !== DOCUMENT_STATUS.FINISHED
        }
        isOptionEqualToValue={(option, value) => option.id === value.id}
        value={selectedDocument}
        onChange={(_event, value) => setSelectedDocument(value)}
        size="small"
        renderInput={(params) => (
          <TextField
            {...params}
            variant="outlined"
            placeholder={t("datasets:documentNotebook.typeToSearchDocuments")}
            slotProps={{
              htmlInput: {
                ...params.inputProps,
                "aria-label": t("datasets:documentNotebook.selectDocument"),
              },
            }}
          />
        )}
        renderOption={(props, option) => {
          const { key, ...rootProps } = props;
          return (
            <Box component="li" key={key} {...rootProps}>
              <Box sx={{ minWidth: 0, py: 0.25 }}>
                <Typography variant="subtitle1" sx={{ fontWeight: 600 }}>
                  {option.name}
                </Typography>
                <Typography variant="body2" sx={{ color: "text.secondary" }}>
                  {describe(option)}
                </Typography>
              </Box>
            </Box>
          );
        }}
      />
      {showDetails && selectedDocument && (
        <Box sx={{ mt: 3 }}>
          <DocumentSpecSheet document={selectedDocument} />
        </Box>
      )}
    </Box>
  );
}
