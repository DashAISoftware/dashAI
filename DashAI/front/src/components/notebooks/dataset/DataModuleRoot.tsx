import type { ComponentType } from "react";
import { Box, Typography } from "@mui/material";
import { useTheme } from "@mui/material/styles";
import type { SvgIconProps } from "@mui/material/SvgIcon";
import EntryCard from "../../shared/EntryCard";
import ModuleTitle from "../../shared/logo/ModuleTitle";

export interface DataRootOption {
  name: string;
  displayName: string;
  description: string;
  Icon: ComponentType<SvgIconProps>;
  dataTour?: string;
}

interface DataModuleRootProps {
  title: string;
  subtitle: string;
  options: DataRootOption[];
  onSelect: (name: string) => void;
}

export default function DataModuleRoot({
  title,
  subtitle,
  options,
  onSelect,
}: DataModuleRootProps) {
  const theme = useTheme();

  return (
    <Box sx={{ px: 6, pt: 6, pb: 8, maxWidth: 980 }}>
      <ModuleTitle accent="brown">{title}</ModuleTitle>
      <Typography
        variant="subtitle1"
        sx={{ color: "text.secondary", mt: 1.5, maxWidth: 760 }}
      >
        {subtitle}
      </Typography>
      <Box
        sx={{
          mt: 6,
          display: "grid",
          gridTemplateColumns: { xs: "1fr", md: "repeat(2, minmax(0, 1fr))" },
          gap: 4,
        }}
      >
        {options.map(({ name, displayName, description, Icon, dataTour }) => (
          <EntryCard
            key={name}
            dataTour={dataTour}
            onClick={() => onSelect(name)}
            Icon={Icon}
            iconColor={theme.palette.accent.brown}
            title={displayName}
            description={description}
            descriptionLines={null}
          />
        ))}
      </Box>
    </Box>
  );
}
