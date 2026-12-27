import { useMemo, useState, type KeyboardEvent } from "react";
import { Box } from "@mui/material";
import { useTheme } from "@mui/material/styles";
import { useTranslation } from "react-i18next";
import TablePageButtons from "./TablePageButtons";
import { TagChip } from "./TagChip";
import { parseFeatureClassTitle } from "./FeatureClassLabel";

import "./leanDatasetTable/leanDatasetTable.css";

const ROWS_PER_PAGE = 10;

interface ArtifactGroupSelectorProps {
  titles: string[];
  selectedIndex?: number;
  onSelect: (index: number) => void;
}

export default function ArtifactGroupSelector({
  titles,
  selectedIndex,
  onSelect,
}: ArtifactGroupSelectorProps) {
  const theme = useTheme();
  const { t } = useTranslation(["explainers"]);
  const [page, setPage] = useState(0);

  const parsed = useMemo(() => {
    const rows = titles.map(parseFeatureClassTitle);
    return rows.length > 0 && rows.every(Boolean) ? rows : null;
  }, [titles]);

  const pageStart = page * ROWS_PER_PAGE;
  const pageTitles = titles.slice(pageStart, pageStart + ROWS_PER_PAGE);

  const handleKeyDown = (
    event: KeyboardEvent<HTMLTableRowElement>,
    index: number,
  ) => {
    if (event.key === "Enter" || event.key === " ") {
      event.preventDefault();
      onSelect(index);
    }
  };

  return (
    <Box
      className="lean-root"
      sx={{
        "--lean-header-bg": theme.palette.ui.panelDark,
        "--lean-header-fg": theme.palette.text.primary,
        "--lean-body-bg": theme.palette.ui.panelDark,
        "--lean-row-hover": theme.palette.action.hover,
      }}
    >
      <div className="lean-scroll">
        <table className="lean-table" style={{ width: "100%" }}>
          {parsed && (
            <thead>
              <tr>
                <th className="lean-th" style={{ minWidth: 0 }}>
                  <span className="lean-th-name">
                    {t("explainers:label.featureColumn")}
                  </span>
                </th>
                <th className="lean-th" style={{ minWidth: 0 }}>
                  <span className="lean-th-name">
                    {t("explainers:label.classColumn")}
                  </span>
                </th>
              </tr>
            </thead>
          )}
          <tbody>
            {pageTitles.map((title, i) => {
              const globalIndex = pageStart + i;
              const isSelected = globalIndex === selectedIndex;
              const row = parsed?.[globalIndex] ?? null;
              return (
                <tr
                  key={globalIndex}
                  className="lean-row lean-row--clickable"
                  tabIndex={0}
                  aria-selected={isSelected}
                  onClick={() => onSelect(globalIndex)}
                  onKeyDown={(event) => handleKeyDown(event, globalIndex)}
                  style={{
                    backgroundColor: isSelected
                      ? theme.palette.action.selected
                      : undefined,
                    outlineColor: theme.palette.primary.main,
                  }}
                >
                  {row ? (
                    <>
                      <td
                        className="lean-cell"
                        title={row.feature}
                        style={{ maxWidth: 0, width: "100%" }}
                      >
                        {row.feature}
                      </td>
                      <td
                        className="lean-cell"
                        title={row.className}
                        style={{ width: "1%", maxWidth: "none" }}
                      >
                        <TagChip label={row.className} selected={isSelected} />
                      </td>
                    </>
                  ) : (
                    <td className="lean-cell" title={title}>
                      {title}
                    </td>
                  )}
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
      <TablePageButtons
        count={titles.length}
        page={page}
        pageSize={ROWS_PER_PAGE}
        onPageChange={setPage}
      />
    </Box>
  );
}
