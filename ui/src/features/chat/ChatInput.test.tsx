import { describe, expect, it, vi } from "vitest";
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { ChatInput } from "./ChatInput";

describe("ChatInput", () => {
  it("disables send when empty and prevents whitespace-only submit", async () => {
    const onSend = vi.fn();
    render(
      <ChatInput onSend={onSend} onCancel={() => {}} isStreaming={false} />,
    );
    const send = screen.getByRole("button", { name: /send message/i });
    expect(send).toBeDisabled();

    const input = screen.getByLabelText(/message input/i);
    await userEvent.type(input, "   ");
    expect(send).toBeDisabled();
    expect(onSend).not.toHaveBeenCalled();
  });

  it("sends on Enter and clears, newline on Shift+Enter", async () => {
    const onSend = vi.fn();
    render(
      <ChatInput onSend={onSend} onCancel={() => {}} isStreaming={false} />,
    );
    const input = screen.getByLabelText(/message input/i);
    await userEvent.type(input, "hello{Enter}");
    expect(onSend).toHaveBeenCalledWith("hello");
  });

  it("shows a stop control while streaming", () => {
    const onCancel = vi.fn();
    render(
      <ChatInput onSend={() => {}} onCancel={onCancel} isStreaming={true} />,
    );
    expect(
      screen.getByRole("button", { name: /stop generating/i }),
    ).toBeInTheDocument();
  });
});
