import { useCallback, useEffect, useReducer, useRef } from "react";
import type { Schemas } from "@/api/client";
import { startRun, useRefreshProgress } from "@/api/hooks";
import { idleRun, runReducer } from "./runState";

/** Starts a run and follows its Server-Sent Events until `done`. */
export function useRun(exerciseId: string, beforeStart: () => Promise<void>) {
  const [state, dispatch] = useReducer(runReducer, idleRun);
  const source = useRef<EventSource | null>(null);
  const refresh = useRefreshProgress();

  const close = useCallback(() => {
    source.current?.close();
    source.current = null;
  }, []);
  useEffect(() => close, [close]);

  const start = useCallback(
    async (mode: Schemas["RunMode"]) => {
      close();
      dispatch({ type: "start", mode });
      try {
        await beforeStart(); // save files first: the run uses what's on the server
        const { runId } = await startRun(exerciseId, mode);
        const events = new EventSource(`/api/runs/${runId}/events`);
        source.current = events;
        events.onopen = () => dispatch({ type: "replay" });
        events.onmessage = (message) => {
          const event = JSON.parse(message.data) as Schemas["RunEvent"];
          dispatch({ type: "event", event });
          if (event.type === "done") {
            close(); // otherwise EventSource reconnects and replays the run
            refresh();
          }
        };
      } catch (e) {
        dispatch({ type: "error", message: e instanceof Error ? e.message : "Could not start the run." });
      }
    },
    [exerciseId, beforeStart, close, refresh],
  );

  return { state, start };
}
