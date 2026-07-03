'use client';

import ChatBot from '@/components/chat/ChatBot';

export default function DoctorChatPage() {
  return (
    <ChatBot
      sessionType="clinical_support"
      title="Clinical AI Support"
      placeholder="Ask about diagnosis support, drug interactions, or clinical guidelines..."
    />
  );
}
