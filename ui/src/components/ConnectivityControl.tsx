import { toast } from "sonner";
import { ConnectivityToggle } from "./ConnectivityToggle";
import {
  useSettings,
  useUpdateSettings,
} from "@/features/settings/useSettings";
import type { ConnectivityMode } from "@/types/api";

/** Topbar connectivity control persisting via PUT /api/settings. */
export function ConnectivityControl() {
  const { data } = useSettings();
  const update = useUpdateSettings();

  const onChange = async (connectivity_mode: ConnectivityMode) => {
    try {
      await update.mutateAsync({ connectivity_mode });
    } catch {
      toast.error("Couldn't update connectivity mode");
    }
  };

  return (
    <ConnectivityToggle
      value={data?.connectivity_mode ?? "auto"}
      onChange={onChange}
    />
  );
}
