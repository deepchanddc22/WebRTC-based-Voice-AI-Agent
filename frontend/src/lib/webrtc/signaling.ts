const API_URL = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";
const DEFAULT_TIMEOUT_MS = 10_000;

export class SignalingError extends Error {
  readonly status: number | null;

  constructor(message: string, status: number | null = null) {
    super(message);
    this.name = "SignalingError";
    this.status = status;
  }
}

type SendOfferOptions = {
  timeoutMs?: number;
  signal?: AbortSignal;
};

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null;
}

function readMessage(body: unknown, fallback: string): string {
  return isRecord(body) && typeof body.message === "string"
    ? body.message
    : fallback;
}

function readAnswer(body: unknown): RTCSessionDescriptionInit {
  const data = isRecord(body) ? body.data : null;

  if (
    !isRecord(data) ||
    typeof data.sdp !== "string" ||
    data.type !== "answer"
  ) {
    throw new SignalingError("The server sent an invalid answer");
  }

  return { sdp: data.sdp, type: "answer" };
}

async function postOffer(
  offer: RTCSessionDescriptionInit,
  signal: AbortSignal,
): Promise<Response> {
  try {
    return await fetch(`${API_URL}/webrtc/offer`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ sdp: offer.sdp, type: offer.type }),
      signal,
    });
  } catch (error) {
    if (error instanceof DOMException && error.name === "TimeoutError") {
      throw new SignalingError("The server took too long to answer");
    }
    if (error instanceof DOMException && error.name === "AbortError") {
      throw error;
    }
    throw new SignalingError("Cannot reach the server");
  }
}

export async function sendOffer(
  offer: RTCSessionDescriptionInit,
  { timeoutMs = DEFAULT_TIMEOUT_MS, signal }: SendOfferOptions = {},
): Promise<RTCSessionDescriptionInit> {
  const timeout = AbortSignal.timeout(timeoutMs);
  const response = await postOffer(
    offer,
    signal ? AbortSignal.any([signal, timeout]) : timeout,
  );
  const body: unknown = await response.json().catch(() => null);

  if (!response.ok) {
    throw new SignalingError(
      readMessage(body, "The server rejected the request"),
      response.status,
    );
  }

  return readAnswer(body);
}
