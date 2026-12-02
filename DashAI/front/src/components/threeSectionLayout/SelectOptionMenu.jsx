import { useState, useEffect, useMemo, useCallback } from "react";
import { Box, Button, Alert, AlertTitle, Skeleton } from "@mui/material";
import SearchBar from "./SearchBar";
import CustomLayout from "../custom/CustomLayout";
import OptionBox from "./OptionBox";
import { useTranslation } from "react-i18next";

export default function SelectOptionMenu({
  goToPrevStep = null,
  title,
  subtitle,
  options,
  loading = false,
  searchBar = false,
  showNoDatasetAlert = false,
  onGoToDatasets = null,
  goToNextStep = null,
  dataTour = null,
  dataTourTarget = null,
}) {
  const [search, setSearch] = useState("");
  const filteredOptions = options.filter((option) =>
    option.name.toLowerCase().includes(search.toLowerCase()),
  );
  const { t } = useTranslation(["common", "datasets"]);

  // Cards share a single dynamic height, sized to fit whichever card's
  // content needs the most space, so text never gets cut off. Each OptionBox
  // measures its own natural (unconstrained) height and reports it here.
  const [cardHeights, setCardHeights] = useState({});
  const visibleNames = useMemo(
    () => filteredOptions.map((option) => option.name).join("|"),
    [filteredOptions],
  );
  useEffect(() => {
    setCardHeights({});
  }, [visibleNames]);
  const handleMeasure = useCallback((name, height) => {
    setCardHeights((prev) =>
      prev[name] === height ? prev : { ...prev, [name]: height },
    );
  }, []);
  const cardHeightValues = Object.values(cardHeights);
  const cardHeight = cardHeightValues.length
    ? Math.max(...cardHeightValues)
    : null;

  return (
    <CustomLayout title={title} subtitle={subtitle} padding={0}>
      <Box
        display={"flex"}
        height={"100%"}
        width={"100%"}
        flexDirection={"column"}
        justifyContent={"flex-start"}
        sx={{ containerType: "inline-size" }}
      >
        {showNoDatasetAlert && (
          <Alert severity="warning" sx={{ mb: 4 }}>
            <AlertTitle>{t("datasets:label.noDatasetsAvailable")}</AlertTitle>
            {t("datasets:label.uploadDatasetBeforeCreatingSession")}
            {onGoToDatasets && (
              <Box sx={{ mt: 2 }}>
                <Button
                  variant="contained"
                  size="small"
                  onClick={onGoToDatasets}
                >
                  {t("datasets:button.goToDatasets")}
                </Button>
              </Box>
            )}
          </Alert>
        )}

        {searchBar && (
          <Box width={"450px"}>
            <SearchBar
              placeholder={t("common:searchPlaceholder", "Search ...")}
              value={search}
              onChange={(e) => setSearch(e.target.value)}
            />
          </Box>
        )}

        <Box
          sx={{
            display: "grid",
            gridTemplateColumns: {
              "@": "repeat(1, minmax(0, 1fr))",
              "@500": "repeat(2, minmax(0, 1fr))",
              "@800": "repeat(3, minmax(0, 1fr))",
            },
            gap: 2,
            mt: 4,
          }}
        >
          {loading
            ? Array.from({ length: 6 }).map((_, index) => (
                <Skeleton key={index} variant="rounded" height={100} />
              ))
            : null}
          {!loading &&
            filteredOptions.map((option, index) => {
              const { name, display_name, description, Icon, ...otherProps } =
                option;

              return (
                <Box key={index}>
                  <OptionBox
                    optionName={display_name}
                    description={description}
                    onClick={() => goToNextStep(option.name)}
                    Icon={Icon}
                    minHeight={cardHeight}
                    onMeasure={(height) => handleMeasure(option.name, height)}
                    dataTour={
                      dataTour && dataTourTarget && name === dataTourTarget
                        ? dataTour
                        : dataTour && !dataTourTarget
                          ? dataTour
                          : undefined
                    }
                    {...otherProps}
                  />
                </Box>
              );
            })}
        </Box>
      </Box>

      <Box
        sx={{
          display: "flex",
          justifyContent: "flex-end",
          mt: 4,
        }}
      >
        {goToPrevStep && (
          <Button variant="outlined" onClick={goToPrevStep}>
            {t("common:back")}
          </Button>
        )}
      </Box>
    </CustomLayout>
  );
}
