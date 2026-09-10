import React from "react";
import Editor from "@monaco-editor/react";
import { Box, Paper } from "@mui/material";

const BASE_OPTIONS = {
  minimap: { enabled: false },
  fontSize: 13,
  automaticLayout: true,
  scrollBeyondLastLine: false,
  tabSize: 4,
  insertSpaces: true,
  wordWrap: "on",
  bracketPairColorization: { enabled: true },
  suggestOnTriggerCharacters: true,
};

function CodeEditor({ value, onChange, height = "100%", readOnly = false }) {
  const editorRef = React.useRef(null);
  const lastEmitted = React.useRef(value);

  const options = React.useMemo(
    () => ({ ...BASE_OPTIONS, readOnly }),
    [readOnly],
  );

  React.useEffect(() => {
    const editor = editorRef.current;
    if (!editor) return;
    if (value === lastEmitted.current) return;
    if (value === editor.getValue()) return;
    lastEmitted.current = value;
    editor.setValue(value ?? "");
  }, [value]);

  const handleMount = React.useCallback((editor) => {
    editorRef.current = editor;
  }, []);

  const handleChange = React.useCallback(
    (next) => {
      const text = next ?? "";
      lastEmitted.current = text;
      onChange(text);
    },
    [onChange],
  );

  return (
    <Paper
      variant="outlined"
      sx={{ height, overflow: "hidden", borderRadius: 1 }}
    >
      <Box sx={{ height: "100%" }}>
        <Editor
          height="100%"
          language="python"
          theme="vs-dark"
          defaultValue={value}
          onMount={handleMount}
          onChange={handleChange}
          options={options}
        />
      </Box>
    </Paper>
  );
}

export default CodeEditor;
