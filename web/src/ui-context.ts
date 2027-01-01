import { createContext, useContext } from "react";

export type UICtx = {
  date: string;
  setDate: (d: string) => void;
  refreshKey: number;
  bump: () => void;
};

export const UIContext = createContext<UICtx>({
  date: "",
  setDate: () => {},
  refreshKey: 0,
  bump: () => {},
});

export const useUI = () => useContext(UIContext);

export function localToday(): string {
  const d = new Date();
  return new Date(d.getTime() - d.getTimezoneOffset() * 60000).toISOString().slice(0, 10);
}
