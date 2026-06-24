import { afterEach, describe, expect, it, vi } from "vitest";
import { conversationsApi, modelsApi, settingsApi } from "./api";
import { ApiError } from "./http";
import { FetchMock } from "@/test/fetchMock";

afterEach(() => vi.unstubAllGlobals());

describe("api client", () => {
  it("lists models", async () => {
    new FetchMock()
      .json("GET", "/api/models", [{ id: "a", status: "loaded", is_active: true }])
      .install();
    const models = await modelsApi.list();
    expect(models[0].id).toBe("a");
  });

  it("throws ApiError with 409 on conflict select", async () => {
    new FetchMock()
      .error("POST", "/api/models/select", 409, "download first")
      .install();
    await expect(modelsApi.select("x")).rejects.toMatchObject({
      status: 409,
    });
  });

  it("surfaces 404 as ApiError.isNotFound", async () => {
    new FetchMock().install();
    try {
      await conversationsApi.list();
      throw new Error("should have thrown");
    } catch (err) {
      expect(err).toBeInstanceOf(ApiError);
      expect((err as ApiError).isNotFound).toBe(true);
    }
  });

  it("updates settings via PUT", async () => {
    const mock = new FetchMock()
      .json("PUT", "/api/settings", { connectivity_mode: "offline" })
      .install();
    const res = await settingsApi.update({ connectivity_mode: "offline" });
    expect(res.connectivity_mode).toBe("offline");
    expect(mock).toHaveBeenCalledWith(
      "/api/settings",
      expect.objectContaining({ method: "PUT" }),
    );
  });
});
