import { fireEvent, screen, within } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import { mockApi, renderWithProviders, repository } from "src/testUtils";

import { RepoList } from "./RepoList";

describe("RepoList", () => {
  it("lists repositories with a short hash", async () => {
    mockApi({ "/deployment/api/repos": { body: { repos: [repository] } } });
    renderWithProviders(<RepoList />);

    expect(await screen.findByText("demo")).toBeInTheDocument();
    expect(screen.getByText("01234567")).toBeInTheDocument();
  });

  it("says when there are no repositories", async () => {
    mockApi({ "/deployment/api/repos": { body: { repos: [] } } });
    renderWithProviders(<RepoList />);

    expect(await screen.findByText("No repositories found")).toBeInTheDocument();
  });

  it("opens the deploy page of a repository", async () => {
    mockApi({ "/deployment/api/repos": { body: { repos: [repository] } } });
    renderWithProviders(<RepoList />);

    const row = (await screen.findByText("demo")).closest("tr") as HTMLTableRowElement;
    fireEvent.click(within(row).getByRole("button"));

    expect(window.location.hash).toBe("#/status/demo");
  });

  it("opens the add repository dialog", async () => {
    mockApi({
      "/deployment/api/repos": { body: { repos: [] } },
      "/deployment/api/repos/github-available": { body: { available: false } },
    });
    renderWithProviders(<RepoList />);

    fireEvent.click(await screen.findByRole("button", { name: "+ Add Repository" }));

    expect(screen.getByRole("button", { name: "SSH Key" })).toBeInTheDocument();
  });
});
