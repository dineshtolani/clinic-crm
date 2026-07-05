'use client';

import { useState, useRef, useEffect, useCallback } from 'react';
import { Send, Bot, User, AlertTriangle, Clock } from 'lucide-react';
import { aiChat } from '@/lib/api';
import type { ChatMessage, GuardrailResult } from '@/types';

interface ChatBotProps {
  sessionType?: string;
  title?: string;
  placeholder?: string;
}

export default function ChatBot({
  sessionType = 'patient_chatbot',
  title = 'AI Health Assistant',
  placeholder = 'Ask me about your health, appointments, or prescriptions...',
}: ChatBotProps) {
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [input, setInput] = useState('');
  const [loading, setLoading] = useState(false);
  const messagesEndRef = useRef<HTMLDivElement>(null);
  const textareaRef = useRef<HTMLTextAreaElement>(null);

  const hasMessages = messages.length > 0;

  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [messages]);

  const adjustTextareaHeight = useCallback(() => {
    const el = textareaRef.current;
    if (!el) return;
    el.style.height = 'auto';
    el.style.height = Math.min(el.scrollHeight, 200) + 'px';
  }, []);

  useEffect(() => {
    adjustTextareaHeight();
  }, [input, adjustTextareaHeight]);

  const sendMessage = async () => {
    if (!input.trim() || loading) return;

    const userMsg: ChatMessage = {
      role: 'user',
      content: input.trim(),
      timestamp: new Date(),
    };

    setMessages(prev => [...prev, userMsg]);
    setInput('');
    setLoading(true);

    try {
      const res = await aiChat.send(userMsg.content, sessionType);
      const assistantMsg: ChatMessage = {
        role: 'assistant',
        content: res.response,
        timestamp: new Date(),
        guardrails_applied: res.guardrails_applied,
        disclaimer: res.disclaimer,
      };
      setMessages(prev => [...prev, assistantMsg]);
    } catch {
      setMessages(prev => [...prev, {
        role: 'assistant',
        content: 'Sorry, I encountered an error. Please try again.',
        timestamp: new Date(),
      }]);
    } finally {
      setLoading(false);
    }
  };

  const handleKeyDown = (e: React.KeyboardEvent) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault();
      sendMessage();
    }
  };

  // ── Empty state: centered layout ──────────────────────────
  if (!hasMessages) {
    return (
      <div className="flex h-[calc(100vh-8rem)] flex-col rounded-xl border border-gray-200 bg-white">
        <div className="flex items-center gap-3 border-b border-gray-200 px-6 py-4">
          <div className="flex h-10 w-10 items-center justify-center rounded-full bg-blue-100">
            <Bot className="h-5 w-5 text-blue-600" />
          </div>
          <div>
            <h2 className="font-semibold text-gray-900">{title}</h2>
            <p className="text-xs text-gray-500">Powered by DeepSeek R1 (Self-hosted) &mdash; No data leaves infrastructure</p>
          </div>
        </div>

        <div className="flex flex-1 flex-col items-center justify-center px-6">
          <div className="flex h-20 w-20 items-center justify-center rounded-full bg-blue-100 mb-6">
            <Bot className="h-10 w-10 text-blue-600" />
          </div>
          <h3 className="text-2xl font-bold text-gray-900 mb-2">How can I help you today?</h3>
          <p className="text-sm text-gray-500 max-w-md text-center mb-8">
            I can help with appointment scheduling, prescription information, health questions,
            and navigating our services. Your data stays private and secure.
          </p>

          <div className="w-full max-w-2xl">
            <div className="flex gap-3 items-end">
              <textarea
                ref={textareaRef}
                value={input}
                onChange={(e) => setInput(e.target.value)}
                onKeyDown={handleKeyDown}
                placeholder={placeholder}
                rows={1}
                className="flex-1 resize-none rounded-xl border border-gray-300 px-4 py-3 text-sm focus:border-blue-500 focus:outline-none focus:ring-1 focus:ring-blue-500"
                style={{ backgroundColor: '#ffffff', color: '#111827' }}
              />
              <button
                onClick={sendMessage}
                disabled={!input.trim() || loading}
                className="flex h-12 w-12 shrink-0 items-center justify-center rounded-xl bg-blue-600 text-white hover:bg-blue-700 disabled:opacity-50 disabled:cursor-not-allowed"
              >
                <Send className="h-5 w-5" />
              </button>
            </div>
            <div className="mt-3 flex flex-wrap justify-center gap-2">
              {[
                'What are the clinic hours?',
                'How do I schedule an appointment?',
                'What are my current prescriptions?',
                'How do I request my medical records?',
              ].map(q => (
                <button
                  key={q}
                  onClick={() => { setInput(q); textareaRef.current?.focus(); }}
                  className="rounded-full border border-gray-200 px-4 py-1.5 text-xs text-gray-600 hover:bg-gray-50"
                >
                  {q}
                </button>
              ))}
            </div>
          </div>
        </div>

        <div className="border-t border-gray-200 px-6 py-3">
          <div className="rounded-lg bg-amber-50 border border-amber-200 px-3 py-2 text-xs text-amber-700">
            <strong>AI Disclaimer:</strong> This is an AI assistant for general health information only.
            Always consult your healthcare provider for medical advice. In emergencies, call 911.
          </div>
        </div>
      </div>
    );
  }

  // ── Chat state: messages with input at bottom ──────────────
  return (
    <div className="flex h-[calc(100vh-8rem)] flex-col rounded-xl border border-gray-200 bg-white">
      <div className="flex items-center gap-3 border-b border-gray-200 px-6 py-4">
        <div className="flex h-10 w-10 items-center justify-center rounded-full bg-blue-100">
          <Bot className="h-5 w-5 text-blue-600" />
        </div>
        <div>
          <h2 className="font-semibold text-gray-900">{title}</h2>
          <p className="text-xs text-gray-500">Powered by DeepSeek R1 (Self-hosted) &mdash; No data leaves infrastructure</p>
        </div>
      </div>

      <div className="flex-1 overflow-y-auto px-6 py-4 space-y-4">
        {messages.map((msg, i) => (
          <div key={i} className={`flex gap-3 ${msg.role === 'user' ? 'justify-end' : ''}`}>
            {msg.role === 'assistant' && (
              <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-full bg-blue-100">
                <Bot className="h-4 w-4 text-blue-600" />
              </div>
            )}
            <div className={`max-w-[70%] ${msg.role === 'user' ? 'order-first' : ''}`}>
              <div className={`rounded-2xl px-4 py-3 ${
                msg.role === 'user'
                  ? 'bg-blue-600 text-white'
                  : 'bg-gray-100 text-gray-900'
              }`}>
                <p className="text-sm whitespace-pre-wrap">{msg.content}</p>
              </div>

              {msg.guardrails_applied && msg.guardrails_applied.length > 0 && (
                <div className="mt-2 space-y-1">
                  {msg.guardrails_applied.map((g: GuardrailResult, j: number) => (
                    <div key={j} className={`flex items-center gap-2 rounded-lg px-3 py-2 text-xs ${
                      g.action === 'BLOCK' || g.action === 'DECLINE'
                        ? 'bg-red-50 text-red-700'
                        : g.action === 'EMERGENCY' || g.action === 'CRISIS'
                        ? 'bg-orange-50 text-orange-700'
                        : 'bg-yellow-50 text-yellow-700'
                    }`}>
                      <AlertTriangle className="h-3 w-3 shrink-0" />
                      <span>{g.reason}</span>
                    </div>
                  ))}
                </div>
              )}

              {msg.disclaimer && (
                <div className="mt-2 rounded-lg bg-amber-50 border border-amber-200 px-3 py-2 text-xs text-amber-700">
                  <strong>Disclaimer:</strong> {msg.disclaimer}
                </div>
              )}

              <div className="mt-1 flex items-center gap-1 text-xs text-gray-400">
                <Clock className="h-3 w-3" />
                {msg.timestamp.toLocaleTimeString()}
              </div>
            </div>
            {msg.role === 'user' && (
              <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-full bg-blue-600">
                <User className="h-4 w-4 text-white" />
              </div>
            )}
          </div>
        ))}

        {loading && (
          <div className="flex gap-3">
            <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-full bg-blue-100">
              <Bot className="h-4 w-4 text-blue-600" />
            </div>
            <div className="rounded-2xl bg-gray-100 px-4 py-3">
              <div className="flex gap-1">
                <div className="h-2 w-2 rounded-full bg-gray-400 animate-bounce" />
                <div className="h-2 w-2 rounded-full bg-gray-400 animate-bounce [animation-delay:0.1s]" />
                <div className="h-2 w-2 rounded-full bg-gray-400 animate-bounce [animation-delay:0.2s]" />
              </div>
            </div>
          </div>
        )}
        <div ref={messagesEndRef} />
      </div>

      <div className="border-t border-gray-200 px-6 py-4">
        <div className="flex gap-3 items-end">
          <textarea
            ref={textareaRef}
            value={input}
            onChange={(e) => setInput(e.target.value)}
            onKeyDown={handleKeyDown}
            placeholder={placeholder}
            rows={1}
            className="flex-1 resize-none rounded-xl border border-gray-300 px-4 py-3 text-sm focus:border-blue-500 focus:outline-none focus:ring-1 focus:ring-blue-500"
            style={{ backgroundColor: '#ffffff', color: '#111827' }}
          />
          <button
            onClick={sendMessage}
            disabled={!input.trim() || loading}
            className="flex h-12 w-12 shrink-0 items-center justify-center rounded-xl bg-blue-600 text-white hover:bg-blue-700 disabled:opacity-50 disabled:cursor-not-allowed"
          >
            <Send className="h-5 w-5" />
          </button>
        </div>
        <p className="mt-1.5 text-[11px] text-gray-400">Press <kbd className="px-1 py-0.5 rounded border border-gray-300 text-[10px]">Enter</kbd> to send, <kbd className="px-1 py-0.5 rounded border border-gray-300 text-[10px]">Shift+Enter</kbd> for new line</p>
      </div>
    </div>
  );
}
