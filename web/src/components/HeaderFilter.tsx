import { useEffect, useRef, useState } from "react";
import { Check, ListFilter } from "lucide-react";

export type FilterOption = { value: string; label: string };

export function HeaderFilter({
  options,
  value,
  onSelect,
}: {
  options: FilterOption[];
  value: string;
  onSelect: (v: string) => void;
}) {
  const [open, setOpen] = useState(false);
  const ref = useRef<HTMLDivElement>(null);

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
      <button
        className={"hfilter-btn" + (value ? " on" : "")}
        onClick={(e) => {
          e.stopPropagation();
          setOpen((o) => !o);
        }}
        aria-label="筛选"
      >
        <ListFilter size={12} />
      </button>
      {open && (
        <div className="hfilter-menu" onClick={(e) => e.stopPropagation()}>
          {options.map((o) => (
            <div
              key={o.value}
              className={"hfilter-opt" + (o.value === value ? " sel" : "")}
              onClick={() => {
                onSelect(o.value);
                setOpen(false);
              }}
            >
              <span>{o.label}</span>
              {o.value === value ? <Check size={13} /> : null}
            </div>
          ))}
        </div>
      )}
    </span>
  );
}
