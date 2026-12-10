import { Box, Button, Divider, IconButton, Typography } from "@mui/material";
import ArrowRightAltIcon from "@mui/icons-material/ArrowRightAlt";
import KeyboardArrowDownIcon from "@mui/icons-material/KeyboardArrowDown";
import StopIcon from "@mui/icons-material/Stop";
import { ChatBubble } from "./ChatBubble";
import RAGChatProgress from "./RAGChatProgress";
import {
  cancelProcessById,
  deleteProcessById,
  getProcessById,
  getProcessesBySessionId,
  retryProcessById,
} from "../../api/process";
import { useState, useEffect, useRef, useMemo } from "react";
import { postProcess } from "../../api/process";
import { enqueueGenerativeProcessJob } from "../../api/job";
import { startJobQueue } from "../../api/job";
import { getHistoryBySessionId, getSessionById } from "../../api/session";
import {
  getComponentById,
  getComponentDownloadStatus,
} from "../../api/component";
import { getRelatedComponents } from "../../api/generativeTask";
import InfoSessionModal from "./InfoSessionModal";
import ModelSwitcher from "./ModelSwitcher";
import ComponentDownloadControl, {
  useComponentDownloadState,
} from "../models/model/ComponentDownloadControl";
import CredentialsDialog from "../credentials/CredentialsDialog";
import {
  useCredentialStatuses,
  getComponentCredentialState,
} from "../credentials/credentialStatus";
import VpnKeyOutlinedIcon from "@mui/icons-material/VpnKeyOutlined";
import { useSnackbar } from "notistack";
import { getApiErrorMessage } from "../../utils/apiError";
import { MediaInput } from "./MediaInput";
import SourcesDisplay from "./SourcesDisplay";
import { Trans, useTranslation } from "react-i18next";
import { useGenerative } from "./GenerativeContext";
import {
  parseRAGTraceRow,
  resolveRAGProgressText,
  splitRAGOutputRows,
} from "./utils";
import { RAG_WORKFLOW_NAME } from "../../constants/generativeWorkflows";

const POLL_INTERVAL_MS = 1500;
const STOP_POLL_INTERVAL_MS = 300;
const STOP_POLL_CAP_MS = 35000;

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
  const [sessionInfoVisible, setSessionInfoVisible] = useState(false);
  const [modelComponent, setModelComponent] = useState(null);
  const [modelsByName, setModelsByName] = useState({});
  const [credentialsDialogOpen, setCredentialsDialogOpen] = useState(false);
  const { enqueueSnackbar } = useSnackbar();
  const { t } = useTranslation(["generative", "credentials"]);
  const pollingProcessIdsRef = useRef(new Set());

  const scrollToBottom = (force = false) => {
    const el = chatContainerRef.current;
    if (!el) return;

    // Force on new message; otherwise only follow if user is already near
    // the bottom, so polling updates don't yank the view down mid read.
    const distanceFromBottom = el.scrollHeight - el.scrollTop - el.clientHeight;
    if (force || distanceFromBottom <= 100) {
      el.scrollTop = el.scrollHeight;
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
        (components || []).forEach((c) => {
          map[c.name] = c.display_name || c.name;
        });
        setModelsByName(map);
      })
      .catch(() => setModelsByName({}));
  }, [sessionInfo?.task_name]);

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

  const setStopping = (processId, stopping) =>
    setStoppingSince((prev) => {
      const next = new Map(prev);
      if (stopping) next.set(processId, Date.now());
      else next.delete(processId);
      return next;
    });

  const handleStopReply = (processId) => {
    setStopping(processId, true);
    cancelProcessById(processId)
      .then((process) =>
        setMessages((prev) =>
          prev.map((m) => (m.id === processId ? process : m)),
        ),
      )
      .catch((error) => {
        setStopping(processId, false);
        if (error?.response?.status === 409) return;
        enqueueSnackbar(
          getApiErrorMessage(error, t("generative:error.stopFailed")),
          { variant: "error" },
        );
      });
  };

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
    if (messages.length === 0) return;

    // Finished (3), failed (4) and cancelled (5) turns are done: a failed
    // or cancelled turn stays in the conversation and is not polled again.
    const isDone = (m) => m.status === 3 || m.status === 4 || m.status === 5;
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
            if (
              process.status === 3 ||
              process.status === 4 ||
              process.status === 5
            ) {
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
        changedMessage: entry.changes.map((change) => {
          const isModel = change.parameter === "model";
          const label = isModel
            ? t("generative:label.sessionModel")
            : change.parameter;
          const oldValue = isModel
            ? modelsByName[change.oldValue] || change.oldValue
            : formatHistoryValue(change.oldValue);
          const newValue = isModel
            ? modelsByName[change.newValue] || change.newValue
            : formatHistoryValue(change.newValue);
          return (
            <span
              key={change.parameter}
              style={{
                display: "inline-flex",
                alignItems: "center",
                whiteSpace: "pre-wrap",
              }}
            >
              {label}: {oldValue} <ArrowRightAltIcon fontSize="small" />{" "}
              {newValue}{" "}
            </span>
          );
        }),
      };
    });

    let combinedMessages = [...messagesObject, ...historyObject];
    combinedMessages.sort(
      (a, b) => new Date(a.timestamp) - new Date(b.timestamp),
    );
    setMessagesWithHistory(combinedMessages);
  }, [messages, history, isRAGSession]);

  const formatHistoryValue = (value) => {
    if (value === null || value === undefined) {
      return "";
    }

    if (typeof value === "string") {
      return value;
    }

    if (typeof value === "number" || typeof value === "boolean") {
      return String(value);
    }

    if (typeof value === "object") {
      if (value.component) {
        return value.component;
      }

      try {
        return JSON.stringify(value);
      } catch (error) {
        return String(value);
      }
    }

    return String(value);
  };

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
      {/* Model display */}
      <Box
        sx={{
          width: "100%",
          display: "flex",
          flexDirection: "row",
          justifyContent: "space-between",
          alignItems: "center",
          borderRadius: 1,
          minHeight: 40,
          my: 2,
          px: 1,
        }}
      >
        <Typography>
          {sessionInfo?.name || t("generative:label.untitledSession")}{" "}
          {sessionInfo?.description ? ":" : null} {sessionInfo?.description}
        </Typography>

        {!isRAGSession && (
          <Box sx={{ display: "flex", alignItems: "center", gap: 1 }}>
            <ModelSwitcher
              sessionId={sessionId}
              taskName={sessionInfo?.task_name}
              currentModelName={sessionInfo?.model_name}
              onChanged={() => {
                getSessionInfo();
                fetchSessions();
                setParamsVersion((v) => v + 1);
              }}
            />
          </Box>
        )}
      </Box>

      <Divider sx={{ width: "100%", bgcolor: "divider" }} />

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
          ref={chatContainerRef}
          onScroll={handleScroll}
        >
          {messagesWithHistory?.map((message) => {
            return (
              <Box
                key={`${message.type}_${message.id}`}
                display="flex"
                flexDirection="column"
                justifyContent="flex-start"
                flexGrow={0}
                gap={1}
                width={"100%"}
                //height={"100%"}
                mt={1}
              >
                {message.type === "history" ? (
                  <Typography variant="body1" sx={{ opacity: 0.8 }}>
                    <Trans
                      i18nKey={
                        message.isModelChange
                          ? "generative:label.modelChangeEvent"
                          : "generative:label.parameterChangeEvent"
                      }
                    >
                      {message.isModelChange
                        ? "Model changed: "
                        : "Hyperparameters updated: "}
                      <span>{message.changedMessage}</span>
                    </Trans>
                  </Typography>
                ) : (
                  <>
                    <ChatBubble
                      messages={message.input}
                      sender={"User"}
                      timestamp={new Date(
                        message.timestamp,
                      ).toLocaleTimeString()}
                      isUser={true}
                    />
                    {message.status === 3 ? (
                      <>
                        {isRAGSession &&
                        (message.referenceOutput || message.traceOutput) ? (
                          // For RAG messages, we need custom layout to insert sources before timestamp
                          <>
                            <ChatBubble
                              messages={message.output}
                              sender={"Model"}
                              timestamp={null} // We'll handle timestamp separately
                              references={message.referenceOutput}
                            />
                            <SourcesDisplay
                              references={message.referenceOutput}
                              trace={message.traceOutput}
                              userMessage={message.userMessage}
                              sessionId={sessionId}
                            />
                            {/* Add timestamp after sources with proper alignment */}
                            <Box
                              sx={{
                                ml: "40px", // Same alignment as sources and message content
                                mt: 1,
                                display: "flex",
                                justifyContent: "flex-start",
                              }}
                            >
                              <Box
                                sx={{
                                  fontSize: "0.75rem",
                                  color: "text.secondary",
                                  opacity: 0.7,
                                }}
                              >
                                {new Date(
                                  message.end_time,
                                ).toLocaleTimeString()}
                              </Box>
                            </Box>
                          </>
                        ) : (
                          // For non-RAG messages, use normal ChatBubble with timestamp
                          <ChatBubble
                            messages={message.output}
                            sender={"Model"}
                            timestamp={new Date(
                              message.end_time,
                            ).toLocaleTimeString()}
                          />
                        )}
                      </>
                    ) : message.status === 4 || message.status === 5 ? (
                      <ChatBubble
                        messages={message.status === 4 ? message.output : null}
                        sender={"Model"}
                        isError={message.status === 4}
                        isCancelled={message.status === 5}
                        actions={
                          <Box sx={{ display: "flex", gap: 1, mt: 1, ml: 2 }}>
                            <Button
                              size="small"
                              variant="outlined"
                              onClick={() => handleRetryFailed(message.id)}
                            >
                              {t("generative:button.retryReply")}
                            </Button>
                            <Button
                              size="small"
                              onClick={() => handleDismissFailed(message.id)}
                            >
                              {t("generative:button.dismissReply")}
                            </Button>
                          </Box>
                        }
                        timestamp={
                          message.end_time
                            ? new Date(message.end_time).toLocaleTimeString()
                            : null
                        }
                      />
                    ) : (
                      <>
                        {/* Resolve here too: a truthy payload the helper
                            cannot render (unknown stage, missing queries)
                            must still fall back to the waiting bubble instead
                            of leaving the in-flight row blank. */}
                        {resolveRAGProgressText(message.progress) ? (
                          <RAGChatProgress progress={message.progress} />
                        ) : (
                          <ChatBubble
                            isWaiting={true}
                            sender="Model"
                            actions={
                              canStopReplies && (
                                <Box sx={{ mt: 1, ml: 2 }}>
                                  <Button
                                    size="small"
                                    variant="outlined"
                                    startIcon={<StopIcon />}
                                    disabled={stoppingSince.has(message.id)}
                                    onClick={() => handleStopReply(message.id)}
                                  >
                                    {t("generative:button.stopReply")}
                                  </Button>
                                </Box>
                              )
                            }
                          />
                        )}
                        {/* Only where the chat job still has to index: with
                            eager indexing this is the fallback path, and
                            "no_documents" never indexes at all. */}
                        {(indexStatus?.status === "not_indexed" ||
                          indexStatus?.status === "stale") && (
                          <Typography
                            variant="caption"
                            color="text.secondary"
                            sx={{ ml: "40px" }}
                          >
                            {t("generative:rag.index.indexingInProgress")}
                          </Typography>
                        )}
                      </>
                    )}
                  </>
                )}
              </Box>
            );
          })}
        </Box>

        {showScrollButton && (
          <IconButton
            onClick={() => scrollToBottom(true)}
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
        )}
      </Box>

      {/* Chat input, or a download prompt when the model is not available */}
      {modelBlocked ? (
        <Box
          sx={{
            width: "100%",
            display: "flex",
            flexDirection: "column",
            alignItems: "center",
            gap: 1,
            p: 3,
            borderRadius: 1,
            border: 1,
            borderColor: "divider",
            bgcolor: "action.hover",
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
            <Button
              size="small"
              variant="outlined"
              startIcon={<VpnKeyOutlinedIcon />}
              onClick={() => setCredentialsDialogOpen(true)}
            >
              {t("credentials:manage")}
            </Button>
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
          />
          {/* Says why the composer is disabled, rather than leaving it looking
              broken. The message is localized by the backend. */}
          {isIndexing && (
            <Typography
              variant="caption"
              color="text.secondary"
              sx={{ display: "block", mt: 0.5, textAlign: "center" }}
            >
              {indexStatus.message}
            </Typography>
          )}
        </>
      )}

      {/* Session Info Modal */}
      {sessionInfo && (
        <InfoSessionModal
          sessionData={sessionInfo}
          open={sessionInfoVisible}
          onClose={() => setSessionInfoVisible(false)}
        />
      )}

      <CredentialsDialog
        open={credentialsDialogOpen}
        onClose={() => setCredentialsDialogOpen(false)}
      />
    </Box>
  );
}
