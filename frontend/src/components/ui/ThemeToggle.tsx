import { useTheme } from "../../hooks/useTheme.ts";
import { Button } from "./Button.tsx";
import { MoonIcon, SunIcon } from "./icons.tsx";

export function ThemeToggle() {
  const { theme, toggle } = useTheme();
  const next = theme === "dark" ? "light" : "dark";
  return (
    <Button variant="ghost" size="icon" onClick={toggle} aria-label={`Switch to ${next} theme`}>
      {theme === "dark" ? <SunIcon /> : <MoonIcon />}
    </Button>
  );
}
