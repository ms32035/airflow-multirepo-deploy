import { fireEvent, screen } from "@testing-library/react";
import { beforeEach, describe, expect, it } from "vitest";

import { mockApi, renderWithProviders, repository } from "src/testUtils";

import { Deploy } from "./Deploy";

const status = {
  body: {
    errors: null,
    form: { branches: ["origin/feature", "origin/main"], selected: "origin/main" },
    repo: repository,
  },
};

const renderDeploy = async (replies: Parameters<typeof mockApi>[0] = {}) => {
  const fetchMock = mockApi({ "/deployment/api/status/demo": status, ...replies });
  renderWithProviders(<Deploy />);
  await screen.findByRole("heading", { name: "demo" });
  return fetchMock;
};

const click = (name: string) => fireEvent.click(screen.getByRole("button", { name }));

describe("Deploy", () => {
  beforeEach(() => {
    window.location.hash = "/status/demo";
  });

  it("preselects the active branch", async () => {
    await renderDeploy();

    expect(screen.getByRole("combobox")).toHaveValue("origin/main");
  });

  it("deploys the selected branch and refreshes the details", async () => {
    const fetchMock = await renderDeploy({
      "/deployment/deploy/demo": {
        body: { repo: { ...repository, commit_message: "new commit" }, success: "Deployment successful" },
      },
    });

    fireEvent.change(screen.getByRole("combobox"), { target: { value: "origin/feature" } });
    click("Deploy");

    expect(await screen.findByText("Deployment successful")).toBeInTheDocument();
    expect(screen.getByText("new commit")).toBeInTheDocument();
    const [, init] = fetchMock.mock.calls.at(-1)!;
    expect((init?.body as FormData).get("branches")).toBe("origin/feature");
  });

  it("shows deployment errors", async () => {
    await renderDeploy({
      "/deployment/deploy/demo": { body: { error: ["hook ", "failed"], repo: null }, status: 400 },
    });

    click("Deploy");

    expect(await screen.findByText("hook failed")).toBeInTheDocument();
  });

  it("shows the number of deleted branches", async () => {
    await renderDeploy({
      "/deployment/api/cleanup-branches/demo": {
        body: { active_branch: "main", deleted_branches: ["old"] },
      },
    });

    click("Cleanup Branches");

    expect(await screen.findAllByText(/deleted 1 branch\. Active branch: main/)).not.toHaveLength(0);
  });

  it("shows the cleanup error once", async () => {
    await renderDeploy({
      "/deployment/api/cleanup-branches/demo": { body: { error: "detached HEAD" }, status: 400 },
    });

    click("Cleanup Branches");
    await screen.findAllByText("detached HEAD");

    expect(screen.getAllByText("detached HEAD")).toHaveLength(1);
  });

  it("reports a repository that cannot be loaded", async () => {
    mockApi({ "/deployment/api/status/demo": { body: {}, status: 404 } });
    renderWithProviders(<Deploy />);

    expect(await screen.findByText("HTTP error! status: 404")).toBeInTheDocument();
  });

  it("goes back to the repository list", async () => {
    await renderDeploy();

    click("← Back to Repositories");

    expect(window.location.hash).toBe("");
  });
});
