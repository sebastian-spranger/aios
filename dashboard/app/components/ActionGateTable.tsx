"use client";

import { useState } from "react";
import { CheckCircle, XCircle } from "lucide-react";

const API = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";

interface Gate {
  id: string;
  action_type: string;
  title: string;
  description: string;
  status: string;
  requested_by: string;
  created_at: string;
}

export default function ActionGateTable({
  gates,
  onResolved,
}: {
  gates: Gate[];
  onResolved: () => void;
}) {
  const [loading, setLoading] = useState<string | null>(null);

  const resolve = async (id: string, approved: boolean) => {
    setLoading(id);
    try {
      await fetch(
        `${API}/api/v1/dashboard/action-gates/${id}/resolve?approved=${approved}`,
        { method: "POST" }
      );
      onResolved();
    } finally {
      setLoading(null);
    }
  };

  if (!gates || gates.length === 0)
    return <div className="empty">✅ No pending approvals.</div>;

  return (
    <div style={{ overflowX: "auto" }}>
      <table className="tbl">
        <thead>
          <tr>
            <th>ID</th>
            <th>Type</th>
            <th>Title</th>
            <th>Status</th>
            <th>Requested By</th>
            <th>Time</th>
            <th>Actions</th>
          </tr>
        </thead>
        <tbody>
          {gates.map((g) => (
            <tr key={g.id}>
              <td><span className="mono">{g.id}</span></td>
              <td><span className="mono" style={{ color: "#a855f7" }}>{g.action_type}</span></td>
              <td style={{ maxWidth: 200 }}>{g.title}</td>
              <td>
                <span className={`badge badge-${g.status.toLowerCase()}`}>{g.status}</span>
              </td>
              <td className="mono">{g.requested_by}</td>
              <td className="mono">{g.created_at?.slice(0, 16)?.replace("T", " ")}</td>
              <td>
                {g.status === "PENDING" && (
                  <div className="gate-actions">
                    <button
                      className="btn-approve"
                      disabled={loading === g.id}
                      onClick={() => resolve(g.id, true)}
                    >
                      <CheckCircle size={12} /> Approve
                    </button>
                    <button
                      className="btn-reject"
                      disabled={loading === g.id}
                      onClick={() => resolve(g.id, false)}
                    >
                      <XCircle size={12} /> Reject
                    </button>
                  </div>
                )}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
