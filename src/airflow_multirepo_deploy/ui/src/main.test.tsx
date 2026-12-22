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
