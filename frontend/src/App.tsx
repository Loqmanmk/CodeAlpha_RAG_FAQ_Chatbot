import { Route, Routes } from "react-router";

import { NotFoundPage } from "./app/NotFoundPage.tsx";
import { AdminLoginPage } from "./features/admin/AdminLoginPage.tsx";
import { AdminPage } from "./features/admin/AdminPage.tsx";
import { ChatPage } from "./features/chat/ChatPage.tsx";

/** Routes only; providers and the router itself are set up in main.tsx. */
export function App() {
  return (
    <Routes>
      <Route path="/" element={<ChatPage />} />
      <Route path="/admin" element={<AdminPage />} />
      <Route path="/admin/login" element={<AdminLoginPage />} />
      <Route path="*" element={<NotFoundPage />} />
    </Routes>
  );
}
