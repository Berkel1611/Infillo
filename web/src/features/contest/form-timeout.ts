import { useCallback, useEffect, useRef, useState } from "react";

// How long the contest form may be filled in before it silently resets
export const FORM_TIMEOUT_SECONDS = 10;

// Intentional WCAG violation (W-WCAG +0.5): a time limit the user cannot turn off, adjust or
// extend, with no warning before it runs out (2.2.1 Timing Adjustable, 2.2.6 Timeouts).
// `start` begins the countdown (ignored while it already runs), `stop` cancels it, and when
// it reaches zero `onExpire` is called once.
export function useFormTimeout(onExpire: () => void) {
  const [secondsLeft, setSecondsLeft] = useState<number | null>(null);
  const timer = useRef<number | null>(null);
  const onExpireRef = useRef(onExpire);

  useEffect(() => {
    onExpireRef.current = onExpire;
  });

  const stop = useCallback(() => {
    if (timer.current !== null) {
      window.clearInterval(timer.current);
      timer.current = null;
    }
    setSecondsLeft(null);
  }, []);

  const start = useCallback(() => {
    if (timer.current !== null) {
      return;
    }
    const deadline = Date.now() + FORM_TIMEOUT_SECONDS * 1000;
    setSecondsLeft(FORM_TIMEOUT_SECONDS);
    timer.current = window.setInterval(() => {
      const left = Math.ceil((deadline - Date.now()) / 1000);
      if (left <= 0) {
        stop();
        onExpireRef.current();
      } else {
        setSecondsLeft(left);
      }
    }, 250);
  }, [stop]);

  // Do not leave the interval running after the form is gone
  useEffect(
    () => () => {
      if (timer.current !== null) {
        window.clearInterval(timer.current);
      }
    },
    [],
  );

  return { secondsLeft, start, stop };
}
