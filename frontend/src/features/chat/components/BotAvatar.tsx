import { Boxy, type BoxyMood } from "../../../components/ui/Boxy.tsx";

/** Boxy beside each reply, in the mood that matches it. */
export function BotAvatar({ mood = "idle" }: { mood?: BoxyMood }) {
  return <Boxy mood={mood} className="-mt-1 size-11 sm:size-12" />;
}
