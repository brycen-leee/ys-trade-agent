import { useEffect, useState } from "react";
import { api } from "../api";
import type { SettingsData } from "../types";
import { ErrorView } from "../components/ui";

export function SettingsPage() {
  const [data, setData] = useState<SettingsData | null>(null);
  const [error, setError] = useState<unknown>(null);

  useEffect(() => {
    let live = true;
    api
      .settings()
      .then((d) => live && setData(d))
      .catch((e) => live && setError(e.payload || String(e)));
    return () => {
      live = false;
    };
  }, []);

  if (error != null) return <ErrorView error={error} />;
  if (!data) return <div className="spin">加载中…</div>;
  const seq = data.sequences as { followups?: { step: string; day: number }[]; grace_days?: number; reply_next_days?: number; quote_next_days?: number };
  return (
    <div style={{ display: "grid", gap: 14, gridTemplateColumns: "repeat(auto-fit, minmax(360px, 1fr))" }}>
      <div className="panel" style={{ padding: 16 }}>
        <div className="section">
          <h3>跟进序列（knowledge/sequences.json）</h3>
          {(seq.followups || []).length > 0 ? (
            <table className="tbl">
              <thead>
                <tr>
                  <th>步序</th>
                  <th className="num">距首封天数</th>
                </tr>
              </thead>
              <tbody>
                {(seq.followups || []).map((f) => (
                  <tr key={f.step} style={{ cursor: "default" }}>
                    <td>{f.step}</td>
                    <td className="num">D+{f.day}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          ) : null}
          <div className="kv" style={{ marginTop: 10 }}>
            <div className="k">宽限期</div>
            <div>{seq.grace_days ?? "—"} 天（到期后转放弃建议）</div>
            <div className="k">已回复下一步</div>
            <div>+{seq.reply_next_days ?? "—"} 天</div>
            <div className="k">报价后跟进</div>
            <div>+{seq.quote_next_days ?? "—"} 天</div>
          </div>
          <div className="cell-mut" style={{ marginTop: 8 }}>
            修改 `knowledge/sequences.json` 后重启服务生效；卡片上的「第N天 / 下次跟进 / 逾期」由该配置计算。
          </div>
        </div>
      </div>

      <div className="panel" style={{ padding: 16 }}>
        <div className="section">
          <h3>数据与路径</h3>
          <div className="kv">
            <div className="k">版本</div>
            <div>{data.version}</div>
            <div className="k">pack</div>
            <div className="mono" style={{ color: "var(--text-2)" }}>
              {data.pack}
            </div>
            <div className="k">数据目录</div>
            <div className="mono" style={{ color: "var(--text-2)" }}>
              {data.data}
            </div>
            <div className="k">知识库</div>
            <div className="mono" style={{ color: "var(--text-2)" }}>
              {data.kb}
            </div>
          </div>
          <div style={{ marginTop: 10 }}>
            <a className="btn" href="/settings" style={{ marginRight: 8 }}>
              经典版设置页
            </a>
            <a className="btn" href="/docs" target="_blank" rel="noopener">
              API 文档
            </a>
          </div>
        </div>
      </div>
    </div>
  );
}
