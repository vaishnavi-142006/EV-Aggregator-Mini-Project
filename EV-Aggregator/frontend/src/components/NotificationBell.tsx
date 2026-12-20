import React, { useState } from 'react';
import { Bell, CheckCheck, Volume2, VolumeX, Trash2 } from 'lucide-react';
import { useNotifications } from '../context/NotificationContext';

export const NotificationBell: React.FC = () => {
  const { items, unreadCount, soundEnabled, markRead, markAllRead, clearAll, toggleSound } = useNotifications();
  const [open, setOpen] = useState(false);

  return (
    <div className="relative">
      <button
        type="button"
        onClick={() => setOpen((o) => !o)}
        aria-label="Open notifications"
        className="relative p-2 rounded-xl border border-slate-200 dark:border-emerald-800/70 bg-white dark:bg-emerald-950/60 text-slate-700 dark:text-emerald-200 hover:bg-emerald-50 dark:hover:bg-emerald-900/50 transition"
      >
        <Bell className="w-5 h-5" />
        {unreadCount > 0 && (
          <span className="absolute -top-1 -right-1 min-w-[18px] h-[18px] px-1 rounded-full bg-emerald-500 text-[10px] font-bold text-slate-950 flex items-center justify-center">
            {unreadCount > 9 ? '9+' : unreadCount}
          </span>
        )}
      </button>

      {open && (
        <div className="fixed left-3 right-3 top-16 sm:absolute sm:top-auto sm:left-auto sm:right-0 mt-2 sm:w-96 rounded-2xl bg-white dark:bg-[#072217] border border-slate-200 dark:border-emerald-800/80 shadow-2xl z-50 overflow-hidden">
          <div className="px-4 py-3 border-b border-slate-200 dark:border-emerald-900/70 flex items-center justify-between">
            <span className="font-semibold text-sm text-slate-900 dark:text-white">
              Notifications ({unreadCount} unread)
            </span>
            <div className="flex items-center gap-1.5">
              <button
                type="button"
                onClick={toggleSound}
                title={soundEnabled ? 'Mute alert sound' : 'Enable alert sound'}
                className="p-1.5 rounded-lg hover:bg-slate-100 dark:hover:bg-emerald-900/50 text-slate-500 dark:text-emerald-300"
              >
                {soundEnabled ? <Volume2 className="w-4 h-4" /> : <VolumeX className="w-4 h-4" />}
              </button>
              <button
                type="button"
                onClick={markAllRead}
                title="Mark all as read"
                className="p-1.5 rounded-lg hover:bg-slate-100 dark:hover:bg-emerald-900/50 text-slate-500 dark:text-emerald-300"
              >
                <CheckCheck className="w-4 h-4" />
              </button>
              <button
                type="button"
                onClick={clearAll}
                title="Clear all"
                className="p-1.5 rounded-lg hover:bg-slate-100 dark:hover:bg-emerald-900/50 text-rose-500"
              >
                <Trash2 className="w-4 h-4" />
              </button>
            </div>
          </div>

          <div className="max-h-80 overflow-y-auto divide-y divide-slate-100 dark:divide-emerald-900/50">
            {items.length === 0 ? (
              <div className="p-6 text-center text-sm text-slate-500 dark:text-slate-400">
                No notifications yet.
              </div>
            ) : (
              items.slice(0, 12).map((n) => (
                <button
                  key={n.id}
                  type="button"
                  onClick={() => !n.is_read && markRead(n.id)}
                  className={`w-full text-left px-4 py-3 hover:bg-slate-50 dark:hover:bg-emerald-900/30 transition ${
                    n.is_read ? 'opacity-70' : 'bg-emerald-50/50 dark:bg-emerald-900/20'
                  }`}
                >
                  <div className="flex items-center justify-between gap-2">
                    <span className="text-xs font-semibold text-emerald-700 dark:text-emerald-300">
                      {n.title}
                    </span>
                    {!n.is_read && <span className="w-2 h-2 rounded-full bg-emerald-500 shrink-0" />}
                  </div>
                  <p className="text-xs text-slate-600 dark:text-slate-300 mt-1 leading-relaxed">{n.message}</p>
                </button>
              ))
            )}
          </div>
        </div>
      )}
    </div>
  );
};
