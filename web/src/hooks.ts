import { useState } from "react";

export function useColumnPrefs(storageKey = "yslg.table.v1") {
  const [visible, setVisible] = useState<Record<string, boolean>>(() => {
    try {
      return JSON.parse(localStorage.getItem(storageKey + ".cols") || "{}");
    } catch {
      return {};
    }
  });
  const [widths, setWidthsState] = useState<Record<string, number>>(() => {
    try {
      return JSON.parse(localStorage.getItem(storageKey + ".widths") || "{}");
    } catch {
      return {};
    }
  });

  const toggle = (key: string) =>
    setVisible((prev) => {
      const next = { ...prev, [key]: prev[key] === false ? true : false };
      localStorage.setItem(storageKey + ".cols", JSON.stringify(next));
      return next;
    });

  const setWidth = (key: string, w: number) =>
    setWidthsState((prev) => {
      const next = { ...prev, [key]: Math.max(60, Math.min(700, Math.round(w))) };
      localStorage.setItem(storageKey + ".widths", JSON.stringify(next));
      return next;
    });

  const resetWidths = () => {
    setWidthsState({});
    localStorage.removeItem(storageKey + ".widths");
  };

  const isVisible = (key: string) => visible[key] !== false;

  return { visible, widths, toggle, isVisible, setWidth, resetWidths };
}
