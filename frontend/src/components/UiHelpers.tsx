import React from "react";
import { AlertTriangle, CheckCircle2, ChevronLeft, ChevronRight, Inbox, X } from "lucide-react";

export function ToastBanner({
  toast,
  onClose,
}: {
  toast: { type: "success" | "error"; text: string } | null;
  onClose: () => void;
}) {
  if (!toast) return null;
  const isOk = toast.type === "success";
  return (
    <div
      className={`p-3.5 rounded-xl border text-sm font-medium flex items-center justify-between gap-3 shadow-sm ${
        isOk
          ? "bg-emerald-50 border-emerald-200 text-emerald-900"
          : "bg-red-50 border-red-200 text-red-900"
      }`}
    >
      <div className="flex items-center gap-2">
        {isOk ? (
          <CheckCircle2 className="w-4 h-4 text-emerald-700 shrink-0" />
        ) : (
          <AlertTriangle className="w-4 h-4 text-red-700 shrink-0" />
        )}
        <span>{toast.text}</span>
      </div>
      <button onClick={onClose} className="p-0.5 hover:bg-black/5 rounded">
        <X className="w-4 h-4" />
      </button>
    </div>
  );
}

export function ConfirmModal({
  open,
  title,
  message,
  confirmLabel = "Confirm Delete",
  secondaryLabel,
  onConfirm,
  onSecondary,
  onCancel,
}: {
  open: boolean;
  title: string;
  message: string;
  confirmLabel?: string;
  secondaryLabel?: string;
  onConfirm: () => void;
  onSecondary?: () => void;
  onCancel: () => void;
}) {
  if (!open) return null;
  return (
    <div className="fixed inset-0 bg-slate-900/50 flex items-center justify-center p-4 z-50">
      <div className="bg-white rounded-2xl max-w-md w-full p-6 space-y-4 shadow-xl">
        <div className="flex items-center justify-between">
          <h3 className="font-bold text-lg text-slate-900">{title}</h3>
          <button onClick={onCancel}><X className="w-5 h-5 text-slate-400" /></button>
        </div>
        <p className="text-sm text-slate-600">{message}</p>
        <div className="flex flex-wrap justify-end gap-2 pt-2">
          <button onClick={onCancel} className="px-4 py-2 border border-slate-300 rounded-lg text-sm font-medium text-slate-700 hover:bg-slate-50">
            Cancel
          </button>
          {secondaryLabel && onSecondary && (
            <button onClick={onSecondary} className="px-4 py-2 bg-amber-600 hover:bg-amber-700 text-white rounded-lg text-sm font-semibold">
              {secondaryLabel}
            </button>
          )}
          <button onClick={onConfirm} className="px-4 py-2 bg-red-600 hover:bg-red-700 text-white rounded-lg text-sm font-semibold">
            {confirmLabel}
          </button>
        </div>
      </div>
    </div>
  );
}

export function PaginationBar({
  total,
  page,
  pageSize,
  onPageChange,
  onPageSizeChange,
}: {
  total: number;
  page: number;
  pageSize: number;
  onPageChange: (p: number) => void;
  onPageSizeChange: (s: number) => void;
}) {
  const totalPages = Math.max(1, Math.ceil(total / pageSize));
  const start = total === 0 ? 0 : (page - 1) * pageSize + 1;
  const end = Math.min(total, page * pageSize);

  return (
    <div className="flex flex-wrap items-center justify-between gap-3 px-4 py-3 bg-slate-50 border-t border-slate-200 text-xs text-slate-600">
      <div>
        Showing <strong>{start}</strong>–<strong>{end}</strong> of <strong>{total}</strong> records
      </div>
      <div className="flex items-center gap-3">
        <select
          value={pageSize}
          onChange={(e) => {
            onPageSizeChange(Number(e.target.value));
            onPageChange(1);
          }}
          className="border border-slate-300 rounded px-2 py-1 bg-white"
        >
          {[10, 25, 50, 100].map((sz) => (
            <option key={sz} value={sz}>{sz} / page</option>
          ))}
        </select>
        <div className="flex items-center gap-1">
          <button
            disabled={page <= 1}
            onClick={() => onPageChange(page - 1)}
            className="p-1.5 border rounded bg-white disabled:opacity-40 hover:bg-slate-100"
          >
            <ChevronLeft className="w-3.5 h-3.5" />
          </button>
          <span className="px-2 font-semibold">
            Page {page} / {totalPages}
          </span>
          <button
            disabled={page >= totalPages}
            onClick={() => onPageChange(page + 1)}
            className="p-1.5 border rounded bg-white disabled:opacity-40 hover:bg-slate-100"
          >
            <ChevronRight className="w-3.5 h-3.5" />
          </button>
        </div>
      </div>
    </div>
  );
}

export function EmptyState({ title, subtitle }: { title: string; subtitle: string }) {
  return (
    <div className="p-10 text-center text-slate-500 space-y-2">
      <Inbox className="w-8 h-8 mx-auto text-slate-300" />
      <div className="font-semibold text-slate-700">{title}</div>
      <div className="text-xs">{subtitle}</div>
    </div>
  );
}
