import { useEffect, useRef } from "react";
import { useNavigate } from "react-router-dom";
import { QUICK_NAV_COMMANDS } from "../lib/navigationHistory";

const SHORTCUT_MAP = Object.fromEntries(
  QUICK_NAV_COMMANDS.filter((c) => c.shortcut).map((c) => [c.shortcut, c.to]),
);

function isEditableTarget(target) {
  if (!target) return false;
  const tag = target.tagName;
  return (
    tag === "INPUT" ||
    tag === "TEXTAREA" ||
    tag === "SELECT" ||
    Boolean(target.isContentEditable)
  );
}

/**
 * Safe two-key navigation chords (`g` followed by `d`/`w`/`p`/`t`/`c`/`a`/`n`/`s`)
 * that do not conflict with browser or OS shortcuts.
 */
export function useKeyboardShortcuts() {
  const navigate = useNavigate();
  const gPressedAtRef = useRef(0);

  useEffect(() => {
    const handleKeyDown = (e) => {
      if (e.metaKey || e.ctrlKey || e.altKey) return;
      if (isEditableTarget(e.target)) return;

      const key = e.key?.toLowerCase();
      if (!key) return;

      const now = Date.now();
      if (key === "g") {
        gPressedAtRef.current = now;
        return;
      }

      if (now - gPressedAtRef.current <= 900 && SHORTCUT_MAP[key]) {
        e.preventDefault();
        gPressedAtRef.current = 0;
        navigate(SHORTCUT_MAP[key]);
      } else {
        gPressedAtRef.current = 0;
      }
    };

    window.addEventListener("keydown", handleKeyDown);
    return () => window.removeEventListener("keydown", handleKeyDown);
  }, [navigate]);
}
