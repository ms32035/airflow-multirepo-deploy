import { ChakraProvider } from "@chakra-ui/react";
import { render } from "@testing-library/react";
import type { ReactElement } from "react";
import { vi } from "vitest";

import { ColorModeProvider } from "src/context/colorMode";

import { system } from "./theme";

export const renderWithProviders = (ui: ReactElement) =>
  render(
    <ChakraProvider value={system}>
      <ColorModeProvider>{ui}</ColorModeProvider>
    </ChakraProvider>,
  );

type Reply = { body: unknown; status?: number };

/** Stub `fetch` with replies keyed by URL; unknown URLs fail the request. */
export const mockApi = (replies: Record<string, Reply>) => {
  const fetchMock = vi.fn<(url: string, init?: RequestInit) => Promise<Response>>(async (url) => {
    const reply = replies[url];
    if (!reply) throw new Error(`Unexpected request: ${url}`);
    return new Response(JSON.stringify(reply.body), { status: reply.status ?? 200 });
  });
  vi.stubGlobal("fetch", fetchMock);
  return fetchMock;
};

export const repository = {
  active_branch: "main",
  author: "Test User",
  commit_message: "first commit",
  committed_date_str: "2026-01-02 03:04:05",
  folder: "demo",
  local_branches: ["main", "old"],
  remote_branches: ["origin/main", "origin/feature"],
  remotes: [["origin", "git@github.com:org/demo.git"]],
  sha: "0123456789abcdef",
};
