import Box from "@mui/material/Box";
import Typography from "@mui/material/Typography";
import Dialog from "@mui/material/Dialog";
import Paper from "@mui/material/Paper";
import Table from "@mui/material/Table";
import TableBody from "@mui/material/TableBody";
import TableCell from "@mui/material/TableCell";
import TableContainer from "@mui/material/TableContainer";
import TableRow from "@mui/material/TableRow";
import PropTypes from "prop-types";
import { useTranslation } from "react-i18next";
import DialogHeader from "./DialogHeader";
import { dialogSurfaceSx } from "../../styles/surfaces";

export default function InfoModal({
  title,
  subtitle,
  rows,
  extraContent,
  open,
  onClose,
}) {
  const { t } = useTranslation(["common"]);

  return (
    <Dialog
      open={open}
      onClose={onClose}
      fullWidth
      maxWidth="sm"
      slotProps={{ paper: { sx: [dialogSurfaceSx, { maxWidth: 500 }] } }}
    >
      <DialogHeader title={title} subtitle={subtitle} onClose={onClose} />
      <Box sx={{ p: 6, overflowY: "auto", flex: 1, minHeight: 0 }}>
        {extraContent}

        {rows.length > 0 && (
          <>
            <Typography variant="subtitle2" sx={{ mb: 2 }}>
              {t("common:metadata")}
            </Typography>
            <TableContainer
              component={Paper}
              sx={{ bgcolor: "rgba(0,0,0,0.2)" }}
            >
              <Table size="small">
                <TableBody>
                  {rows.map(({ label, value }) => (
                    <TableRow key={label}>
                      <TableCell
                        component="th"
                        scope="row"
                        sx={{ color: "text.secondary" }}
                      >
                        {label}
                      </TableCell>
                      <TableCell align="right">{value}</TableCell>
                    </TableRow>
                  ))}
                </TableBody>
              </Table>
            </TableContainer>
          </>
        )}
      </Box>
    </Dialog>
  );
}

InfoModal.propTypes = {
  title: PropTypes.node.isRequired,
  subtitle: PropTypes.node,
  rows: PropTypes.arrayOf(
    PropTypes.shape({
      label: PropTypes.node.isRequired,
      value: PropTypes.node,
    }),
  ).isRequired,
  extraContent: PropTypes.node,
  open: PropTypes.bool.isRequired,
  onClose: PropTypes.func.isRequired,
};
