import { Box } from "@mui/material";
import SearchField from "../SearchField";

interface RightBarSearchProps {
  value: string;
  onChange: (value: string) => void;
  placeholder: string;
}

export default function RightBarSearch({
  value,
  onChange,
  placeholder,
}: RightBarSearchProps) {
  return (
    <Box sx={{ px: 3, pt: 3, flexShrink: 0 }}>
      <SearchField
        value={value}
        onChange={onChange}
        placeholder={placeholder}
      />
    </Box>
  );
}
