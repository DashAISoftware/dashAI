import { Box, Pagination } from "@mui/material";

interface TablePageButtonsProps {
  count: number;
  page: number;
  pageSize: number;
  onPageChange: (page: number) => void;
}

export default function TablePageButtons({
  count,
  page,
  pageSize,
  onPageChange,
}: TablePageButtonsProps) {
  return (
    <Box
      sx={{
        display: "flex",
        justifyContent: "flex-end",
        backgroundColor: "var(--lean-body-bg)",
        border: "1px solid var(--lean-border, rgba(128, 128, 128, 0.3))",
        borderTop: "1px solid var(--lean-divider, rgba(128, 128, 128, 0.3))",
        borderBottomLeftRadius: "var(--lean-radius, 4px)",
        borderBottomRightRadius: "var(--lean-radius, 4px)",
        px: 2,
        py: 1,
      }}
    >
      <Pagination
        size="small"
        count={Math.max(1, Math.ceil(count / pageSize))}
        page={page + 1}
        onChange={(_event, value) => onPageChange(value - 1)}
        siblingCount={0}
        showFirstButton
        showLastButton
      />
    </Box>
  );
}
