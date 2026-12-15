import { useState } from 'react';
import { ChatbotWorkspace } from './ChatbotWorkspace';

export function ChatAssistantDrawer({ open, onClose }) {
  const [isExpanded, setIsExpanded] = useState(false);

  if (!open) return null;

  return (
    <aside
      aria-label="Trợ lý Chatbot BI"
      className={`fixed z-50 overflow-hidden rounded-2xl border border-teal-200 bg-white shadow-2xl transition-all duration-300 ${
        isExpanded
          ? 'bottom-2 right-2 left-2 top-2 sm:bottom-4 sm:right-4 sm:left-auto sm:top-auto sm:h-[85vh] sm:w-[680px]'
          : 'bottom-4 right-4 h-[560px] w-[min(94vw,440px)]'
      }`}
    >
      <ChatbotWorkspace
        mode="drawer"
        isExpanded={isExpanded}
        onToggleExpand={() => setIsExpanded((v) => !v)}
        onClose={onClose}
      />
    </aside>
  );
}
