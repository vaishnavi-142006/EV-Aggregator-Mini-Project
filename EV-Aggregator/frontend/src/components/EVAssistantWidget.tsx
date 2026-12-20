import { lastCenter } from './Travel';
import React, { useEffect, useState } from 'react';
import { Bot, Send, X, Mic, Volume2, Trash2, Sparkles } from 'lucide-react';
import { assistantApi } from '../services/endpoints';
import { extractErrorMessage } from '../services/api';
import { useAuth } from '../context/AuthContext';
import { useToast } from '../context/ToastContext';

interface ChatMsg {
  id?: number;
  sender: 'user' | 'assistant';
  content: string;
  mode_used?: string;
  sources?: Array<{ source: string; title: string; excerpt?: string }>;
}

export const EVAssistantPanel: React.FC<{ embedded?: boolean }> = ({ embedded = false }) => {
  const { user } = useAuth();
  const { showToast } = useToast();
  const [messages, setMessages] = useState<ChatMsg[]>([]);
  const [suggestions, setSuggestions] = useState<string[]>([]);
  const [language, setLanguage] = useState<'en' | 'kn' | 'hi'>(user?.preferred_language || 'en');
  const [input, setInput] = useState('');
  const [conversationId, setConversationId] = useState<number | null>(null);
  const [sending, setSending] = useState(false);

  const chatLog = React.useRef<HTMLDivElement>(null);
  useEffect(() => {
    if (chatLog.current) chatLog.current.scrollTop = chatLog.current.scrollHeight;
  }, [messages, sending]);
  useEffect(() => {
    let active = true;
    assistantApi
      .suggestions()
      .then((d) => setSuggestions(d.questions || []))
      .catch(() => {});
    assistantApi
      .history()
      .then((d) => {
        if (!active) return;
        setConversationId((id) => id ?? d.conversation_id);
        setMessages((current) => (current.length ? current : d.messages || []));
      })
      .catch(() => {});
    return () => {
      active = false;
    };
  }, []);

  const sendMessage = async (text?: string) => {
    const msgText = (text ?? input).trim();
    if (!msgText || sending) return;
    setInput('');
    setMessages((prev) => [...prev, { sender: 'user', content: msgText }]);
    setSending(true);
    try {
      const res = await assistantApi.chat({
        message: msgText,
        lat: lastCenter.lat,
        lon: lastCenter.lon,
        language,
        conversation_id: conversationId,
      });
      setConversationId(res.conversation_id);
      setMessages((prev) => [
        ...prev,
        {
          id: res.message_id,
          sender: 'assistant',
          content: res.reply,
          mode_used: res.mode_used,
          sources: res.sources,
        },
      ]);
    } catch (err) {
      showToast(extractErrorMessage(err), 'error');
    } finally {
      setSending(false);
    }
  };

  const clearChat = async () => {
    await assistantApi.clear();
    setMessages([]);
    setConversationId(null);
    showToast('Conversation cleared', 'info');
  };

  const startVoiceInput = () => {
    const SpeechRec =
      (window as unknown as { SpeechRecognition?: any; webkitSpeechRecognition?: any }).SpeechRecognition ||
      (window as unknown as { webkitSpeechRecognition?: any }).webkitSpeechRecognition;
    if (!SpeechRec) {
      showToast('Voice input is not supported in this browser.', 'info');
      return;
    }
    const rec = new SpeechRec();
    rec.lang = language === 'kn' ? 'kn-IN' : language === 'hi' ? 'hi-IN' : 'en-IN';
    rec.onresult = (e: any) => {
      const transcript = e.results?.[0]?.[0]?.transcript;
      if (transcript) setInput(transcript);
    };
    rec.start();
  };

  const speakText = (text: string) => {
    if (!('speechSynthesis' in window)) return;
    window.speechSynthesis.cancel();
    const utt = new SpeechSynthesisUtterance(text.replace(/[*#`]/g, '').slice(0, 450));
    utt.lang = language === 'kn' ? 'kn-IN' : language === 'hi' ? 'hi-IN' : 'en-IN';
    window.speechSynthesis.speak(utt);
  };

  return (
    <div
      className={`flex flex-col bg-white dark:bg-[#072217] border border-slate-200 dark:border-emerald-800/70 rounded-2xl overflow-hidden ${
        embedded ? 'h-[calc(100vh-11rem)]' : 'h-[520px] shadow-2xl'
      }`}
    >
      <div className="px-4 py-3 bg-gradient-to-r from-emerald-900 to-emerald-800 text-white flex items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          <Bot className="w-5 h-5 text-emerald-300" />
          <div>
            <h3 className="text-sm font-semibold">EV Assistant (RAG + Live Data)</h3>
            <p className="text-[11px] text-emerald-200/80">Role-authorized • EN / ಕನ್ನಡ / हिंदी</p>
          </div>
        </div>
        <div className="flex items-center gap-1.5">
          <select
            aria-label="Assistant language"
            value={language}
            onChange={(e) => setLanguage(e.target.value as 'en' | 'kn' | 'hi')}
            className="text-xs rounded-lg bg-emerald-950/80 border border-emerald-600/50 px-2 py-1 text-white"
          >
            <option value="en">English</option>
            <option value="kn">ಕನ್ನಡ</option>
            <option value="hi">हिंदी</option>
          </select>
          <button
            type="button"
            onClick={clearChat}
            title="Clear conversation"
            className="p-1.5 rounded-lg hover:bg-emerald-700/60"
          >
            <Trash2 className="w-4 h-4" />
          </button>
        </div>
      </div>

      <div ref={chatLog} role="log" aria-live="polite" className="flex-1 overflow-y-auto p-4 space-y-3">
        {messages.length === 0 && (
          <div className="space-y-3">
            <div className="rounded-xl bg-emerald-500/10 border border-emerald-500/20 p-3 text-xs text-slate-700 dark:text-emerald-100">
              Ask me about nearby chargers, compatibility, cost estimates, host verification, smart pricing,
              or your bookings.
            </div>
            <div className="flex flex-wrap gap-1.5">
              {suggestions.map((q) => (
                <button
                  key={q}
                  type="button"
                  onClick={() => sendMessage(q)}
                  className="text-left text-xs px-3 py-1.5 rounded-xl border border-emerald-500/30 bg-emerald-50 dark:bg-emerald-950/60 text-emerald-800 dark:text-emerald-300 hover:bg-emerald-100 dark:hover:bg-emerald-900/70 transition"
                >
                  <Sparkles className="w-3 h-3 inline mr-1" />
                  {q}
                </button>
              ))}
            </div>
          </div>
        )}

        {messages.map((m, idx) => (
          <div key={idx} className={`flex ${m.sender === 'user' ? 'justify-end' : 'justify-start'}`}>
            <div
              className={`max-w-[85%] rounded-2xl px-3.5 py-2.5 text-sm whitespace-pre-wrap leading-relaxed ${
                m.sender === 'user'
                  ? 'bg-emerald-600 text-white rounded-br-sm'
                  : 'bg-slate-100 dark:bg-emerald-950/80 border border-slate-200 dark:border-emerald-800/70 text-slate-800 dark:text-slate-100 rounded-bl-sm'
              }`}
            >
              <div>{m.content}</div>
              {m.sender === 'assistant' && (
                <div className="mt-2 pt-2 border-t border-slate-200 dark:border-emerald-800/60 flex items-center justify-between gap-2 text-[11px] text-slate-500 dark:text-emerald-300/80">
                  <div className="min-w-0 space-y-1">
                    <span>
                      {m.mode_used === 'llm_rag'
                        ? 'AI with verified guides'
                        : m.mode_used === 'no_evidence'
                          ? 'No matching guide'
                          : m.sources?.length
                            ? 'Local guide'
                            : 'EV Aggregator'}
                    </span>
                    {m.sources?.map(
                      (src, index, all) =>
                        all.findIndex((x) => x.source === src.source) === index && (
                          <details key={src.source}>
                            <summary className="cursor-pointer font-semibold break-words">
                              Source · {src.title}
                            </summary>
                            <p className="mt-1 whitespace-pre-wrap break-words">
                              {src.excerpt || src.source}
                            </p>
                          </details>
                        ),
                    )}
                  </div>
                  <button
                    type="button"
                    onClick={() => speakText(m.content)}
                    className="p-1 rounded hover:bg-emerald-500/20"
                    title="Read aloud"
                  >
                    <Volume2 className="w-3.5 h-3.5" />
                  </button>
                </div>
              )}
            </div>
          </div>
        ))}
        {sending && (
          <div className="text-xs text-emerald-600 dark:text-emerald-400 animate-pulse">
            EV Assistant is thinking...
          </div>
        )}
      </div>

      <form
        onSubmit={(e) => {
          e.preventDefault();
          sendMessage();
        }}
        className="p-3 border-t border-slate-200 dark:border-emerald-900/70 flex items-center gap-2"
      >
        <button
          type="button"
          onClick={startVoiceInput}
          title="Voice input"
          className="p-2 rounded-xl border border-slate-200 dark:border-emerald-800 text-slate-600 dark:text-emerald-300 hover:bg-emerald-50 dark:hover:bg-emerald-900/50"
        >
          <Mic className="w-4 h-4" />
        </button>
        <input
          type="text"
          value={input}
          onChange={(e) => setInput(e.target.value)}
          placeholder="Ask EV Assistant..."
          className="min-w-0 flex-1 rounded-xl border border-slate-200 dark:border-emerald-800 bg-slate-50 dark:bg-emerald-950/60 px-3 py-2 text-sm text-slate-900 dark:text-white focus:outline-none focus:ring-2 focus:ring-emerald-500"
        />
        <button
          type="submit"
          disabled={sending || !input.trim()}
          className="p-2.5 rounded-xl bg-emerald-600 hover:bg-emerald-500 disabled:opacity-50 text-white transition"
          aria-label="Send message"
        >
          <Send className="w-4 h-4" />
        </button>
      </form>
    </div>
  );
};

export const EVAssistantFloatingWidget: React.FC = () => {
  const [open, setOpen] = useState(false);

  return (
    <div className="fixed bottom-5 right-5 z-40">
      {open && (
        <div className="mb-3 w-[calc(100vw-2.5rem)] sm:w-96 max-h-[calc(100dvh-7rem)] overflow-y-auto">
          <div className="flex justify-end mb-1">
            <button
              type="button"
              onClick={() => setOpen(false)}
              className="p-1.5 rounded-full bg-slate-900/80 text-white hover:bg-slate-800"
              aria-label="Close AI Assistant"
            >
              <X className="w-4 h-4" />
            </button>
          </div>
          <EVAssistantPanel />
        </div>
      )}
      <button
        type="button"
        onClick={() => setOpen((o) => !o)}
        className="flex items-center gap-2 px-4 py-3 rounded-full bg-gradient-to-r from-emerald-600 to-emerald-500 hover:from-emerald-500 hover:to-emerald-400 text-white font-semibold text-sm shadow-xl shadow-emerald-950/50 border border-emerald-300/30 transition"
        aria-label="Toggle AI Assistant"
      >
        <Bot className="w-5 h-5" />
        <span className="hidden sm:inline">AI Assistant</span>
      </button>
    </div>
  );
};
