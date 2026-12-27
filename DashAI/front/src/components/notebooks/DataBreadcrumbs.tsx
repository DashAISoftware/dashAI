import { useLocation, useNavigate, useParams } from "react-router-dom";
import { useTranslation } from "react-i18next";
import BackCrumb, { type CrumbItem } from "../shared/BackCrumb";
import { useDatasetsAndNotebooks } from "../custom/contexts/DatasetsAndNotebooksContext";

interface NamedItem {
  id: number;
  name: string;
}

interface BreadcrumbContext {
  datasets: NamedItem[];
  notebooks: NamedItem[];
  documents: NamedItem[];
  uploadDataloader?: { name?: string; display_name?: string } | null;
}

const DATA_ROOT = "/app/data";

export default function DataBreadcrumbs() {
  const navigate = useNavigate();
  const { pathname } = useLocation();
  const params = useParams();
  const { t } = useTranslation(["datasets", "common"]);
  const { datasets, notebooks, documents, uploadDataloader } =
    useDatasetsAndNotebooks() as unknown as BreadcrumbContext;

  const go = (path: string) => () => navigate(path);
  const root: CrumbItem = { label: t("common:data"), onClick: go(DATA_ROOT) };
  const nameOf = (items: NamedItem[]) =>
    items.find((item) => item.id === Number(params.id))?.name ??
    `#${params.id}`;

  const trail = (): CrumbItem[] => {
    if (pathname.startsWith("/app/data/new/") && params.dataloaderName) {
      return [
        root,
        {
          label: t("datasets:label.selectDataloader"),
          onClick: go("/app/data/new"),
        },
        {
          label:
            uploadDataloader?.display_name ||
            uploadDataloader?.name ||
            params.dataloaderName,
        },
      ];
    }
    if (pathname.startsWith("/app/data/new"))
      return [root, { label: t("datasets:label.selectDataloader") }];
    if (pathname.startsWith("/app/data/notebooks/new"))
      return [root, { label: t("datasets:label.createNewNotebook") }];
    if (pathname.startsWith("/app/data/documents/") && params.id)
      return [root, { label: nameOf(documents) }];
    if (pathname.startsWith("/app/data/datasets/") && params.id)
      return [root, { label: nameOf(datasets) }];
    if (pathname.startsWith("/app/data/notebooks/") && params.id)
      return [root, { label: nameOf(notebooks) }];
    return [{ label: t("common:data") }];
  };

  return <BackCrumb items={trail()} />;
}
