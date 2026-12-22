import { createSystem, defaultConfig } from "@chakra-ui/react";
import { act, render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import PluginComponent from "./main";
import { mockApi, repository } from "./testUtils";

const replies = {
  "/deployment/api/repos": { body: { repos: [repository] } },
  "/deployment/api/status/demo": { body: { form: { branches: [], selected: "" }, repo: repository } },
};

describe("routing", () => {
  it("follows the URL hash between the list and the deploy page", async () => {
    mockApi(replies);
    render(<PluginComponent />);
    expect(await screen.findByRole("heading", { name: "Repositories" })).toBeInTheDocument();

    act(() => {
      window.location.hash = "/status/demo";
      window.dispatchEvent(new HashChangeEvent("hashchange"));
    });

    expect(await screen.findByRole("heading", { name: "demo" })).toBeInTheDocument();
  });
});

describe("theming", () => {
  it("uses the Chakra system exposed by Airflow", async () => {
    const hostSystem = createSystem(defaultConfig, {
      theme: { tokens: { colors: { brand: { "500": { value: "oklch(0.637 0.237 100)" } } } } },
    });

    Reflect.set(globalThis, "ChakraUISystem", hostSystem);
    mockApi(replies);
    render(<PluginComponent />);
    await screen.findByRole("heading", { name: "Repositories" });

    const css = [...document.querySelectorAll("style")].map((style) => style.textContent).join("");

    expect(css).toContain("oklch(0.637 0.237 100)");
    Reflect.deleteProperty(globalThis, "ChakraUISystem");
  });
});
