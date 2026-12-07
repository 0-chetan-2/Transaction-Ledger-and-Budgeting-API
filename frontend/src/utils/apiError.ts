type ErrorRecord = Record<string, unknown>;

const safeFieldNames: Record<string, string> = {
  email: "Email address",
  password: "Password",
  username: "Username",
};

const sensitiveAssignment =
  /\b(password|secret(?:_key)?|access[_-]?token|token|authorization)(\s*[:=]\s*)("[^"]*"|'[^']*'|[^\s,;]+)/gi;
const bearerCredential = /\bBearer\s+[A-Za-z0-9._~+/-]+=*/gi;
const credentialUrl = /\b(?:postgres(?:ql)?(?:\+\w+)?|https?):\/\/[^\s"'<>]+/gi;
const stackTrace =
  /Traceback \(most recent call last\)|File ["'][^"']+["'], line \d+|(?:^|\n)\s*at\s+.+\.(?:c?js|mjs|ts|tsx):\d+(?::\d+)?/i;

function isRecord(value: unknown): value is ErrorRecord {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}

function safeMessage(value: unknown): string | null {
  if (typeof value !== "string") return null;

  const collapsed = value.replace(/\s+/g, " ").trim();
  if (!collapsed || stackTrace.test(value)) return null;

  return collapsed
    .replace(credentialUrl, "[redacted URL]")
    .replace(bearerCredential, "Bearer [redacted]")
    .replace(sensitiveAssignment, "$1$2[redacted]")
    .slice(0, 300);
}

function validationMessage(value: unknown): string | null {
  if (!isRecord(value)) return null;

  const message = safeMessage(value.msg);
  if (!message) return null;

  const location = Array.isArray(value.loc) ? value.loc : [];
  const field = [...location]
    .reverse()
    .find((part): part is string => typeof part === "string");
  const fieldName = field ? safeFieldNames[field] : undefined;

  return fieldName ? `${fieldName}: ${message}` : message;
}

/** Converts supported FastAPI error details into safe, user-facing text. */
export function normalizeApiErrorDetail(
  detail: unknown,
  fallback: string,
): string {
  if (typeof detail === "string") {
    return safeMessage(detail) ?? fallback;
  }

  if (Array.isArray(detail)) {
    const messages = detail
      .slice(0, 5)
      .map(validationMessage)
      .filter((message): message is string => message !== null);

    if (messages.length > 0) {
      return [...new Set(messages)].join("; ");
    }
  }

  return fallback;
}
