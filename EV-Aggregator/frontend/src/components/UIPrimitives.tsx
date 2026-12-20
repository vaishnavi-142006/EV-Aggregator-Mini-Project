import React from 'react';
import { Star, Inbox, AlertTriangle } from 'lucide-react';

export const LoadingSkeleton: React.FC<{ count?: number; height?: string }> = ({
  count = 3,
  height = 'h-28',
}) => (
  <div className="space-y-3 animate-pulse">
    {Array.from({ length: count }).map((_, i) => (
      <div key={i} className={`${height} w-full rounded-2xl bg-slate-200/70 dark:bg-emerald-950/50 border border-slate-200 dark:border-emerald-900/50`} />
    ))}
  </div>
);

export const EmptyState: React.FC<{
  title: string;
  description: string;
  action?: React.ReactNode;
}> = ({ title, description, action }) => (
  <div className="rounded-2xl border border-dashed border-slate-300 dark:border-emerald-800/70 bg-white/60 dark:bg-emerald-950/20 p-10 text-center flex flex-col items-center">
    <div className="w-12 h-12 rounded-2xl bg-emerald-500/10 text-emerald-600 dark:text-emerald-400 flex items-center justify-center mb-3">
      <Inbox className="w-6 h-6" />
    </div>
    <h3 className="text-base font-semibold text-slate-900 dark:text-white">{title}</h3>
    <p className="text-sm text-slate-600 dark:text-slate-400 max-w-md mt-1">{description}</p>
    {action && <div className="mt-4">{action}</div>}
  </div>
);

export const StatusBadge: React.FC<{ status: string }> = ({ status }) => {
  const s = (status || '').toLowerCase();
  let cls = 'bg-slate-100 text-slate-700 dark:bg-slate-800 dark:text-slate-300';
  if (['approved', 'available', 'accepted', 'completed', 'paid', 'resolved'].includes(s)) {
    cls = 'bg-emerald-100 text-emerald-800 dark:bg-emerald-500/20 dark:text-emerald-300 border border-emerald-500/30';
  } else if (['pending', 'busy', 'charging', 'in_review', 'open'].includes(s)) {
    cls = 'bg-amber-100 text-amber-800 dark:bg-amber-500/20 dark:text-amber-300 border border-amber-500/30';
  } else if (['rejected', 'cancelled', 'failed', 'suspended', 'offline', 'refunded'].includes(s)) {
    cls = 'bg-rose-100 text-rose-800 dark:bg-rose-500/20 dark:text-rose-300 border border-rose-500/30';
  }
  return (
    <span className={`inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-medium capitalize ${cls}`}>
      {s.replace(/_/g, ' ')}
    </span>
  );
};

export const RatingStars: React.FC<{
  rating: number;
  interactive?: boolean;
  onChange?: (val: number) => void;
}> = ({ rating, interactive = false, onChange }) => (
  <div className="inline-flex items-center gap-0.5">
    {[1, 2, 3, 4, 5].map((star) => {
      const filled = star <= Math.round(rating);
      return (
        <button
          key={star}
          type="button"
          disabled={!interactive}
          onClick={() => interactive && onChange?.(star)}
          className={interactive ? 'cursor-pointer hover:scale-110 transition-transform' : 'cursor-default'}
          aria-label={`${star} stars`}
        >
          <Star
            className={`w-4 h-4 ${
              filled ? 'fill-amber-400 text-amber-400' : 'text-slate-300 dark:text-slate-600'
            }`}
          />
        </button>
      );
    })}
  </div>
);

export const BatteryGauge: React.FC<{ pct: number; charging?: boolean }> = ({ pct, charging = false }) => {
  const clamped = Math.max(0, Math.min(100, pct));
  return (
    <div className="flex items-center gap-3">
      <div className="relative w-28 h-10 rounded-xl border-2 border-emerald-500/60 p-1 bg-slate-900/40 flex items-center">
        <div
          className={`h-full rounded-lg transition-all duration-500 ${
            clamped < 20
              ? 'bg-rose-500'
              : clamped < 50
              ? 'bg-amber-500'
              : 'bg-gradient-to-r from-emerald-500 to-emerald-400'
          } ${charging ? 'animate-pulse' : ''}`}
          style={{ width: `${clamped}%` }}
        />
        <span className="absolute inset-0 flex items-center justify-center text-xs font-bold text-white drop-shadow">
          {clamped.toFixed(0)}%
        </span>
      </div>
      <div className="w-1.5 h-5 rounded-r bg-emerald-500/60 -ml-2.5" />
    </div>
  );
};

export const ConfirmDialog: React.FC<{
  open: boolean;
  title: string;
  message: string;
  confirmLabel?: string;
  danger?: boolean;
  onConfirm: () => void;
  onCancel: () => void;
}> = ({ open, title, message, confirmLabel = 'Confirm', danger = false, onConfirm, onCancel }) => {
  if (!open) return null;
  return (
    <div className="fixed inset-0 z-[9998] flex items-center justify-center bg-black/60 backdrop-blur-sm p-4">
      <div className="w-full max-w-md rounded-2xl bg-white dark:bg-[#082419] border border-slate-200 dark:border-emerald-800/70 p-6 shadow-2xl">
        <div className="flex items-start gap-3">
          <div className={`p-2 rounded-xl ${danger ? 'bg-rose-500/15 text-rose-400' : 'bg-emerald-500/15 text-emerald-400'}`}>
            <AlertTriangle className="w-5 h-5" />
          </div>
          <div>
            <h3 className="text-lg font-semibold text-slate-900 dark:text-white">{title}</h3>
            <p className="text-sm text-slate-600 dark:text-slate-300 mt-1">{message}</p>
          </div>
        </div>
        <div className="flex justify-end gap-2 mt-6">
          <button
            type="button"
            onClick={onCancel}
            className="px-4 py-2 rounded-xl text-sm font-medium border border-slate-300 dark:border-emerald-800 text-slate-700 dark:text-slate-200 hover:bg-slate-100 dark:hover:bg-emerald-900/40"
          >
            Cancel
          </button>
          <button
            type="button"
            onClick={onConfirm}
            className={`px-4 py-2 rounded-xl text-sm font-medium text-white ${
              danger ? 'bg-rose-600 hover:bg-rose-500' : 'bg-emerald-600 hover:bg-emerald-500'
            }`}
          >
            {confirmLabel}
          </button>
        </div>
      </div>
    </div>
  );
};
