import { useState } from "react";

import { FAQ_CATEGORIES, type Faq, type FaqCategory } from "../../api/schemas.ts";
import { Button } from "../../components/ui/Button.tsx";
import { useToast } from "../../components/ui/useToast.ts";
import { CATEGORY_LABELS } from "../chat/content.ts";
import { AdminHeader } from "./components/AdminHeader.tsx";
import { DeleteFaqDialog } from "./components/DeleteFaqDialog.tsx";
import { FaqEditorDialog } from "./components/FaqEditorDialog.tsx";
import { FaqList } from "./components/FaqList.tsx";
import { FeedbackSummaryCard } from "./components/FeedbackSummaryCard.tsx";
import { useDebouncedValue, useFaqs, useLogout } from "./hooks.ts";
import { RequireAdmin } from "./RequireAdmin.tsx";

const SEARCH_DEBOUNCE_MS = 250;

export function AdminPage() {
  return <RequireAdmin>{(session) => <FaqManager username={session.username} />}</RequireAdmin>;
}

/** Layout and wiring only: data comes from hooks, editing happens in dialogs. */
function FaqManager({ username }: { username: string }) {
  const [search, setSearch] = useState("");
  const [category, setCategory] = useState<FaqCategory | "">("");
  const [editing, setEditing] = useState<Faq | "new" | null>(null);
  const [deleting, setDeleting] = useState<Faq | null>(null);
  const query = useDebouncedValue(search, SEARCH_DEBOUNCE_MS);
  const faqs = useFaqs({ q: query, category: category || undefined });
  const logout = useLogout();
  const toast = useToast();

  return (
    <div className="min-h-dvh bg-surface text-fg">
      <AdminHeader
        username={username}
        signingOut={logout.isPending}
        onSignOut={() => {
          logout.mutate(undefined, {
            onSettled: () => {
              toast.show("Signed out");
            },
          });
        }}
      />
      <main className="mx-auto max-w-5xl space-y-6 px-4 py-8 sm:px-6">
        <div className="flex flex-wrap items-end justify-between gap-4">
          <div>
            <h1 className="text-heading font-semibold tracking-tight">FAQs</h1>
            <p className="text-small text-fg-muted" aria-live="polite">
              {faqs.data ? `${String(faqs.data.length)} shown` : " "}
            </p>
          </div>
          <Button
            variant="primary"
            onClick={() => {
              setEditing("new");
            }}
          >
            New FAQ
          </Button>
        </div>

        <FeedbackSummaryCard />

        <div role="search" className="grid gap-3 sm:grid-cols-[1fr_14rem]">
          <label className="sr-only" htmlFor="faq-search">
            Search FAQs
          </label>
          <input
            id="faq-search"
            type="search"
            value={search}
            onChange={(e) => {
              setSearch(e.target.value);
            }}
            placeholder="Search questions, answers or tags…"
            className="h-10 rounded-control border border-border-strong bg-surface-raised px-3 text-body placeholder:text-fg-muted focus:border-accent focus:outline-none"
          />
          <label className="sr-only" htmlFor="faq-category">
            Filter by category
          </label>
          <select
            id="faq-category"
            value={category}
            onChange={(e) => {
              setCategory(e.target.value as FaqCategory | "");
            }}
            className="h-10 rounded-control border border-border-strong bg-surface-raised px-3 text-body focus:border-accent focus:outline-none"
          >
            <option value="">All categories</option>
            {FAQ_CATEGORIES.map((value) => (
              <option key={value} value={value}>
                {CATEGORY_LABELS[value]}
              </option>
            ))}
          </select>
        </div>

        <FaqList
          faqs={faqs.data}
          loading={faqs.isPending}
          error={faqs.error}
          onRetry={() => void faqs.refetch()}
          onEdit={setEditing}
          onDelete={setDeleting}
        />
      </main>

      <FaqEditorDialog
        target={editing}
        onClose={() => {
          setEditing(null);
        }}
      />
      <DeleteFaqDialog
        faq={deleting}
        onClose={() => {
          setDeleting(null);
        }}
      />
    </div>
  );
}
