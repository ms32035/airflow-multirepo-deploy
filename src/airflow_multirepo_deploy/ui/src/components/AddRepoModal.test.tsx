import { act, fireEvent, screen, waitFor } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

import { mockApi, renderWithProviders } from "src/testUtils";

import { AddRepoModal } from "./AddRepoModal";

const noGithub = { "/deployment/api/repos/github-available": { body: { available: false } } };
const githubReplies = {
  "/deployment/api/repos/github-available": { body: { available: true } },
  "/deployment/api/repos/github-list": {
    body: { repos: [{ description: "An app", full_name: "org/app", name: "app" }] },
  },
};

const renderModal = (isOpen = true) => {
  const onClose = vi.fn();
  const onSuccess = vi.fn();
  renderWithProviders(<AddRepoModal isOpen={isOpen} onClose={onClose} onSuccess={onSuccess} />);
  return { onClose, onSuccess };
};

const fillSshForm = () => {
  fireEvent.change(screen.getByPlaceholderText("git@github.com:username/repo.git"), {
    target: { value: "git@github.com:org/app.git" },
  });
  fireEvent.change(screen.getByPlaceholderText("my-repo"), { target: { value: "app" } });
  fireEvent.change(document.querySelector('input[type="file"]')!, {
    target: { files: [new File(["key"], "id_rsa")] },
  });
};

const submit = () => fireEvent.click(screen.getByRole("button", { name: "Add Repository" }));

describe("AddRepoModal", () => {
  it("renders nothing when closed", () => {
    mockApi({});
    renderModal(false);

    expect(screen.queryByText("Add Repository")).not.toBeInTheDocument();
  });

  it("disables GitHub when the app is not configured", () => {
    mockApi(noGithub);
    renderModal();

    expect(screen.getByRole("button", { name: /GitHub App/ })).toBeDisabled();
  });

  it("requires all SSH fields", async () => {
    mockApi(noGithub);
    renderModal();

    submit();

    expect(await screen.findByText(/Please fill in all fields/)).toBeInTheDocument();
  });

  it("adds a repository over SSH, then closes", async () => {
    const fetchMock = mockApi({
      ...noGithub,
      "/deployment/api/repos/add-ssh": { body: { success: "cloned" } },
    });
    const { onClose, onSuccess } = renderModal();
    fillSshForm();

    vi.useFakeTimers({ shouldAdvanceTime: true });
    submit();

    expect(await screen.findByText("cloned")).toBeInTheDocument();
    const [, init] = fetchMock.mock.calls.at(-1)!;
    expect((init?.body as FormData).get("folder_name")).toBe("app");
    act(() => {
      vi.advanceTimersByTime(1500);
    });
    expect(onSuccess).toHaveBeenCalledOnce();
    expect(onClose).toHaveBeenCalledOnce();
  });

  it("shows the server error", async () => {
    mockApi({
      ...noGithub,
      "/deployment/api/repos/add-ssh": { body: { error: "Folder app already exists" }, status: 400 },
    });
    const { onSuccess } = renderModal();
    fillSshForm();

    submit();

    expect(await screen.findByText("Folder app already exists")).toBeInTheDocument();
    expect(onSuccess).not.toHaveBeenCalled();
  });

  it("fills in the folder name from the chosen GitHub repository", async () => {
    mockApi(githubReplies);
    renderModal();
    const tab = screen.getByRole("button", { name: /GitHub App/ });
    await waitFor(() => expect(tab).toBeEnabled());

    fireEvent.click(tab);
    fireEvent.change(await screen.findByRole("combobox"), { target: { value: "org/app" } });

    expect(screen.getByPlaceholderText("my-repo")).toHaveValue("app");
  });
});
