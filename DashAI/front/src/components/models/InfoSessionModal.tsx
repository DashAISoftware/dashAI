import type { ComponentType, ReactNode } from "react";
import { Box, Dialog } from "@mui/material";
import { useTranslation } from "react-i18next";
import DialogHeaderView from "../shared/DialogHeader";
import { dialogSurfaceSx } from "../../styles/surfaces";
import SessionInfoContent from "./SessionInfoContent";
import type { SessionShape } from "./session/runTypes";
import type { ModelTask, ModelsDataset } from "./modelsTypes";

const DialogHeader = DialogHeaderView as unknown as ComponentType<{
  title: ReactNode;
  subtitle?: ReactNode;
  onClose?: () => void;
}>;

interface InfoSessionModalProps {
  sessionData: SessionShape | null;
  datasets?: ModelsDataset[];
  tasks?: ModelTask[];
  open: boolean;
  onClose: () => void;
}

export default function InfoSessionModal({
  sessionData,
  datasets = [],
  tasks = [],
  open,
  onClose,
}: InfoSessionModalProps) {
  const { t } = useTranslation(["common"]);
  if (!sessionData) return null;
  return (
    <Dialog
      open={open}
      onClose={onClose}
      fullWidth
      maxWidth="sm"
      slotProps={{ paper: { sx: [dialogSurfaceSx, { maxWidth: 680 }] } }}
    >
      <DialogHeader
        title={t("common:sessionInformation")}
        subtitle={sessionData.name}
        onClose={onClose}
      />
      <Box
        sx={{ px: 6, pt: 2, pb: 6, overflowY: "auto", flex: 1, minHeight: 0 }}
      >
        <SessionInfoContent
          session={sessionData}
          datasets={datasets}
          tasks={tasks}
          variant="dialog"
        />
      </Box>
    </Dialog>
  );
}
