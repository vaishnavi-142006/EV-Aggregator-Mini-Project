import React, { createContext, useCallback, useContext, useEffect, useRef, useState } from 'react';
import { useQueryClient } from '@tanstack/react-query';
import { NotificationItem } from '../types';
import { notificationApi } from '../services/endpoints';
import { getMemoryAccessToken } from '../services/api';
import { useAuth } from './AuthContext';
import { useToast } from './ToastContext';

interface NotificationContextValue {
  items: NotificationItem[];
  unreadCount: number;
  soundEnabled: boolean;
  refresh: () => Promise<void>;
  markRead: (id: number) => Promise<void>;
  markAllRead: () => Promise<void>;
  clearAll: () => Promise<void>;
  toggleSound: () => Promise<void>;
}

const NotificationContext = createContext<NotificationContextValue | undefined>(undefined);

function playSoftChime() {
  try {
    const AudioCtx = window.AudioContext || (window as unknown as { webkitAudioContext: typeof AudioContext }).webkitAudioContext;
    if (!AudioCtx) return;
    const ctx = new AudioCtx();
    const osc = ctx.createOscillator();
    const gain = ctx.createGain();
    osc.type = 'sine';
    osc.frequency.setValueAtTime(660, ctx.currentTime);
    osc.frequency.exponentialRampToValueAtTime(880, ctx.currentTime + 0.12);
    gain.gain.setValueAtTime(0.06, ctx.currentTime);
    gain.gain.exponentialRampToValueAtTime(0.001, ctx.currentTime + 0.25);
    osc.connect(gain);
    gain.connect(ctx.destination);
    osc.start();
    osc.stop(ctx.currentTime + 0.26);
  } catch {
    // browser autoplay policy may block audio before user gesture
  }
}

export const NotificationProvider: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const { user } = useAuth();
  const { showToast } = useToast();
  const queryClient = useQueryClient();
  const [items, setItems] = useState<NotificationItem[]>([]);
  const [unreadCount, setUnreadCount] = useState(0);
  const [soundEnabled, setSoundEnabled] = useState(true);

  const wsRef = useRef<WebSocket | null>(null);
  const soundEnabledRef = useRef(soundEnabled);
  soundEnabledRef.current = soundEnabled;
  const showToastRef = useRef(showToast);
  showToastRef.current = showToast;
  const queryClientRef = useRef(queryClient);
  queryClientRef.current = queryClient;

  const userId = user?.id ?? null;

  const refresh = useCallback(async () => {
    if (!userId) return;
    try {
      const data = await notificationApi.list();
      setItems(data.items || []);
      setUnreadCount(data.unread_count || 0);
    } catch {
      // silent fallback
    }
  }, [userId]);

  useEffect(() => {
    if (!userId) {
      setItems([]);
      setUnreadCount(0);
      return;
    }

    let disposed = false;
    let reconnectTimer: number | undefined;

    refresh();
    notificationApi
      .getPrefs()
      .then((p) => {
        if (!disposed) setSoundEnabled(p.sound_enabled);
      })
      .catch(() => {});

    const proto = window.location.protocol === 'https:' ? 'wss:' : 'ws:';
    const wsUrl = proto+'//'+window.location.host+'/ws/notifications';
    const connect = () => {
      if (disposed) return;
      try {
        const ws = new WebSocket(wsUrl);
        wsRef.current = ws;
        ws.onmessage = (event) => {
          if (disposed) return;
          try {
            const payload = JSON.parse(event.data);
            if (payload.type === 'notification' && payload.data) {
              setItems((prev) => [payload.data, ...prev]);
              setUnreadCount((c) => c + 1);
              showToastRef.current(payload.data.title, 'info');
              if (soundEnabledRef.current) playSoftChime();
              const evt = String(payload.data.event_type || '');
              if (evt.includes('booking') || evt.includes('session') || evt.includes('payment')) {
                queryClientRef.current.invalidateQueries({ queryKey: ['host-bookings'] });
                queryClientRef.current.invalidateQueries({ queryKey: ['host-sessions'] });
                queryClientRef.current.invalidateQueries({ queryKey: ['host-dashboard'] });
                queryClientRef.current.invalidateQueries({ queryKey: ['my-bookings'] });
                queryClientRef.current.invalidateQueries({ queryKey: ['user-dashboard'] });
                queryClientRef.current.invalidateQueries({ queryKey: ['station-slots'] });
              }
            }
          } catch {
            // ignore
          }
        };
        ws.onclose = () => {
          if (!disposed) {
            reconnectTimer = window.setTimeout(connect, 10000);
          }
        };
      } catch {
        // fallback polling handles updates
      }
    };
    connect();

    const pollTimer = window.setInterval(refresh, 30000);
    return () => {
      disposed = true;
      if (reconnectTimer) clearTimeout(reconnectTimer);
      clearInterval(pollTimer);
      if (wsRef.current) {
        wsRef.current.onclose = null;
        wsRef.current.close();
        wsRef.current = null;
      }
    };
  }, [userId, refresh]);

  const markRead = async (id: number) => {
    await notificationApi.markRead(id);
    setItems((prev) => prev.map((n) => (n.id === id ? { ...n, is_read: true } : n)));
    setUnreadCount((c) => Math.max(0, c - 1));
  };

  const markAllRead = async () => {
    await notificationApi.markAllRead();
    setItems((prev) => prev.map((n) => ({ ...n, is_read: true })));
    setUnreadCount(0);
  };

  const clearAll = async () => {
    await notificationApi.clear();
    setItems([]);
    setUnreadCount(0);
  };

  const toggleSound = async () => {
    const next = !soundEnabled;
    setSoundEnabled(next);
    await notificationApi.updatePrefs({ sound_enabled: next });
  };

  return (
    <NotificationContext.Provider
      value={{ items, unreadCount, soundEnabled, refresh, markRead, markAllRead, clearAll, toggleSound }}
    >
      {children}
    </NotificationContext.Provider>
  );
};

export function useNotifications() {
  const ctx = useContext(NotificationContext);
  if (!ctx) throw new Error('useNotifications must be used inside NotificationProvider');
  return ctx;
}
