import { useEffect, useState } from "react";
import { api } from "../api";
import type { PatchRow } from "../types";
import { Chip, Empty, ErrorView } from "../components/ui";
import { useUI } from "../ui-context";

const STATUS_TONE: Record<string, "ok" | "blue" | "warn" | "muted" | undefined> = {
  pending_review: "warn",
  approved: "blue",
  applied: "ok",
  rejected: "muted",
};

function valText(v: unknown): string {
  if (v == null) return "—";
  const s = typeof v === "string" ? v : JSON.stringify(v);
  return s.length > 80 ? s.slice(0, 77) + "…" : s;
}

export function PatchesPage() {
  const { refreshKey } = useUI();
  const [data, setData] = useState<PatchRow[] | null>(null);
  const [error, setError] = useState<unknown>(null);

  useEffect(() => {
    let live = true;
    setError(null);
    api
      .patches()
      .then((d) => live && setData(d.patches || []))
      .catch((e) => live && setError(e.payload || String(e)));
    return () => {
      live = false;
    };
  }, [refreshKey]);

  return (
    <div className="panel">
      <div className="toolbar">
        <span style={{ fontWeight: 600, fontSize: 13 }}>知识补丁提案</span>
        <span className="count">{data ? `共 ${data.length} 条 · 批准/合并走 kb approve-patches / apply-patches` : ""}</span>
      </div>
      {error != null && (
        <div style={{ padding: 12 }}>
          <ErrorView error={error} />
        </div>
      )}
      {!data ? (
        <div className="spin">加载中…</div>
      ) : data.length === 0 ? (
        <Empty>
          <b>还没有知识补丁提案</b>
          taxonomy-curator 复盘后通过 kb propose-patches 写入，批准后才会改动 knowledge/。
        </Empty>
      ) : (
        <table className="tbl">
          <thead>
            <tr>
              <th>patch_id</th>
              <th>状态</th>
              <th>change_type</th>
              <th>code</th>
              <th>字段</th>
              <th>新值</th>
              <th>提出时间</th>
              <th>证据</th>
            </tr>
          </thead>
          <tbody>
            {data.map((p) => (
              <tr key={p.patch_id} style={{ cursor: "default" }}>
                <td className="lead-first-cell">
                  <span className="mono" style={{ color: "var(--text-2)" }}>
                    {p.patch_id}
                  </span>
                </td>
                <td>
                  <Chip tone={STATUS_TONE[p.status || ""]}>{p.status || "—"}</Chip>
                </td>
                <td>{p.change_type || "—"}</td>
                <td>{p.code || "—"}</td>
                <td>{p.field || <span className="cell-mut">—</span>}</td>
                <td className="cell-mut">{valText(p.new_value)}</td>
                <td>{p.proposed_at || "—"}</td>
                <td className="cell-mut">{(p.evidence || "").slice(0, 90)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </div>
  );
}
