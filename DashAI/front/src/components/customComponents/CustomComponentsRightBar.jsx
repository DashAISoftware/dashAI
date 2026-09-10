import React from "react";
import {
  Box,
  Chip,
  CircularProgress,
  Divider,
  Stack,
  Tab,
  TextField,
  Typography,
} from "@mui/material";
import { useTranslation } from "react-i18next";
import SideBar from "../threeSectionLayout/panelContainers/SideBar";
import PillTabs from "../shared/PillTabs";
import BaseClassSelector from "./BaseClassSelector";
import MethodSkeletonPanel from "./MethodSkeletonPanel";
import { useCustomComponents } from "./CustomComponentsContext";

const REQUIRED_TAB = 0;
const OVERRIDES_TAB = 1;
const BASE_TAB = 2;

const groupLabelSx = {
  textTransform: "uppercase",
  letterSpacing: 0.5,
  fontWeight: 600,
};

const TAB_LABEL_HEIGHT = 24;

function TabLabel({ text, count }) {
  return (
    <Box
      display="flex"
      alignItems="center"
      justifyContent="center"
      gap={0.75}
      height={TAB_LABEL_HEIGHT}
    >
      <span>{text}</span>
      {count > 0 ? <Chip size="small" label={count} /> : null}
    </Box>
  );
}

export default function CustomComponentsRightBar() {
  const { t } = useTranslation(["customComponents", "common"]);
  const {
    baseClasses,
    baseInfo,
    loadingBaseInfo,
    draft,
    setDraftField,
    insertMethodStub,
    classNameValid,
  } = useCustomComponents();
  const [tab, setTab] = React.useState(REQUIRED_TAB);

  const abstractMethods = baseInfo?.abstract_methods ?? [];
  const overridableMethods = baseInfo?.overridable_methods ?? [];
  const classAttributes = baseInfo?.class_attributes ?? [];

  return (
    <SideBar>
      <Box display="flex" flexDirection="column" height="100%">
        <Box p={1.5} borderBottom="1px solid" borderColor="divider">
          <Typography
            variant="caption"
            color="text.secondary"
            display="block"
            gutterBottom
            sx={groupLabelSx}
          >
            {t("rightBar.title")}
          </Typography>
          <Stack spacing={1.5}>
            <BaseClassSelector
              value={draft.base_class}
              onChange={(v) => setDraftField({ base_class: v })}
              options={baseClasses}
              disabled={!draft.isNew}
            />
            <TextField
              fullWidth
              size="small"
              label={t("fields.className")}
              value={draft.class_name}
              onChange={(e) => setDraftField({ class_name: e.target.value })}
              error={draft.class_name.length > 0 && !classNameValid}
              helperText={
                draft.class_name.length > 0 && !classNameValid
                  ? t("fields.classNameHelp")
                  : t("fields.classNameHint")
              }
            />
            <TextField
              fullWidth
              size="small"
              label={t("fields.description")}
              value={draft.description}
              onChange={(e) => setDraftField({ description: e.target.value })}
              multiline
              maxRows={3}
            />
          </Stack>
        </Box>

        <Box px={1} pt={1}>
          <PillTabs
            value={tab}
            onChange={(_, v) => setTab(v)}
            variant="fullWidth"
            minHeight={32}
          >
            <Tab
              sx={{ minHeight: 32, fontSize: 12 }}
              label={
                <TabLabel
                  text={t("rightBar.tabRequired")}
                  count={abstractMethods.length}
                />
              }
            />
            <Tab
              sx={{ minHeight: 32, fontSize: 12 }}
              label={
                <TabLabel
                  text={t("rightBar.tabOverrides")}
                  count={overridableMethods.length}
                />
              }
            />
            <Tab
              sx={{ minHeight: 32, fontSize: 12 }}
              label={<TabLabel text={t("rightBar.tabBase")} />}
            />
          </PillTabs>
        </Box>

        <Box flexGrow={1} overflow="auto">
          {loadingBaseInfo ? (
            <Box display="flex" justifyContent="center" py={4}>
              <CircularProgress size={20} />
            </Box>
          ) : !baseInfo ? (
            <Box p={2}>
              <Typography variant="body2" color="text.secondary">
                {t("skeletonPanel.empty")}
              </Typography>
            </Box>
          ) : tab === REQUIRED_TAB ? (
            <MethodSkeletonPanel
              methods={abstractMethods}
              help={t("skeletonPanel.abstractHelp")}
              emptyText={t("skeletonPanel.noRequired")}
            />
          ) : tab === OVERRIDES_TAB ? (
            <MethodSkeletonPanel
              methods={overridableMethods}
              help={t("skeletonPanel.overridableHelp")}
              emptyText={t("skeletonPanel.noOverridable")}
              onInsert={insertMethodStub}
            />
          ) : (
            <Box p={2}>
              {baseInfo.docstring ? (
                <Typography
                  variant="body2"
                  color="text.secondary"
                  sx={{ whiteSpace: "pre-wrap", fontFamily: "inherit" }}
                >
                  {baseInfo.docstring}
                </Typography>
              ) : (
                <Typography variant="body2" color="text.secondary">
                  {t("rightBar.noDocs")}
                </Typography>
              )}

              {baseInfo.import_path ? (
                <>
                  <Divider sx={{ my: 1.5 }} />
                  <Typography variant="caption" color="text.secondary">
                    {t("rightBar.importPath")}
                  </Typography>
                  <Typography
                    variant="body2"
                    sx={{ fontFamily: "monospace", fontSize: 12 }}
                  >
                    {baseInfo.import_path}
                  </Typography>
                </>
              ) : null}

              {classAttributes.length > 0 ? (
                <>
                  <Divider sx={{ my: 1.5 }} />
                  <Typography variant="caption" color="text.secondary">
                    {t("skeletonPanel.attrsTitle")}
                  </Typography>
                  <Stack spacing={0.5} mt={0.5}>
                    {classAttributes.map((a) => (
                      <Box
                        key={a.name}
                        display="flex"
                        alignItems="baseline"
                        gap={1}
                      >
                        <Typography
                          variant="body2"
                          sx={{ fontFamily: "monospace" }}
                        >
                          {a.name}
                        </Typography>
                        <Typography variant="caption" color="text.secondary">
                          : {a.type}
                        </Typography>
                      </Box>
                    ))}
                  </Stack>
                </>
              ) : null}
            </Box>
          )}
        </Box>
      </Box>
    </SideBar>
  );
}
