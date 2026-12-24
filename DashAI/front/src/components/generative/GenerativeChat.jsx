import { Box, IconButton, Tooltip, Typography } from "@mui/material";
import KeyboardArrowDownIcon from "@mui/icons-material/KeyboardArrowDown";
import UserMessage from "./UserMessage";
import ModelReply from "./ModelReply";
import RAGChatProgress from "./RAGChatProgress";
import PlatformMessage from "./PlatformMessage";
import {
  cancelProcessById,
  deleteProcessById,
  getProcessById,
  getProcessesBySessionId,
  retryProcessById,
} from "../../api/process";
import {
  Fragment,
  useState,
  useEffect,
  useRef,
  useMemo,
  useCallback,
} from "react";
import { Virtuoso } from "react-virtuoso";
import { postProcess } from "../../api/process";
import { enqueueGenerativeProcessJob } from "../../api/job";
import { startJobQueue } from "../../api/job";
import { getHistoryBySessionId, getSessionById } from "../../api/session";
import {
  getComponentById,
  getComponentDownloadStatus,
} from "../../api/component";
import { getRelatedComponents } from "../../api/generativeTask";
import {
  getChunkingComponents,
  getQueryTransformationComponents,
  getRetrieverComponents,
} from "../../api/rag";
import { useDatasetsAndNotebooks } from "../custom/contexts/DatasetsAndNotebooksContext";
import ChatHeader from "./ChatHeader";
import ComponentDownloadControl, {
  useComponentDownloadState,
} from "../models/model/ComponentDownloadControl";
import CredentialsDialog from "../credentials/CredentialsDialog";
import {
  useCredentialStatuses,
  getComponentCredentialState,
  credentialToFocus,
} from "../credentials/credentialStatus";
import VpnKeyOutlinedIcon from "@mui/icons-material/VpnKeyOutlined";
import { useSnackbar } from "notistack";
import { getApiErrorMessage } from "../../utils/apiError";
import { isRunSettled } from "../../utils/runStatus";
import { getDateLocale } from "../../utils/localize";
import { MediaInput } from "./MediaInput";
import SourcesDisplay from "./SourcesDisplay";
import { useTranslation } from "react-i18next";
import { useGenerative } from "./GenerativeContext";
import {
  parseRAGTraceRow,
  resolveRAGProgressText,
  splitRAGOutputRows,
} from "./utils";
import { RAG_WORKFLOW_NAME } from "../../constants/generativeWorkflows";
import LoadingText from "../shared/LoadingText";

const POLL_INTERVAL_MS = 1500;
const STOP_POLL_INTERVAL_MS = 300;
const STOP_POLL_CAP_MS = 35000;
import DashButton from "../shared/DashButton";
import { DEVICE_KEY, deviceLabel, propertyLabel } from "./generativeTypes";
import { noneText, optionLabel } from "../../utils/paramDisplay";
import ChatHistoryEvent from "./ChatHistoryEvent";

const VIRTUALIZE_AFTER = 60;

const isComponentValue = (value) =>
  Boolean(value) &&
  typeof value === "object" &&
  !Array.isArray(value) &&
  typeof value.component === "string";

const isPlainObject = (value) =>
  Boolean(value) &&
  typeof value === "object" &&
  !Array.isArray(value) &&
  !isComponentValue(value);

const isMultilineText = (value) =>
  typeof value === "string" && value.includes("\n");

const sameValue = (a, b) => JSON.stringify(a) === JSON.stringify(b);

const collectComponentNames = (value, names = new Set()) => {
  if (Array.isArray(value)) {
    value.forEach((item) => collectComponentNames(item, names));
  } else if (isComponentValue(value)) {
    names.add(value.component);
    collectComponentNames(value.params ?? {}, names);
  } else if (isPlainObject(value)) {
    Object.values(value).forEach((item) => collectComponentNames(item, names));
  }
  return names;
};

const EXCERPT_LENGTH = 40;
const EXCERPT_LEAD = 14;

const excerpt = (line, start) => {
  const text = line ?? "";
  const body = text.slice(start, start + EXCERPT_LENGTH).trim();
  if (!body) return "";
  const lead = start > 0 ? "…" : "";
  const tail = start + EXCERPT_LENGTH < text.length ? "…" : "";
  return `${lead}${body}${tail}`;
};

const changedLines = (oldText, newText) => {
  const oldLines = String(oldText ?? "").split("\n");
  const newLines = String(newText ?? "").split("\n");
  const length = Math.max(oldLines.length, newLines.length);
  for (let index = 0; index < length; index += 1) {
    const oldLine = oldLines[index] ?? "";
    const newLine = newLines[index] ?? "";
    if (oldLine !== newLine) {
      let prefix = 0;
      while (
        prefix < oldLine.length &&
        prefix < newLine.length &&
        oldLine[prefix] === newLine[prefix]
      ) {
        prefix += 1;
      }
      const target = Math.max(0, prefix - EXCERPT_LEAD);
      const space = oldLine.lastIndexOf(" ", target);
      const start = target > 0 && space >= 0 ? space + 1 : 0;
      return [excerpt(oldLine, start), excerpt(newLine, start)];
    }
  }
  return ["", ""];
};

/**
 * Extracts the user's message text from a process's input rows.
 *
 * Text sessions store `[(input, "str")]`, and legacy rows may also be plain strings,
 * so we keep the last non-empty row whose data_type is "str".
 *
 * @param {Array<{data_type?: string, data?: unknown}>|null|undefined} input
 *   Process input rows.
 * @returns {string} The user's message, or "" when none can be resolved.
 */
const extractUserMessage = (input) => {
  if (!Array.isArray(input)) return "";
  let message = "";
  for (const row of input) {
    if (row?.data_type !== "str") continue;
    if (typeof row.data === "string" && row.data.length > 0) {
      message = row.data;
    }
  }
  return message;
};

/**
 * The conversation view, shared by every generative task.
 *
 * @param {object} props
 * @param {object} [props.indexStatus] - For RAG sessions, the backend-reported
 *   indexing state. The composer is disabled while a run is in flight: the
 *   retriever cannot answer over chunks that are still being written.
 * @param {string} [props.generatorName] - For RAG sessions, the generator
 *   selected in the configuration panel, saved or not. The composer is blocked
 *   while it is not downloaded, like a normal session's model.
 * @param {Function} [props.onProcessSettled] - Called when a message finishes
 *   or fails. A RAG session uses it to reread its index status, since the
 *   chat job indexes on its own when the index is missing.
 * @returns {JSX.Element} The chat.
 */
export default function GenerativeChat({
  indexStatus,
  generatorName,
  onProcessSettled,
}) {
  const {
    selectedSessionId: sessionId,
    selectedTaskName: taskName,
    selectedWorkflowName: workflowName,
    tasks,
    paramsVersion,
    setParamsVersion,
    fetchSessions,
  } = useGenerative();

  const taskMetadata = useMemo(
    () => tasks?.find((t) => t.name === taskName)?.metadata,
    [tasks, taskName],
  );
  const inputsCardinality = useMemo(
    () => taskMetadata?.inputs ?? { str: 1 },
    [taskMetadata],
  );

  const [history, setHistory] = useState([]);
  const [messages, setMessages] = useState([]);
  const [messagesWithHistory, setMessagesWithHistory] = useState([]);
  const [isLoadingMessage, setIsLoadingMessage] = useState(false);
  const [stoppingSince, setStoppingSince] = useState(() => new Map());
  // A question asked mid-index would retrieve over chunks that are still being
  // written, so the composer waits for the run to finish.
  const isIndexing = indexStatus?.status === "indexing";
  const chatContainerRef = useRef(null);
  const isAtBottomRef = useRef(true);
  const [showScrollButton, setShowScrollButton] = useState(false);
  const [sessionInfo, setSessionInfo] = useState(null);
  const [modelComponent, setModelComponent] = useState(null);
  const [modelsByName, setModelsByName] = useState({});
  const [componentPropertiesByName, setComponentPropertiesByName] = useState(
    {},
  );
  const [nestedComponentNames, setNestedComponentNames] = useState({});
  const requestedComponentsRef = useRef(new Set());
  const [credentialsDialogOpen, setCredentialsDialogOpen] = useState(false);
  const { enqueueSnackbar } = useSnackbar();
  const { t, i18n } = useTranslation([
    "generative",
    "credentials",
    "configurableObject",
  ]);
  const dateLocale = getDateLocale(i18n.language);
  const pollingProcessIdsRef = useRef(new Set());
  const virtuosoRef = useRef(null);
  const [scrollParent, setScrollParent] = useState(null);
  const setChatContainer = useCallback((element) => {
    chatContainerRef.current = element;
    setScrollParent(element);
  }, []);
  const virtualized = messagesWithHistory.length > VIRTUALIZE_AFTER;

  const scrollToBottom = (force = false) => {
    const el = chatContainerRef.current;
    if (!el) return;

    // Force on new message; otherwise only follow if user is already near
    // the bottom, so polling updates don't yank the view down mid read.
    const distanceFromBottom = el.scrollHeight - el.scrollTop - el.clientHeight;
    if (force || distanceFromBottom <= 100) {
      if (virtualized && virtuosoRef.current) {
        virtuosoRef.current.scrollToIndex({ index: "LAST", align: "end" });
      } else {
        el.scrollTop = el.scrollHeight;
      }
    }
  };

  const handleScroll = () => {
    const el = chatContainerRef.current;
    if (!el) return;
    const distanceFromBottom = el.scrollHeight - el.scrollTop - el.clientHeight;
    // Remember the user's position before any content change repaints, so the
    // scroll effect can decide whether to follow without re measuring stale.
    isAtBottomRef.current = distanceFromBottom <= 100;
    setShowScrollButton(distanceFromBottom > 100);
  };

  const getSessionInfo = () => {
    getSessionById(sessionId).then((response) => {
      setSessionInfo(response);
    });
  };

  // Resolve the session model's metadata plus a reconciled download status, so
  // the chat can block input and offer a download when the weights are missing
  // (e.g. after switching to a not downloaded model or deleting its download).
  const isRAGSession = workflowName === RAG_WORKFLOW_NAME;
  const canStopReplies = !isRAGSession && Boolean(taskMetadata?.outputs?.str);
  const modelName = generatorName || sessionInfo?.model_name;
  const refreshModelStatus = () => {
    if (!modelName) {
      setModelComponent(null);
      return;
    }
    Promise.all([
      getComponentById(modelName),
      getComponentDownloadStatus(modelName),
    ])
      .then(([component, status]) => {
        setModelComponent({ ...component, downloaded: status.downloaded });
      })
      .catch(() => setModelComponent(null));
  };

  useEffect(() => {
    refreshModelStatus();
  }, [modelName, paramsVersion]);

  // Map component name -> display name for the task's models, used to render
  // model change history events with friendly names instead of class names.
  useEffect(() => {
    const currentTaskName = sessionInfo?.task_name;
    if (!currentTaskName) return;
    getRelatedComponents(currentTaskName)
      .then((components) => {
        const map = {};
        const properties = {};
        (components || []).forEach((c) => {
          map[c.name] = c.display_name || c.name;
          properties[c.name] = c.schema?.properties ?? {};
        });
        setModelsByName(map);
        setComponentPropertiesByName((previous) => ({
          ...previous,
          ...properties,
        }));
      })
      .catch(() => setModelsByName({}));
  }, [sessionInfo?.task_name]);

  const [ragComponentsByName, setRagComponentsByName] = useState({});
  useEffect(() => {
    if (!isRAGSession) return;
    let cancelled = false;
    Promise.allSettled([
      getChunkingComponents(),
      getRetrieverComponents("BaseRetriever"),
      getQueryTransformationComponents(),
    ]).then((results) => {
      if (cancelled) return;
      const map = {};
      const properties = {};
      results.forEach((result) => {
        if (result.status !== "fulfilled") return;
        (result.value || []).forEach((c) => {
          map[c.name] = c.display_name || c.name;
          properties[c.name] = c.schema?.properties ?? {};
        });
      });
      setRagComponentsByName(map);
      setComponentPropertiesByName((previous) => ({
        ...previous,
        ...properties,
      }));
    });
    return () => {
      cancelled = true;
    };
  }, [isRAGSession, i18n.language]);

  const { documents: dataDocuments } = useDatasetsAndNotebooks() ?? {};
  const documentNamesById = useMemo(
    () =>
      new Map((dataDocuments ?? []).map((doc) => [String(doc.id), doc.name])),
    [dataDocuments],
  );

  // Use the live download state so an in-progress download keeps the input
  // blocked even when the backend already reports the (partial) files as
  // present, and unblocks the moment the download actually finishes.
  const { downloaded: liveDownloaded, downloading: liveDownloading } =
    useComponentDownloadState(modelComponent || { name: modelName || "" });
  // A model is usable only when its required credentials are authenticated AND
  // its weights are present. Credentials gate first: the download itself is
  // blocked until they are satisfied (see ComponentDownloadControl).
  const { statuses: credentialStatuses, loaded: credentialsLoaded } =
    useCredentialStatuses();
  const { locked: credentialsLocked, requiredPlatforms } =
    getComponentCredentialState(
      modelComponent || {},
      credentialStatuses,
      credentialsLoaded,
    );
  const downloadNeeded =
    Boolean(modelComponent?.metadata?.requires_download) &&
    !(liveDownloaded && !liveDownloading);
  const modelBlocked =
    Boolean(modelComponent) && (credentialsLocked || downloadNeeded);

  const getMessages = () => {
    getProcessesBySessionId(sessionId).then((response) => {
      setIsLoadingMessage(false);
      setMessages(response);
    });
  };

  const getHistory = () => {
    getHistoryBySessionId(sessionId).then((response) => {
      setHistory(response);
    });
  };

  const handleSendMessage = (input) => {
    setIsLoadingMessage(true);

    // Without the error handling the composer stays disabled forever and says
    // nothing. A RAG session starts with no documents, so the backend refusing
    // the first message is a routine outcome, not an exceptional one.
    const reportFailure = (error) => {
      console.error("Failed to send message:", error);
      setIsLoadingMessage(false);
      enqueueSnackbar(
        getApiErrorMessage(error, t("generative:error.failedToSendMessage")),
        { variant: "error" },
      );
    };

    // Rejects only when the message never became a turn, so the composer can
    // give it back (#969). Once the turn exists it is on screen.
    return postProcess(sessionId, input).then(
      (response) => {
        // Add the new message to the chat
        setMessages((prevMessages) => [...prevMessages, response]);

        // Enqueue the generative process job
        return enqueueGenerativeProcessJob(response.id)
          .then(() => startJobQueue(true))
          .then(() => {
            setIsLoadingMessage(false);
          })
          .catch(reportFailure);
      },
      (error) => {
        reportFailure(error);
        throw error;
      },
    );
  };

  // A failed turn is removed, or reset and queued again with the same input
  // (its files stay on the server), in its place in the conversation (#969).
  const handleDismissFailed = (processId) => {
    deleteProcessById(processId)
      .then(() => setMessages((prev) => prev.filter((m) => m.id !== processId)))
      .catch((error) =>
        enqueueSnackbar(
          getApiErrorMessage(error, t("generative:error.dismissFailed")),
          { variant: "error" },
        ),
      );
  };

  const liveReplyIds = useMemo(
    () => messages.filter((m) => !isRunSettled(m.status)).map((m) => m.id),
    [messages],
  );
  const stopping =
    liveReplyIds.length > 0 &&
    liveReplyIds.every((id) => stoppingSince.has(id));

  const setStopping = (processId, value) =>
    setStoppingSince((prev) => {
      const next = new Map(prev);
      if (value) next.set(processId, Date.now());
      else next.delete(processId);
      return next;
    });

  const replaceMessage = (process) =>
    setMessages((prev) => prev.map((m) => (m.id === process.id ? process : m)));

  const stopReply = (processId) => {
    setStopping(processId, true);
    cancelProcessById(processId)
      .then(replaceMessage)
      .catch((error) => {
        setStopping(processId, false);
        if (error?.response?.status === 409) {
          getProcessById(processId)
            .then(replaceMessage)
            .catch(() => {});
          return;
        }
        enqueueSnackbar(t("generative:error.stopFailed"), { variant: "error" });
      });
  };

  const handleStopReplies = () =>
    liveReplyIds.filter((id) => !stoppingSince.has(id)).forEach(stopReply);

  const handleRetryFailed = (processId) => {
    retryProcessById(processId)
      .then((process) => {
        setStopping(processId, false);
        setMessages((prev) =>
          prev.map((m) => (m.id === processId ? process : m)),
        );
        return enqueueGenerativeProcessJob(processId).then(() =>
          startJobQueue(true),
        );
      })
      .catch((error) =>
        enqueueSnackbar(
          getApiErrorMessage(error, t("generative:error.retryFailed")),
          { variant: "error" },
        ),
      );
  };

  useEffect(() => {
    getMessages();
    getSessionInfo();
    getHistory();
  }, [sessionId, paramsVersion]);

  useEffect(() => {
    setMessages([]);
  }, [taskName]);

  const prevMessageCountRef = useRef(0);
  useEffect(() => {
    const isNewMessage =
      messagesWithHistory.length > prevMessageCountRef.current;
    prevMessageCountRef.current = messagesWithHistory.length;
    // Follow on a new message, or when the user was pinned to the bottom
    // before this update (e.g. the model reply replacing the waiting bubble).
    scrollToBottom(isNewMessage || isAtBottomRef.current);
  }, [messagesWithHistory]);

  useEffect(() => {
    if (isIndexing) scrollToBottom();
  }, [isIndexing]);

  useEffect(() => {
    if (messages.length === 0) return;

    // Finished (3) and failed (4) turns are done: a failed turn stays in
    // the conversation with its error, and is not polled again (#969).
    const isDone = (m) => isRunSettled(m.status);
    const stopDeadline = Math.max(
      0,
      ...messages
        .filter((m) => !isDone(m) && stoppingSince.has(m.id))
        .map((m) => stoppingSince.get(m.id) + STOP_POLL_CAP_MS),
    );
    const stopInFlight = stopDeadline > Date.now();

    const poll = () => {
      const unfinished = messages.filter(
        (m) => !isDone(m) && !pollingProcessIdsRef.current.has(m.id),
      );

      if (unfinished.length === 0) {
        if (messages.every(isDone)) {
          clearInterval(intervalId); // nothing left to poll
        }
        return;
      }

      // Fetch latest status for each unfinished process
      unfinished.forEach((msg) => {
        pollingProcessIdsRef.current.add(msg.id);
        getProcessById(msg.id)
          .then((process) => {
            // A settled turn may have reindexed the session (RAG).
            if (isRunSettled(process.status)) {
              onProcessSettled?.();
            }
            // Update progress, the final result or the error: a failed turn
            // keeps its input and shows its error in place (#969).
            setMessages((prev) =>
              prev.map((m) => (m.id === process.id ? process : m)),
            );
          })
          .catch((error) => {
            if (error?.response?.status === 404) {
              setMessages((prev) => prev.filter((m) => m.id !== msg.id));
            } else {
              console.error("Failed to poll generative process:", error);
            }
          })
          .finally(() => {
            pollingProcessIdsRef.current.delete(msg.id);
          });
      });
    };

    let intervalId = setInterval(
      poll,
      stopInFlight ? STOP_POLL_INTERVAL_MS : POLL_INTERVAL_MS,
    );
    const capId = stopInFlight
      ? setTimeout(() => {
          clearInterval(intervalId);
          intervalId = setInterval(poll, POLL_INTERVAL_MS);
        }, stopDeadline - Date.now())
      : null;

    return () => {
      clearInterval(intervalId);
      clearTimeout(capId);
    };
  }, [messages, stoppingSince]);

  useEffect(() => {
    let messagesObject = messages.map((process) => {
      // Check if there's reference data in the output (only for RAG sessions)
      let referenceOutput = null;
      let queriesOutput = null;
      let traceOutput = null;
      let mainOutput = process.output;

      if (isRAGSession) {
        // Partition rows by data_type so the new 5-row format (Queries, Dict,
        // Trace, Timings, str) and the legacy 2-row format (Dict, str) are all
        // handled and row order is irrelevant.
        const { queryRow, referenceRow, traceRow, messageRows } =
          splitRAGOutputRows(process.output);
        // Message rows exclude the Dict, Queries, Trace and Timings rows, so
        // none leaks into the rendered chat bubbles.
        mainOutput = messageRows;

        // New "Queries" row: carried on the message for future display only,
        // not rendered yet.
        if (queryRow) {
          try {
            const parsedQueries = JSON.parse(queryRow.data);
            queriesOutput = Array.isArray(parsedQueries) ? parsedQueries : null;
          } catch (e) {
            console.log("Could not parse queries data:", e);
          }
        }

        // New "Trace" row: carried on the message for future display only, not
        // rendered yet. A malformed payload resolves to null (no crash).
        traceOutput = parseRAGTraceRow(traceRow);

        // Look for the Dict type output that contains reference information
        const referenceItem = referenceRow;
        if (referenceItem) {
          try {
            // The data might be a Python dict string, try to parse it as JSON
            let dataStr = referenceItem.data;

            // If it starts with { but isn't valid JSON, it might be a Python dict
            // Try to convert Python dict format to JSON format
            if (dataStr.startsWith("{") && !dataStr.startsWith('{"')) {
              // Replace Python dict format with JSON format
              dataStr = dataStr
                .replace(/'/g, '"') // Replace single quotes with double quotes
                .replace(/True/g, "true") // Replace Python True with JSON true
                .replace(/False/g, "false") // Replace Python False with JSON false
                .replace(/None/g, "null"); // Replace Python None with JSON null
            }

            const parsedData = JSON.parse(dataStr);
            referenceOutput = parsedData;
          } catch (e) {
            console.log("Could not parse reference data:", e);
            console.log("Original data:", referenceItem.data);
            // If parsing fails, try to extract info using regex as fallback for multiple references
            try {
              // Updated regex to capture all fields: document_id, document_name, document_position, text
              const matches = [
                ...referenceItem.data.matchAll(
                  /(\d+):\s*\{\s*['"]?document_id['"]?\s*:\s*(\d+).*?['"]?document_name['"]?\s*:\s*['"]([^'"]*)['"]\s*.*?['"]?document_position['"]?\s*:\s*(\d+).*?['"]?text['"]?\s*:\s*['"]([^'"]*)['"]/gs,
                ),
              ];

              if (matches.length > 0) {
                referenceOutput = {};
                matches.forEach((match) => {
                  const refId = match[1];
                  referenceOutput[refId] = {
                    document_id: parseInt(match[2]),
                    document_name: match[3],
                    document_position: parseInt(match[4]),
                    text: match[5],
                  };
                });
              }
            } catch (fallbackError) {
              console.log("Fallback parsing also failed:", fallbackError);
            }
          }
        }
      }

      return {
        type: "message",
        timestamp: process.created,
        id: process.id,
        input: process.input,
        userMessage: extractUserMessage(process.input),
        output: mainOutput,
        referenceOutput: referenceOutput,
        queriesOutput: queriesOutput,
        traceOutput: traceOutput,
        status: process.status,
        end_time: process.end_time,
        progress: process.progress ?? null,
      };
    });

    let historyObject = history.map((entry) => {
      const isModelChange = entry.changes.some((c) => c.parameter === "model");
      return {
        type: "history",
        timestamp: entry.timestamp,
        id: entry.id,
        isModelChange,
        changes: entry.changes.flatMap((change) => {
          const isModel = change.parameter === "model";
          const nested =
            !isModel &&
            isComponentValue(change.oldValue) &&
            isComponentValue(change.newValue) &&
            change.oldValue.component === change.newValue.component
              ? nestedChangeRows(
                  change.oldValue,
                  change.newValue,
                  change.parameter,
                  null,
                  0,
                )
              : [];
          if (nested.length > 0) return nested;
          const property =
            modelComponent?.schema?.properties?.[change.parameter];
          const ragLabel = isRAGSession
            ? ragParameterLabel(change.parameter)
            : null;
          const label = isModel
            ? t("generative:label.sessionModel")
            : ragLabel || propertyLabel(change.parameter, property);
          const format = (value) => {
            if (isModel) return modelsByName[value] || value;
            if (
              change.parameter === DEVICE_KEY &&
              value !== null &&
              value !== undefined &&
              value !== ""
            )
              return deviceLabel(value, property);
            return (
              optionLabel(property, value) ??
              (formatHistoryValue(value, change.parameter) ||
                noneText(property, t))
            );
          };
          return {
            key: change.parameter,
            label,
            from: format(change.oldValue) || t("common:none"),
            to: format(change.newValue) || t("common:none"),
          };
        }),
      };
    });

    let combinedMessages = [...messagesObject, ...historyObject];
    combinedMessages.sort(
      (a, b) => new Date(a.timestamp) - new Date(b.timestamp),
    );
    setMessagesWithHistory(combinedMessages);
  }, [
    messages,
    history,
    isRAGSession,
    modelComponent,
    ragComponentsByName,
    componentPropertiesByName,
    nestedComponentNames,
    documentNamesById,
  ]);

  useEffect(() => {
    const names = new Set();
    history.forEach((entry) =>
      (entry.changes ?? []).forEach((change) => {
        collectComponentNames(change.oldValue, names);
        collectComponentNames(change.newValue, names);
      }),
    );
    const language = i18n.language;
    const missing = [...names].filter(
      (name) => !requestedComponentsRef.current.has(`${language}:${name}`),
    );
    if (missing.length === 0) return;
    missing.forEach((name) =>
      requestedComponentsRef.current.add(`${language}:${name}`),
    );
    let cancelled = false;
    Promise.allSettled(missing.map((name) => getComponentById(name))).then(
      (results) => {
        if (cancelled) return;
        const labels = {};
        const properties = {};
        results.forEach((result, index) => {
          if (result.status !== "fulfilled" || !result.value) return;
          const component = result.value;
          labels[missing[index]] = component.display_name || missing[index];
          properties[missing[index]] = component.schema?.properties ?? {};
        });
        setNestedComponentNames((previous) => ({ ...previous, ...labels }));
        setComponentPropertiesByName((previous) => ({
          ...previous,
          ...properties,
        }));
      },
    );
    return () => {
      cancelled = true;
    };
  }, [history, i18n.language]);

  const ragParameterLabel = (parameter) => {
    switch (parameter) {
      case "chunking_model":
        return t("generative:history.ragParameters.chunkingModel");
      case "query_transformation":
        return t("generative:history.ragParameters.queryTransformation");
      case "retriever_model":
        return t("generative:history.ragParameters.retrieverModel");
      case "generation_model":
        return t("generative:history.ragParameters.generationModel");
      case "prompt":
        return t("generative:history.ragParameters.prompt");
      case "documents":
        return t("generative:history.ragParameters.documents");
      default:
        return null;
    }
  };

  const componentLabel = (name) =>
    modelsByName[name] ||
    ragComponentsByName[name] ||
    nestedComponentNames[name] ||
    name;

  const formatNestedValue = (value, property) => {
    const named = optionLabel(property, value);
    if (named !== undefined) return named;
    if (value === null || value === undefined || value === "")
      return noneText(property, t);
    if (typeof value === "boolean")
      return t(value ? "common:on" : "common:off");
    if (isComponentValue(value)) return componentLabel(value.component);
    if (Array.isArray(value)) {
      if (value.length === 0) return t("common:none");
      return value
        .map((item) => formatNestedValue(item))
        .join(t("common:listSeparator"));
    }
    if (isPlainObject(value)) {
      try {
        return JSON.stringify(value);
      } catch {
        return String(value);
      }
    }
    return String(value);
  };

  const nestedChangeRows = (
    oldValue,
    newValue,
    key,
    label,
    depth,
    owner,
    property,
  ) => {
    if (sameValue(oldValue, newValue)) return [];
    if (
      isComponentValue(oldValue) &&
      isComponentValue(newValue) &&
      oldValue.component === newValue.component
    ) {
      const properties = componentPropertiesByName[newValue.component] ?? {};
      const oldParams = oldValue.params ?? {};
      const newParams = newValue.params ?? {};
      return [
        ...new Set([...Object.keys(oldParams), ...Object.keys(newParams)]),
      ].flatMap((param) =>
        nestedChangeRows(
          oldParams[param],
          newParams[param],
          `${key}.${param}`,
          propertyLabel(param, properties[param]),
          depth + 1,
          depth > 0 ? componentLabel(newValue.component) : null,
          properties[param],
        ),
      );
    }
    if (
      Array.isArray(oldValue) &&
      Array.isArray(newValue) &&
      oldValue.length === newValue.length &&
      oldValue.every(
        (item, index) =>
          isComponentValue(item) &&
          isComponentValue(newValue[index]) &&
          item.component === newValue[index].component,
      )
    ) {
      return oldValue.flatMap((item, index) =>
        nestedChangeRows(
          item,
          newValue[index],
          `${key}.${index}`,
          label,
          depth,
        ),
      );
    }
    if (isPlainObject(oldValue) && isPlainObject(newValue)) {
      return [
        ...new Set([...Object.keys(oldValue), ...Object.keys(newValue)]),
      ].flatMap((param) =>
        nestedChangeRows(
          oldValue[param],
          newValue[param],
          `${key}.${param}`,
          propertyLabel(param, undefined),
          depth + 1,
          owner,
        ),
      );
    }
    const setting = label ?? key;
    const [from, to] =
      isMultilineText(oldValue) || isMultilineText(newValue)
        ? changedLines(oldValue, newValue)
        : [
            formatNestedValue(oldValue, property),
            formatNestedValue(newValue, property),
          ];
    return [
      {
        key,
        label: owner
          ? t("generative:history.settingOf", { setting, component: owner })
          : setting,
        from: from || t("common:none"),
        to: to || t("common:none"),
      },
    ];
  };

  const formatDocumentList = (ids) => {
    if (ids.length === 0) return t("common:none");
    const names = ids
      .map((id) => documentNamesById.get(String(id)))
      .filter(Boolean);
    const unknown = ids.length - names.length;
    if (unknown > 0)
      names.push(
        t("generative:chat.otherDocuments", {
          count: unknown,
        }),
      );
    return names.join(", ");
  };

  const formatHistoryValue = (value, parameter) => {
    if (value === null || value === undefined) {
      return "";
    }

    if (parameter === "documents" && Array.isArray(value)) {
      return formatDocumentList(value);
    }

    if (typeof value === "string") {
      return value;
    }

    if (typeof value === "boolean") {
      return t(value ? "common:on" : "common:off");
    }

    if (typeof value === "number") {
      return String(value);
    }

    if (typeof value === "object") {
      if (value.component) {
        return componentLabel(value.component);
      }

      try {
        return JSON.stringify(value);
      } catch (error) {
        return String(value);
      }
    }

    return String(value);
  };

  const formatTime = (value) =>
    value ? new Date(value).toLocaleTimeString(dateLocale) : null;

  const indexingNotice =
    indexStatus?.status === "not_indexed" || indexStatus?.status === "stale";

  const renderEntry = (message) => (
    <Box width="100%" mt={virtualized ? 0 : 1} pt={virtualized ? 2 : 0}>
      {message.type === "history" ? (
        <ChatHistoryEvent
          isModelChange={message.isModelChange}
          changes={message.changes}
          time={formatTime(message.timestamp)}
        />
      ) : (
        <>
          <UserMessage
            input={message.input}
            time={formatTime(message.timestamp)}
          />
          {!isRunSettled(message.status) &&
          resolveRAGProgressText(message.progress) ? (
            <Box mb={4}>
              <RAGChatProgress progress={message.progress} />
            </Box>
          ) : (
            <ModelReply
              status={message.status}
              output={message.output}
              references={message.referenceOutput}
              endTime={formatTime(message.end_time)}
              sources={
                message.status === 3 &&
                isRAGSession &&
                (message.referenceOutput || message.traceOutput) ? (
                  <SourcesDisplay
                    references={message.referenceOutput}
                    trace={message.traceOutput}
                    userMessage={message.userMessage}
                    sessionId={sessionId}
                  />
                ) : null
              }
              onRetry={() => handleRetryFailed(message.id)}
              onDismiss={() => handleDismissFailed(message.id)}
            />
          )}
          {!isRunSettled(message.status) && indexingNotice && (
            <Box mb={4}>
              <PlatformMessage>
                <Typography variant="body1">
                  <LoadingText>
                    {indexStatus.status === "stale"
                      ? t("generative:rag.index.reindexingChatBlocked")
                      : t("generative:rag.index.indexingChatBlocked")}
                  </LoadingText>
                </Typography>
              </PlatformMessage>
            </Box>
          )}
        </>
      )}
    </Box>
  );

  return (
    <Box
      display="flex"
      flexDirection="column"
      justifyContent="flex-start"
      alignItems="center"
      width={"100%"}
      height={"100%"}
      sx={{ overflow: "hidden", minHeight: 0 }}
    >
      <ChatHeader
        session={sessionInfo}
        isRAG={isRAGSession}
        history={history}
        schemaProperties={modelComponent?.schema?.properties}
        onModelChanged={() => {
          getSessionInfo();
          fetchSessions();
          setParamsVersion((v) => v + 1);
        }}
        onRenamed={getSessionInfo}
      />

      {/* Chat display */}
      <Box
        sx={{
          position: "relative",
          display: "flex",
          flex: 1,
          minHeight: 0,
          width: "100%",
        }}
      >
        <Box
          display="flex"
          flexDirection="column"
          justifyContent="flex-start"
          alignItems="flex-start"
          gap={1}
          width={"100%"}
          flex={1}
          minHeight={0}
          overflow={"auto"}
          mt={1}
          p={2}
          ref={setChatContainer}
          onScroll={handleScroll}
        >
          {virtualized && scrollParent ? (
            <Virtuoso
              ref={virtuosoRef}
              customScrollParent={scrollParent}
              data={messagesWithHistory}
              increaseViewportBy={800}
              initialTopMostItemIndex={{ index: "LAST", align: "end" }}
              computeItemKey={(_, message) => `${message.type}_${message.id}`}
              style={{ width: "100%" }}
              itemContent={(_, message) => renderEntry(message)}
            />
          ) : (
            messagesWithHistory?.map((message) => (
              <Fragment key={`${message.type}_${message.id}`}>
                {renderEntry(message)}
              </Fragment>
            ))
          )}
          {isIndexing && (
            <Box width="100%" mt={1} mb={4}>
              <PlatformMessage>
                <Typography variant="body1">
                  <LoadingText>
                    {indexStatus.reindexing
                      ? t("generative:rag.index.reindexingChatBlocked")
                      : t("generative:rag.index.indexingChatBlocked")}
                  </LoadingText>
                </Typography>
              </PlatformMessage>
            </Box>
          )}
        </Box>

        {showScrollButton && (
          <Tooltip
            title={t("generative:label.scrollToBottom")}
            placement="left"
          >
            <IconButton
              onClick={() => scrollToBottom(true)}
              aria-label={t("generative:label.scrollToBottom")}
              sx={{
                position: "absolute",
                bottom: 16,
                right: 16,
                bgcolor: "background.paper",
                border: 1,
                borderColor: "divider",
                boxShadow: 2,
                "&:hover": { bgcolor: "background.paper" },
              }}
            >
              <KeyboardArrowDownIcon />
            </IconButton>
          </Tooltip>
        )}
      </Box>

      {/* Chat input, or a download prompt when the model is not available */}
      <Box sx={{ width: "100%", flexShrink: 0, px: 4, pt: 2, pb: 4 }}>
        {modelBlocked ? (
          <Box
            sx={{
              width: "100%",
              display: "flex",
              flexDirection: "column",
              alignItems: "center",
              gap: 2,
              p: 3,
              borderRadius: (theme) => `${theme.layout.radius.surface}px`,
              border: (theme) => `1px solid ${theme.palette.ui.borderMed}`,
              bgcolor: "background.box",
            }}
          >
            <Typography variant="body2" color="text.secondary">
              {credentialsLocked
                ? t("generative:label.modelRequiresCredentials", {
                    platform: requiredPlatforms,
                  })
                : t("generative:label.modelNotDownloaded")}
            </Typography>
            {credentialsLocked ? (
              <DashButton
                tone="secondary"
                startIcon={<VpnKeyOutlinedIcon />}
                onClick={() => setCredentialsDialogOpen(true)}
              >
                {t("credentials:manage")}
              </DashButton>
            ) : (
              <ComponentDownloadControl
                component={modelComponent}
                onStatusChange={() => refreshModelStatus()}
              />
            )}
          </Box>
        ) : (
          <>
            <MediaInput
              key={sessionId}
              onSendMessage={handleSendMessage}
              isLoading={isLoadingMessage || isIndexing}
              inputsCardinality={inputsCardinality}
              canStop={canStopReplies && liveReplyIds.length > 0}
              stopping={stopping}
              onStop={handleStopReplies}
            />
          </>
        )}
      </Box>

      <CredentialsDialog
        open={credentialsDialogOpen}
        onClose={() => setCredentialsDialogOpen(false)}
        focusName={credentialToFocus(modelComponent)}
      />
    </Box>
  );
}
