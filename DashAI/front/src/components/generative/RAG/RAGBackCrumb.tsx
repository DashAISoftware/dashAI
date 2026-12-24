import { useNavigate } from "react-router-dom";
import { useTranslation } from "react-i18next";
import BackCrumb, { type CrumbItem } from "../../shared/BackCrumb";
import { useGenerative } from "../GenerativeContext";

const RAG_ROOT = "/app/generative/rag";

interface GenerativeSelection {
  setSelectedSessionId?: (id: number | null) => void;
  setSelectedTaskName?: (name: string | null) => void;
  setSelectedDisplayName?: (name: string | null) => void;
  setStepIndex?: (index: number) => void;
}

interface RAGBackCrumbProps {
  page: "create" | "prompts" | "notFound";
}

export default function RAGBackCrumb({ page }: RAGBackCrumbProps) {
  const { t } = useTranslation(["generative"]);
  const navigate = useNavigate();
  const {
    setSelectedSessionId,
    setSelectedTaskName,
    setSelectedDisplayName,
    setStepIndex,
  } = (useGenerative() ?? {}) as GenerativeSelection;

  const openGenerative = () => {
    setSelectedSessionId?.(null);
    setSelectedTaskName?.(null);
    setSelectedDisplayName?.(null);
    setStepIndex?.(0);
    navigate("/app/generative");
  };

  const openRag = () => {
    setSelectedSessionId?.(null);
    setSelectedDisplayName?.(null);
    setStepIndex?.(0);
    navigate(RAG_ROOT);
  };

  const items: CrumbItem[] = [
    {
      label: t("generative:rag.breadcrumbs.generative"),
      onClick: openGenerative,
    },
    page === "create"
      ? { label: t("generative:rag.breadcrumbs.rag") }
      : { label: t("generative:rag.breadcrumbs.rag"), onClick: openRag },
  ];
  if (page === "prompts")
    items.push({ label: t("generative:rag.breadcrumbs.prompts") });
  if (page === "notFound")
    items.push({ label: t("generative:rag.session.notFound") });

  return <BackCrumb items={items} />;
}
