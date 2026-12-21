import { useEffect, useRef, type RefObject } from "react";

const FOCUSABLE_SELECTOR =
    'button:not([disabled]), input:not([disabled]), select:not([disabled]), textarea:not([disabled]), a[href], [tabindex]:not([tabindex="-1"])';

interface UseModalAccessibilityOptions {
    isOpen: boolean;
    onClose: () => void;
    isBusy?: boolean;
    containerRef: RefObject<HTMLElement | null>;
    initialFocusRef?: RefObject<HTMLElement | null>;
}

export function useModalAccessibility({
    isOpen,
    onClose,
    isBusy = false,
    containerRef,
    initialFocusRef,
}: UseModalAccessibilityOptions) {
    const onCloseRef = useRef(onClose);
    const isBusyRef = useRef(isBusy);

    useEffect(() => {
        onCloseRef.current = onClose;
        isBusyRef.current = isBusy;
    });

    useEffect(() => {
        if (!isOpen) return;

        const previousOverflow = document.body.style.overflow;
        const previouslyFocused =
            document.activeElement instanceof HTMLElement
                ? document.activeElement
                : null;

        document.body.style.overflow = "hidden";

        const getFocusableElements = () => {
            const container = containerRef.current;
            if (!container) return [];
            return Array.from(
                container.querySelectorAll<HTMLElement>(FOCUSABLE_SELECTOR)
            );
        };

        const focusTarget = initialFocusRef?.current ?? getFocusableElements()[0];
        focusTarget?.focus();

        const handleKeyDown = (event: KeyboardEvent) => {
            if (event.key === "Escape") {
                if (!isBusyRef.current) {
                    event.preventDefault();
                    onCloseRef.current();
                }
                return;
            }

            if (event.key !== "Tab") return;

            const focusable = getFocusableElements();
            if (focusable.length === 0) {
                event.preventDefault();
                containerRef.current?.focus();
                return;
            }

            const first = focusable[0];
            const last = focusable[focusable.length - 1];
            const activeElement = document.activeElement;
            const focusOutside = !containerRef.current?.contains(activeElement);

            if (event.shiftKey && (activeElement === first || focusOutside)) {
                event.preventDefault();
                last.focus();
            } else if (!event.shiftKey && (activeElement === last || focusOutside)) {
                event.preventDefault();
                first.focus();
            }
        };

        document.addEventListener("keydown", handleKeyDown);

        return () => {
            document.removeEventListener("keydown", handleKeyDown);
            document.body.style.overflow = previousOverflow;
            if (previouslyFocused?.isConnected) {
                previouslyFocused.focus();
            }
        };
    }, [isOpen, containerRef, initialFocusRef]);
}
