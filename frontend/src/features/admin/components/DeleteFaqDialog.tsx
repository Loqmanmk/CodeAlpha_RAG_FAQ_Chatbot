import type { Faq } from "../../../api/schemas.ts";
import { Button } from "../../../components/ui/Button.tsx";
import { Dialog } from "../../../components/ui/Dialog.tsx";
import { useToast } from "../../../components/ui/useToast.ts";
import { useDeleteFaq } from "../hooks.ts";

interface DeleteFaqDialogProps {
  faq: Faq | null;
  onClose: () => void;
}

/** Confirmation names the question, so the wrong FAQ is never deleted by accident. */
export function DeleteFaqDialog({ faq, onClose }: DeleteFaqDialogProps) {
  const remove = useDeleteFaq();
  const toast = useToast();

  const confirm = () => {
    if (!faq) return;
    remove.mutate(faq.id, {
      onSuccess: () => {
        toast.show("FAQ deleted. The assistant no longer uses it.");
        onClose();
      },
    });
  };

  return (
    <Dialog
      open={faq !== null}
      title="Delete this FAQ?"
      description="The assistant will stop using it right away. This can't be undone."
      onClose={() => {
        remove.reset();
        onClose();
      }}
    >
      <p className="rounded-control bg-surface-sunken px-3 py-2 text-body font-medium">
        {faq?.question}
      </p>
      {remove.error && (
        <p role="alert" className="rounded-control bg-danger-soft px-3 py-2 text-small text-fg">
          {remove.error.message}
        </p>
      )}
      <div className="flex justify-end gap-2">
        <Button onClick={onClose}>Cancel</Button>
        <Button
          className="bg-danger text-surface-raised hover:bg-danger/90"
          onClick={confirm}
          disabled={remove.isPending}
        >
          {remove.isPending ? "Deleting…" : "Delete"}
        </Button>
      </div>
    </Dialog>
  );
}
