import { useState } from "react";
import PropTypes from "prop-types";
import { Virtuoso } from "react-virtuoso";
import { Box, Checkbox, CircularProgress, Typography } from "@mui/material";
import ReplayRoundedIcon from "@mui/icons-material/ReplayRounded";
import { useTheme } from "@mui/material/styles";
import { useTranslation } from "react-i18next";
import { getNotebookDocumentOutline } from "../../../api/notebook";
import { normalizeUrl } from "../../../utils/urlUtils";
import ZoomableImage from "../../documents/ZoomableImage";
import { kindColor, kindLabel } from "../../documents/documentKinds";
import useNotebookItems from "./useNotebookItems";
import LoadingText from "../../shared/LoadingText";
import DashButton from "../../shared/DashButton";
import LoadingMark from "../../shared/logo/LoadingMark";
import RowExpandButton from "./RowExpandButton";

const ROW_HEIGHT = 44;
const LIST_HEIGHT = 264;

function PickerRow({ item, checked, onToggle, expanded, onToggleExpanded }) {
  const { t } = useTranslation(["datasets"]);
  const theme = useTheme();
  const isImage = item.type === "Image";
  return (
    <Box
      sx={{
        display: "grid",
        gridTemplateColumns: "32px 40px 128px 1fr 24px",
        alignItems: "center",
        columnGap: 1.5,
        minHeight: ROW_HEIGHT,
        px: 1,
        py: expanded ? 1.5 : 0,
        borderBottom: 1,
        borderColor: "divider",
        bgcolor: checked ? theme.palette.action.selected : "transparent",
        "&:hover": { bgcolor: theme.palette.action.hover },
      }}
    >
      <Box
        component="label"
        sx={{ display: "contents", "& > *": { cursor: "pointer" } }}
      >
        <Checkbox
          size="small"
          checked={checked}
          onChange={onToggle}
          sx={{ p: 0.5 }}
        />
        <Typography
          component="p"
          variant="code"
          sx={{
            color: "text.secondary",
            textAlign: "right",
          }}
        >
          {item.position + 1}
        </Typography>
        <Box
          sx={{ display: "flex", alignItems: "center", gap: 1, minWidth: 0 }}
        >
          <Box
            sx={{
              width: 7,
              height: 7,
              borderRadius: "50%",
              bgcolor: kindColor(theme, item.kind),
              flexShrink: 0,
            }}
          />
          <Typography variant="subtitle2" sx={{ fontWeight: 600 }} noWrap>
            {kindLabel(t, item.kind)}
          </Typography>
        </Box>
        {!isImage && (
          <Typography
            variant="subtitle2"
            noWrap={!expanded}
            sx={{
              minWidth: 0,
              ...(expanded && {
                whiteSpace: "pre-wrap",
                overflowWrap: "anywhere",
              }),
            }}
          >
            {item.content}
          </Typography>
        )}
      </Box>
      {isImage && (
        <ZoomableImage
          src={normalizeUrl(item.url)}
          alt={t("datasets:document.imageAlt", { position: item.position + 1 })}
          subtitle={
            item.page != null
              ? t("datasets:document.pageLabel", { page: item.page })
              : null
          }
          sx={{ justifySelf: "start" }}
          imgSx={{
            maxHeight: expanded ? 160 : 32,
            maxWidth: expanded ? "100%" : 96,
            borderRadius: `${theme.layout.radius.control}px`,
          }}
        />
      )}
      <RowExpandButton
        position={item.position + 1}
        expanded={expanded}
        onToggle={onToggleExpanded}
      />
    </Box>
  );
}

PickerRow.propTypes = {
  item: PropTypes.shape({
    type: PropTypes.string,
    kind: PropTypes.string,
    position: PropTypes.number,
    page: PropTypes.number,
    content: PropTypes.string,
    url: PropTypes.string,
  }).isRequired,
  checked: PropTypes.bool.isRequired,
  onToggle: PropTypes.func.isRequired,
  expanded: PropTypes.bool.isRequired,
  onToggleExpanded: PropTypes.func.isRequired,
};

export default function DocumentItemPicker({
  notebookId,
  typeName,
  kinds,
  picked,
  onToggleItem,
  onSelectAll,
  onClear,
}) {
  const { t } = useTranslation(["datasets", "common"]);
  const theme = useTheme();
  const content = useNotebookItems(notebookId, typeName, kinds, null);
  const [selecting, setSelecting] = useState(false);
  const [expanded, setExpanded] = useState(() => new Set());
  const pickedCount = Object.keys(picked).length;
  const allPicked = content.total > 0 && pickedCount >= content.total;

  const toggleExpanded = (position) =>
    setExpanded((current) => {
      const next = new Set(current);
      if (next.has(position)) next.delete(position);
      else next.add(position);
      return next;
    });

  const toggleAll = async () => {
    if (allPicked) {
      onClear();
      return;
    }
    setSelecting(true);
    try {
      const outline = await getNotebookDocumentOutline(notebookId);
      onSelectAll(
        Object.fromEntries(
          outline.items
            .filter(
              (item) => item.type === typeName && kinds.includes(item.kind),
            )
            .map((item) => [item.position, item.kind]),
        ),
      );
    } catch (error) {
      console.error("Failed to select every item:", error);
    } finally {
      setSelecting(false);
    }
  };

  return (
    <Box sx={{ mt: 1.5 }}>
      <Box sx={{ display: "flex", alignItems: "center", gap: 2, mb: 1 }}>
        <Typography variant="caption" color="text.secondary" sx={{ flex: 1 }}>
          {pickedCount > 0
            ? t("datasets:documentNotebook.scopePicked", { count: pickedCount })
            : t("datasets:documentNotebook.scopePickHint")}
        </Typography>
        {pickedCount > 0 && (
          <DashButton
            tone="text"
            onClick={onClear}
            sx={{ height: 28, fontSize: "body2.fontSize", mr: "-6px" }}
          >
            {t("datasets:documentNotebook.scopeClearPicked")}
          </DashButton>
        )}
      </Box>
      <Box
        sx={{
          border: `1px solid ${theme.palette.ui.borderMed}`,
          borderRadius: `${theme.layout.radius.surface}px`,
          bgcolor: "background.paper",
          overflow: "hidden",
        }}
      >
        {content.items.length === 0 ? (
          <Box
            sx={{
              height: 88,
              display: "flex",
              flexDirection: "column",
              alignItems: "center",
              justifyContent: "center",
              gap: 2,
            }}
          >
            {content.loading ? (
              <>
                <LoadingMark />
                <LoadingText
                  live
                  sx={{
                    fontSize: "subtitle2.fontSize",
                    color: "text.secondary",
                  }}
                >
                  {t("common:loading")}
                </LoadingText>
              </>
            ) : content.failed ? (
              <Box
                role="alert"
                sx={{ display: "flex", alignItems: "center", gap: 2 }}
              >
                <Typography variant="subtitle2" sx={{ color: "error.main" }}>
                  {t("datasets:document.loadingFailed")}
                </Typography>
                <DashButton
                  tone="text"
                  startIcon={<ReplayRoundedIcon />}
                  onClick={content.retry}
                >
                  {t("common:retry")}
                </DashButton>
              </Box>
            ) : (
              <Typography variant="body2" color="text.secondary">
                {t("datasets:documentNotebook.noItems")}
              </Typography>
            )}
          </Box>
        ) : (
          <>
            <Box
              component="label"
              sx={{
                display: "flex",
                alignItems: "center",
                gap: 1.5,
                minHeight: ROW_HEIGHT,
                px: 1,
                borderBottom: 1,
                borderColor: "divider",
                cursor: selecting ? "progress" : "pointer",
              }}
            >
              <Checkbox
                size="small"
                checked={allPicked}
                indeterminate={pickedCount > 0 && !allPicked}
                disabled={selecting}
                onChange={toggleAll}
                sx={{ p: 0.5 }}
              />
              <Typography variant="subtitle2" sx={{ fontWeight: 600 }}>
                {t("datasets:documentNotebook.scopeSelectAllItems", {
                  total: content.total,
                })}
              </Typography>
              {selecting && <CircularProgress size={14} />}
            </Box>
            <Virtuoso
              style={{
                height:
                  expanded.size > 0
                    ? LIST_HEIGHT
                    : Math.min(
                        LIST_HEIGHT,
                        content.items.length * ROW_HEIGHT + 2,
                      ),
              }}
              data={content.items}
              endReached={content.loadMore}
              computeItemKey={(index, item) => item.position}
              itemContent={(index, item) => (
                <PickerRow
                  item={item}
                  checked={item.position in picked}
                  onToggle={() => onToggleItem(item)}
                  expanded={expanded.has(item.position)}
                  onToggleExpanded={() => toggleExpanded(item.position)}
                />
              )}
            />
          </>
        )}
      </Box>
    </Box>
  );
}

DocumentItemPicker.propTypes = {
  notebookId: PropTypes.number.isRequired,
  typeName: PropTypes.string.isRequired,
  kinds: PropTypes.arrayOf(PropTypes.string).isRequired,
  picked: PropTypes.objectOf(PropTypes.string).isRequired,
  onToggleItem: PropTypes.func.isRequired,
  onSelectAll: PropTypes.func.isRequired,
  onClear: PropTypes.func.isRequired,
};
