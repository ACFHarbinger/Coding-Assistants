import { useCallback, useEffect, useRef, useState } from "react";
import { getJson, TASKS_CHANGED } from "./api";
import type { Task, TaskList } from "./taskTypes";

export function useOpenTasks(pollMs = 15000) {
  const [list, setList] = useState<TaskList | null>(null);
  const [arrivals, setArrivals] = useState<Task[]>([]);
  const knownRef = useRef<Set<string> | null>(null);

  const load = useCallback(() => {
    getJson<TaskList>("/tasks?open=1")
      .then((body) => {
        if (!body || !Array.isArray(body.tasks)) return;
        setList(body);
        const ids = new Set(body.tasks.map((task) => task.id));
        if (knownRef.current) {
          const fresh = body.tasks.filter((task) => !knownRef.current!.has(task.id));
          if (fresh.length) {
            setArrivals((current) => [...fresh, ...current].slice(0, 4));
          }
        }
        knownRef.current = ids;
      })
      .catch(() => undefined);
  }, []);

  useEffect(() => {
    load();
    const timer = window.setInterval(load, pollMs);
    window.addEventListener(TASKS_CHANGED, load);
    return () => {
      window.clearInterval(timer);
      window.removeEventListener(TASKS_CHANGED, load);
    };
  }, [load, pollMs]);

  const dismissArrival = useCallback((id: string) => {
    setArrivals((current) => current.filter((task) => task.id !== id));
  }, []);

  return { list, arrivals, dismissArrival, load };
}
