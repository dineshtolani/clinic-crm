'use client';

import ChatBot from '@/components/chat/ChatBot';

export default function PatientChatPage() {
  return (
    <ChatBot
      sessionType="patient_chatbot"
      title="AI Health Assistant"
      placeholder="Ask about your health, appointments, or prescriptions..."
    />
  );
}
