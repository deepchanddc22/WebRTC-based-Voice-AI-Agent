import { afterEach, describe, expect, it, vi } from "vitest";

import { SignalingError, sendOffer } from "@/lib/webrtc/signaling";

const offer: RTCSessionDescriptionInit = { sdp: "v=0", type: "offer" };

function jsonResponse(body: unknown, status = 200): Response {
  return new Response(JSON.stringify(body), { status });
}

afterEach(() => {
  vi.unstubAllGlobals();
});

describe("sendOffer", () => {
  it("posts the offer and returns the answer", async () => {
    const fetchMock = vi.fn().mockResolvedValue(
      jsonResponse({
        message: "ok",
        statusCode: 200,
        data: { sdp: "answer-sdp", type: "answer" },
      }),
    );
    vi.stubGlobal("fetch", fetchMock);

    const answer = await sendOffer(offer);

    expect(answer).toEqual({ sdp: "answer-sdp", type: "answer" });
    const [url, init] = fetchMock.mock.calls[0];
    expect(url).toBe("http://localhost:8000/webrtc/offer");
    expect(init.method).toBe("POST");
    expect(JSON.parse(init.body)).toEqual({ sdp: "v=0", type: "offer" });
  });

  it("throws the server message with the status on an error response", async () => {
    vi.stubGlobal(
      "fetch",
      vi
        .fn()
        .mockResolvedValue(
          jsonResponse({ message: "DEEPGRAM_API_KEY is not set" }, 503),
        ),
    );

    const failure = await sendOffer(offer).catch((error: unknown) => error);

    expect(failure).toBeInstanceOf(SignalingError);
    expect(failure).toMatchObject({
      message: "DEEPGRAM_API_KEY is not set",
      status: 503,
    });
  });

  it("rejects an answer with the wrong shape", async () => {
    vi.stubGlobal(
      "fetch",
      vi
        .fn()
        .mockResolvedValue(jsonResponse({ message: "ok", data: { sdp: 1 } })),
    );

    await expect(sendOffer(offer)).rejects.toThrow("invalid answer");
  });

  it("rejects a reply that is not JSON", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue(new Response("<html>", { status: 502 })),
    );

    await expect(sendOffer(offer)).rejects.toThrow("rejected the request");
  });

  it("reports an unreachable server", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockRejectedValue(new TypeError("Failed to fetch")),
    );

    await expect(sendOffer(offer)).rejects.toThrow("Cannot reach the server");
  });

  it("times out when the server does not answer", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn(
        (_url: string, init: RequestInit) =>
          new Promise((_resolve, reject) => {
            init.signal?.addEventListener("abort", () =>
              reject(init.signal?.reason),
            );
          }),
      ),
    );

    await expect(sendOffer(offer, { timeoutMs: 20 })).rejects.toThrow(
      "took too long",
    );
  });

  it("passes through a caller abort", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn(
        (_url: string, init: RequestInit) =>
          new Promise((_resolve, reject) => {
            init.signal?.addEventListener("abort", () =>
              reject(init.signal?.reason),
            );
          }),
      ),
    );
    const controller = new AbortController();
    const pending = sendOffer(offer, { signal: controller.signal });

    controller.abort();

    await expect(pending).rejects.toMatchObject({ name: "AbortError" });
  });
});
