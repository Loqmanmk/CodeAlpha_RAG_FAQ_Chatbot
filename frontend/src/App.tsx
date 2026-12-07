import { Route, Routes } from "react-router";

import { NotFoundPage } from "./app/NotFoundPage.tsx";
import { ChatPage } from "./features/chat/ChatPage.tsx";

/** Routes only; providers and the router itself are set up in main.tsx. */
export function App() {
  return (
    <Routes>
      <Route path="/" element={<ChatPage />} />
      <Route path="*" element={<NotFoundPage />} />
    </Routes>
  );
}
