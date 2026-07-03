'use client';

import ChatBot from '@/components/chat/ChatBot';

export default function PharmacyChatPage() {
  return (
    <ChatBot
      sessionType="pharmacy_assistant"
      title="Pharmacy AI Assistant"
      placeholder="Ask about medicine inventory, drug interactions, or prescription verification..."
    />
  );
}
