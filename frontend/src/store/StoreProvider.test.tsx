import { renderToString } from "react-dom/server";
import { useStore } from "react-redux";
import { describe, expect, it } from "vitest";

import { StoreProvider } from "@/store/StoreProvider";

function StoreProbe() {
  const store = useStore();

  return <p>{store.getState() ? "has-store" : "no-store"}</p>;
}

describe("StoreProvider", () => {
  it("gives its children a store", () => {
    const html = renderToString(
      <StoreProvider>
        <StoreProbe />
      </StoreProvider>,
    );

    expect(html).toContain("has-store");
  });
});
