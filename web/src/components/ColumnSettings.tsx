import { useEffect, useRef, useState } from "react";
import { Columns3 } from "lucide-react";

export type ColumnMeta = { key: string; label: string; width: number };

export function ColumnSettings({
  cols,
  isVisible,
  toggle,
  onResetWidths,
}: {
  cols: ColumnMeta[];
  isVisible: (key: string) => boolean;
  toggle: (key: string) => void;
  onResetWidths: () => void;
}) {
  const [open, setOpen] = useState(false);
  const ref = useRef<HTMLSpanElement>(null);

  useEffect(() => {
    if (!open) return;
    function onDown(e: MouseEvent) {
      if (ref.current && !ref.current.contains(e.target as Node)) setOpen(false);
    }
    window.addEventListener("mousedown", onDown);
    return () => window.removeEventListener("mousedown", onDown);
  }, [open]);

  return (
    <span className="hfilter" ref={ref}>
      <button className="btn" onClick={() => setOpen((o) => !o)}>
        <Columns3 size={13} /> 列
      </button>
      {open && (
        <div className="colmenu" onClick={(e) => e.stopPropagation()}>
          <div className="status-menu-head">显示列</div>
          {cols.map((c) => (
            <label key={c.key} className="colopt">
              <input type="checkbox" checked={isVisible(c.key)} onChange={() => toggle(c.key)} />
              {c.label}
            </label>
          ))}
          <div className="popmenu-sep" />
          <button className="btn ghost" style={{ width: "100%", justifyContent: "center" }} onClick={onResetWidths}>
            重置列宽
          </button>
        </div>
      )}
    </span>
  );
}
